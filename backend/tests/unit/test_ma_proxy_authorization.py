import asyncio

import pytest
from app.services.ma_proxy import (
    ACTION_PRIVILEGES,
    ACTIONS_PER_MINUTE,
    SEARCHES_PER_MINUTE,
    InvalidParams,
    MusicAssistantProxy,
    RateLimited,
    validate_params,
)
from app.services.music_assistant import STATUS_CONNECTED, STATUS_UNAVAILABLE, STATUS_UNCONFIGURED

VALID_PARAMS = {
    "seek": {"position_seconds": 3}, "set_volume": {"volume": 40}, "mute": {"muted": True},
    "add_to_queue": {"uri": "library://track/1", "mode": "end"}, "remove_item": {"queue_item_id": "a"}, "play_item": {"queue_item_id": "a"},
    "move_item": {"queue_item_id": "a", "new_position": 1}, "search": {"q": "x"},
    "shuffle": {"enabled": True}, "repeat": {"mode": "all"},
}


class StubClient:
    def __init__(self, status: str) -> None:
        self.status = status
        self.calls: list[tuple[str, dict]] = []
        self.last_synced_at = None

    async def request(self, command, args=None, timeout=None):
        self.calls.append((command, args))
        return []


def make_proxy(status: str = STATUS_CONNECTED) -> tuple[MusicAssistantProxy, StubClient]:
    proxy = MusicAssistantProxy()
    stub = StubClient(status)
    proxy.client = stub  # type: ignore[assignment]
    proxy.player = {"player_id": "p1"}
    proxy.queue_items = [{"queue_item_id": "a"}, {"queue_item_id": "b"}]
    return proxy, stub


def device(*privileges: str) -> dict:
    return {"device_id": "d", "privileges": list(privileges)}


@pytest.mark.parametrize("action", [a for a in ACTION_PRIVILEGES if a != "get_queue"])
def test_action_needs_exactly_its_privilege(action) -> None:
    params = VALID_PARAMS.get(action, {})
    required = ACTION_PRIVILEGES[action]
    others = [p for p in set(ACTION_PRIVILEGES.values()) if p != required]
    for denied in (None, device(), device(*others)):
        proxy, stub = make_proxy()
        result = asyncio.run(proxy.perform(denied, action, params))
        assert (result.applied, result.status) == (False, "ok")
        assert stub.calls == []
    proxy, stub = make_proxy()
    if action == "add_to_queue":
        proxy.offer("d", [params["uri"]])
    if action == "search":
        asyncio.run(proxy.search(device(required), "x"))
    else:
        assert asyncio.run(proxy.perform(device(required), action, params)).applied is True
    assert len(stub.calls) == 1


def test_unavailable_for_authorized_and_silent_when_unconfigured() -> None:
    proxy, stub = make_proxy(STATUS_UNAVAILABLE)
    result = asyncio.run(proxy.perform(device("stop"), "pause", {}))
    assert (result.applied, result.status) == (False, "unavailable")
    proxy, stub = make_proxy(STATUS_UNCONFIGURED)
    result = asyncio.run(proxy.perform(device("stop"), "pause", {}))
    assert (result.applied, result.status) == (False, "ok")
    assert stub.calls == []


@pytest.mark.parametrize(("action", "params"), [
    ("set_volume", {"volume": 101}), ("set_volume", {"volume": "loud"}), ("seek", {"position_seconds": -1}),
    ("add_to_queue", {"uri": "", "mode": "end"}), ("add_to_queue", {"uri": "x", "mode": "later"}),
    ("add_to_queue", {"uri": "http://evil.example/stream.mp3", "mode": "end"}),
    ("add_to_queue", {"uri": "file:///etc/passwd", "mode": "end"}),
    ("add_to_queue", {"uri": "https://track/1", "mode": "end"}),
    ("add_to_queue", {"uri": "builtin://track/http://192.168.1.1/admin", "mode": "end"}),
    ("add_to_queue", {"uri": "url://track/http://192.168.1.1/admin", "mode": "end"}),
    ("move_item", {"queue_item_id": "a"}), ("nope", {}),
    ("shuffle", {"enabled": "yes"}), ("repeat", {"mode": "sometimes"}),
])
def test_malformed_params_are_rejected(action, params) -> None:
    with pytest.raises(InvalidParams):
        validate_params(action, params)


def test_queue_is_hidden_without_visibility() -> None:
    proxy, _ = make_proxy()
    assert proxy.get_queue(device("stop")) == {"items": []}
    assert len(proxy.get_queue(device("queue_visibility"))["items"]) == 2
    assert proxy.state_view(device("stop"))["queue"] == []
    assert proxy.state_view(None)["player"] is None


def test_action_outcomes_are_logged_without_secrets(caplog) -> None:
    caplog.set_level("INFO", logger="guestplayer.ma_proxy")
    proxy, _ = make_proxy()
    asyncio.run(proxy.perform(device("stop"), "shuffle", {"enabled": True}))
    assert "action shuffle applied" in caplog.text
    assert "token" not in caplog.text.lower()


def test_configured_player_id_selects_that_player() -> None:
    from app.services.music_assistant import MusicAssistantOptions

    proxy, stub = make_proxy()
    stub.options = MusicAssistantOptions("ws://x/ws", "t", "p2")  # type: ignore[attr-defined]
    players = [{"player_id": "p1", "available": True}, {"player_id": "p2", "available": True}]

    async def request(command, args=None, timeout=None):
        return players if command == "players/all" else []

    stub.request = request  # type: ignore[method-assign]
    asyncio.run(proxy._resync())
    assert proxy.player["player_id"] == "p2"


def test_add_to_queue_accepts_only_uris_search_offered_to_the_same_device() -> None:
    proxy, stub = make_proxy()
    params = {"uri": "library://track/1", "mode": "end"}
    with pytest.raises(InvalidParams):
        asyncio.run(proxy.perform(device("queuing"), "add_to_queue", params))
    proxy.offer("other-device", ["library://track/1"])
    with pytest.raises(InvalidParams):
        asyncio.run(proxy.perform(device("queuing"), "add_to_queue", params))
    proxy.offer("d", ["library://track/1", "builtin://track/http://evil/x"])
    assert asyncio.run(proxy.perform(device("queuing"), "add_to_queue", params)).applied is True
    assert not proxy.was_offered("d", "builtin://track/http://evil/x")
    assert len(stub.calls) == 1


def test_actions_and_searches_are_limited_per_device() -> None:
    proxy, _ = make_proxy()
    for _ in range(ACTIONS_PER_MINUTE):
        assert asyncio.run(proxy.perform(device("stop"), "pause", {})).applied is True
    with pytest.raises(RateLimited) as limited:
        asyncio.run(proxy.perform(device("stop"), "pause", {}))
    assert limited.value.retry_after >= 1
    other = {"device_id": "other", "privileges": ["stop"]}
    assert asyncio.run(proxy.perform(other, "pause", {})).applied is True
    for _ in range(SEARCHES_PER_MINUTE):
        asyncio.run(proxy.search(device("queuing"), "x"))
    with pytest.raises(RateLimited):
        asyncio.run(proxy.search(device("queuing"), "x"))


def test_denied_actions_do_not_use_up_the_limit() -> None:
    proxy, _ = make_proxy()
    for _ in range(ACTIONS_PER_MINUTE + 5):
        assert asyncio.run(proxy.perform(device("volume"), "pause", {})).applied is False
    assert asyncio.run(proxy.perform(device("stop"), "pause", {})).applied is True


def test_resync_logs_player_ids_when_ma_player_id_is_missing_or_wrong(caplog) -> None:
    class Players(StubClient):
        def __init__(self, player_id):
            super().__init__(STATUS_CONNECTED)
            self.options = type("Options", (), {"player_id": player_id})()

        async def request(self, command, args=None, timeout=None):
            if command == "players/all":
                return [{"player_id": "media_player.kitchen", "display_name": "Kitchen"}]
            return []

    for configured in (None, "media_player.missing"):
        proxy = MusicAssistantProxy()
        proxy.client = Players(configured)  # type: ignore[assignment]
        caplog.clear()
        asyncio.run(proxy._resync())
        assert "'Kitchen' = media_player.kitchen" in caplog.text
    assert proxy.player is None
    proxy.client = Players("media_player.kitchen")  # type: ignore[assignment]
    caplog.clear()
    asyncio.run(proxy._resync())
    assert proxy.player["player_id"] == "media_player.kitchen" and caplog.text == ""
