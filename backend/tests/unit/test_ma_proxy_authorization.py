import asyncio

import pytest
from app import core
from app.services.invitations import PRIVILEGES
from app.services.ma_proxy import (
    ACTION_COOLDOWN_SECONDS,
    ACTIONS_PER_MINUTE,
    SEARCHES_PER_MINUTE,
    InvalidParams,
    MusicAssistantProxy,
    RateLimited,
    validate_params,
)
from app.services.music_assistant import (
    MA_COMMANDS,
    STATUS_CONNECTED,
    STATUS_UNAVAILABLE,
    STATUS_UNCONFIGURED,
    MusicAssistantCommandRejected,
    MusicAssistantError,
)

VALID_PARAMS = {
    "seek": {"position_seconds": 3}, "set_volume": {"volume": 40}, "mute": {"muted": True},
    "add_to_queue": {"result_id": "a" * 32, "mode": "end"}, "remove_item": {"queue_item_id": "a"},
    "move_item": {"queue_item_id": "a", "new_position": 1},
}


class StubClient:
    def __init__(self, status: str) -> None:
        self.status = status
        self.calls: list[tuple[str, dict]] = []
        self.last_synced_at = None
        self.items = []

    async def request(self, command, args=None, timeout=None):
        self.calls.append((command, args))
        if command == MA_COMMANDS["queue"]:
            return {"queue_id": args["queue_id"], "items": len(self.items)}
        if command == MA_COMMANDS["queue_items"]:
            return self.items[args["offset"]:args["offset"] + args["limit"]]
        if command == MA_COMMANDS["play_media"]:
            self.items.append({"queue_item_id": f"added-{len(self.items)}"})
        return {} if command == MA_COMMANDS["search"] else []


def make_proxy(status: str = STATUS_CONNECTED) -> tuple[MusicAssistantProxy, StubClient]:
    proxy = MusicAssistantProxy()
    stub = StubClient(status)
    proxy.client = stub  # type: ignore[assignment]
    proxy.player = {"player_id": "p1"}
    proxy.queue_items = [{"queue_item_id": "a"}, {"queue_item_id": "b"}]
    return proxy, stub


def device(*privileges: str) -> dict:
    return {"device_id": "d", "privileges": list(privileges)}


@pytest.mark.parametrize(("action", "required"), [
    ("play", "playback_control"), ("pause", "playback_control"), ("stop", "playback_control"),
    ("mute", "playback_control"), ("next", "track_navigation"), ("previous", "track_navigation"),
    ("seek", "seek"), ("set_volume", "volume"), ("add_to_queue", "queue_add"),
    ("move_item", "queue_edit"), ("remove_item", "queue_clear"), ("clear_queue", "queue_clear"),
])
def test_action_needs_exactly_its_privilege(action, required) -> None:
    params = VALID_PARAMS.get(action, {})
    others = [p for p in PRIVILEGES if p != required]
    for denied in (None, device(), device(*others)):
        proxy, stub = make_proxy()
        result = asyncio.run(proxy.perform(denied, action, params))
        assert (result.applied, result.status) == (False, "ok")
        assert stub.calls == []
    proxy, stub = make_proxy()
    if action == "add_to_queue":
        proxy._remember_offers("d", {params["result_id"]: "library://track/1"})
    assert asyncio.run(proxy.perform(device(required), action, params)).applied is True
    mutations = [command for command, _ in stub.calls
                 if command not in (MA_COMMANDS["queue"], MA_COMMANDS["queue_items"])]
    assert len(mutations) == 1


def test_unavailable_for_authorized_and_silent_when_unconfigured() -> None:
    proxy, stub = make_proxy(STATUS_UNAVAILABLE)
    result = asyncio.run(proxy.perform(device("playback_control"), "pause", {}))
    assert (result.applied, result.status) == (False, "unavailable")
    proxy, stub = make_proxy(STATUS_UNCONFIGURED)
    result = asyncio.run(proxy.perform(device("playback_control"), "pause", {}))
    assert (result.applied, result.status) == (False, "ok")
    assert stub.calls == []


@pytest.mark.parametrize(("action", "params"), [
    ("set_volume", {"volume": 0}), ("set_volume", {"volume": 71}),
    ("set_volume", {"volume": 10**400}),
    ("set_volume", {"volume": 35.5}), ("set_volume", {"volume": True}),
    ("set_volume", {"volume": "loud"}), ("seek", {"position_seconds": -1}),
    ("add_to_queue", {"result_id": "", "mode": "end"}),
    ("add_to_queue", {"result_id": "a" * 32, "mode": "later"}),
    ("add_to_queue", {"uri": "library://track/1", "mode": "end"}),
    ("add_to_queue", {"result_id": "library://track/1", "mode": "end"}),
    ("move_item", {"queue_item_id": "a"}), ("nope", {}),
])
def test_malformed_params_are_rejected(action, params) -> None:
    with pytest.raises(InvalidParams):
        validate_params(action, params)


@pytest.mark.parametrize(("action", "key", "params", "maximum"), [
    ("seek", "position_seconds", {}, 43_200),
    ("move_item", "new_position", {"queue_item_id": "a"}, 10_000),
])
def test_position_limits(action, key, params, maximum) -> None:
    for value in (0, maximum):
        assert validate_params(action, {**params, key: value})[key] == value
    for value in (maximum + 1, 10**400):
        with pytest.raises(InvalidParams, match=f"{key} is out of range"):
            validate_params(action, {**params, key: value})


def test_move_position_beyond_queue_targets_last_item() -> None:
    proxy, stub = make_proxy()
    result = asyncio.run(proxy.perform(device("queue_edit"), "move_item",
                                       {"queue_item_id": "a", "new_position": 10_000}))
    assert result.applied
    assert stub.calls == [(MA_COMMANDS["move_item"], {"queue_id": "p1", "queue_item_id": "a", "pos_shift": 1})]


@pytest.mark.parametrize("volume", [1, 2, 69, 70])
def test_volume_accepts_whole_steps_including_endpoints(volume) -> None:
    proxy, stub = make_proxy()
    assert asyncio.run(proxy.perform(device("volume"), "set_volume", {"volume": volume})).applied
    assert stub.calls == [("players/cmd/volume_set", {"player_id": "p1", "volume_level": volume})]


def test_queue_is_hidden_without_visibility() -> None:
    proxy, _ = make_proxy()
    assert proxy.get_queue(device("queue_edit", "queue_clear")) == {"items": []}
    assert len(proxy.get_queue(device("queue_visibility"))["items"]) == 2
    assert proxy.state_view(device("queue_edit", "queue_clear"))["queue"] == []
    assert proxy.state_view(None)["player"] is None


def test_action_outcomes_are_logged_without_secrets(caplog) -> None:
    caplog.set_level("INFO", logger="guestplayer.ma_proxy")
    proxy, _ = make_proxy()
    asyncio.run(proxy.perform(device("playback_control"), "pause", {}))
    assert "action pause applied" in caplog.text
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


def test_add_to_queue_rejects_unknown_foreign_and_expired_offers(monkeypatch) -> None:
    proxy, stub = make_proxy()
    monkeypatch.setattr("app.services.ma_proxy.OFFERED_TTL_SECONDS", 60)
    now = 100.0
    monkeypatch.setattr("app.services.ma_proxy.time.monotonic", lambda: now)
    params = VALID_PARAMS["add_to_queue"]
    offer = {params["result_id"]: "library://track/1"}
    for owner in (None, "other-device"):
        if owner is not None:
            proxy._remember_offers(owner, offer)
        with pytest.raises(InvalidParams):
            asyncio.run(proxy.perform(device("queue_add"), "add_to_queue", params))
    proxy._remember_offers("d", offer)
    assert asyncio.run(proxy.perform(device("queue_add"), "add_to_queue", params)).applied is True
    now += 60
    with pytest.raises(InvalidParams):
        asyncio.run(proxy.perform(device("queue_add"), "add_to_queue", params))
    assert [command for command, _ in stub.calls].count(MA_COMMANDS["play_media"]) == 1


def test_newer_offers_evict_oldest_at_the_device_limit(monkeypatch) -> None:
    proxy, _ = make_proxy()
    monkeypatch.setattr("app.services.ma_proxy.OFFERED_PER_DEVICE", 1)
    old, new = "a" * 32, "b" * 32
    proxy._remember_offers("d", {old: "library://track/1"})
    proxy._remember_offers("d", {new: "library://track/2"})
    with pytest.raises(InvalidParams):
        asyncio.run(proxy.perform(device("queue_add"), "add_to_queue", {"result_id": old}))
    assert asyncio.run(proxy.perform(device("queue_add"), "add_to_queue", {"result_id": new})).applied


def test_concurrent_queue_adds_cannot_take_the_same_slot() -> None:
    async def scenario():
        proxy, stub = make_proxy()
        stub.items = [{"queue_item_id": f"entry-{i}"} for i in range(99)]
        entered, release = asyncio.Event(), asyncio.Event()
        original_request = stub.request

        async def request(command, args=None, timeout=None):
            if command == MA_COMMANDS["play_media"]:
                entered.set()
                await release.wait()
            return await original_request(command, args, timeout)

        stub.request = request
        params = VALID_PARAMS["add_to_queue"]
        first, second = device("queue_add"), {**device("queue_add"), "device_id": "d2"}
        for guest in (first, second):
            proxy._remember_offers(guest["device_id"], {params["result_id"]: "library://track/1"})
        one = asyncio.create_task(proxy.perform(first, "add_to_queue", params))
        await asyncio.wait_for(entered.wait(), 1)
        two = asyncio.create_task(proxy.perform(second, "add_to_queue", params))
        await asyncio.sleep(0)
        release.set()
        accepted, denied = await asyncio.wait_for(asyncio.gather(one, two), 1)
        assert accepted.applied and denied.status == "queue_full"
        assert len(stub.items) == 100

    asyncio.run(scenario())


def test_indeterminate_add_keeps_reserved_capacity_after_reconnect() -> None:
    async def scenario():
        proxy, stub = make_proxy()
        stub.items = [{"queue_item_id": f"entry-{i}"} for i in range(99)]
        original_request = stub.request
        attempted = 0

        async def request(command, args=None, timeout=None):
            nonlocal attempted
            if command == MA_COMMANDS["play_media"]:
                attempted += 1
                raise MusicAssistantError("timeout")
            return await original_request(command, args, timeout)

        stub.request = request
        params = VALID_PARAMS["add_to_queue"]
        guest = device("queue_add")
        proxy._remember_offers(guest["device_id"], {params["result_id"]: "library://track/1"})
        assert (await proxy.perform(guest, "add_to_queue", params)).status == "error"
        await proxy._on_status(STATUS_UNAVAILABLE)
        proxy.player = {"player_id": "p1"}  # restored by the next MA resync
        assert (await proxy.perform(guest, "add_to_queue", params)).status == "queue_full"
        assert attempted == 1

    asyncio.run(scenario())


def test_acknowledged_add_is_charged_to_device_after_reconnect(monkeypatch) -> None:
    monkeypatch.setattr("app.services.ma_proxy.MAX_PENDING_DEVICE_ITEMS", 1)

    async def scenario():
        proxy, stub = make_proxy()
        original_request = stub.request
        read_failed = False

        async def request(command, args=None, timeout=None):
            nonlocal read_failed
            if command == MA_COMMANDS["queue"] and stub.items and not read_failed:
                read_failed = True
                raise MusicAssistantError("post-write read failed")
            return await original_request(command, args, timeout)

        stub.request = request
        params = VALID_PARAMS["add_to_queue"]
        guest, other = device("queue_add"), {**device("queue_add"), "device_id": "d2"}
        for participant in (guest, other):
            proxy._remember_offers(participant["device_id"], {params["result_id"]: "library://track/1"})
        assert (await proxy.perform(guest, "add_to_queue", params)).applied
        assert read_failed
        await proxy._on_status(STATUS_UNAVAILABLE)
        proxy.player = {"player_id": "p1"}
        assert (await proxy.perform(guest, "add_to_queue", params)).status == "device_queue_limit"
        assert (await proxy.perform(other, "add_to_queue", params)).applied

    asyncio.run(scenario())


@pytest.mark.parametrize(("pending", "applied"), [(False, True), (True, False)])
def test_queue_read_failure_does_not_block_add_with_no_pending_items(issue_access, pending, applied) -> None:
    async def scenario():
        _, device_id, _ = issue_access()
        proxy, stub = make_proxy()
        proxy._select_player(proxy.player)
        if pending:
            stub.items.append({"queue_item_id": "old"})
        reads = 0
        original_request = stub.request

        async def request(command, args=None, timeout=None):
            nonlocal reads
            if command == MA_COMMANDS["queue"]:
                reads += 1
                if reads == 2:
                    raise MusicAssistantError("confirmation read failed")
            if command == MA_COMMANDS["play_media"]:
                stub.items.append({"queue_item_id": "new", "uri": args["media"]})
                return None
            return await original_request(command, args, timeout)

        stub.request = request
        params = VALID_PARAMS["add_to_queue"]
        guest = {**device("queue_add", "queue_visibility"), "device_id": device_id}
        proxy._remember_offers(device_id, {params["result_id"]: "library://track/1"})

        assert (await proxy.perform(guest, "add_to_queue", params)).applied is applied
        await proxy._on_event({"event": "queue_items_updated", "object_id": "p1"})
        rows = proxy.get_queue(guest)["items"]
        assert [row["queue_item_id"] for row in rows] == (["new"] if applied else ["old"])
        assert all("marker" not in row for row in rows)

    asyncio.run(scenario())


@pytest.mark.parametrize(("tracks", "inserted", "expected"), [
    (["1"], ["1"], {"new-0"}),
    (["1", "2", "1"], ["2", "3", "1", "1"], {"new-0", "new-2", "new-3"}),
    (["1", "1"], ["1", "1", "1"], set()),
    (["1", "2"], ["1", "3"], set()),
    (["1"], ["1", None], set()),
])
def test_queue_markers_match_new_item_ids_and_requested_media(
    issue_access, tracks, inserted, expected,
) -> None:
    async def scenario():
        _, device_id, _ = issue_access()
        proxy, stub = make_proxy()
        guest = {**device("queue_add", "queue_visibility"), "device_id": device_id}
        stub.items = [{"queue_item_id": "old", "uri": "library://track/1", "name": "Same title"}]
        original_request = stub.request

        async def request(command, args=None, timeout=None):
            if command == MA_COMMANDS["playlist_tracks"]:
                return [{"uri": f"library://track/{track}"} for track in tracks]
            if command == MA_COMMANDS["play_media"]:
                stub.items += [
                    {"queue_item_id": f"new-{i}", "name": "Same title",
                     "media_item": {"uri": f"library://track/{item}"} if item else None}
                    for i, item in enumerate(inserted)
                ]
                return None
            return await original_request(command, args, timeout)

        stub.request = request
        params = VALID_PARAMS["add_to_queue"]
        uri = "library://track/1" if len(tracks) == 1 else "library://playlist/7"
        proxy._remember_offers(device_id, {params["result_id"]: uri})

        async def marked_items():
            await proxy._on_event({"event": "queue_items_updated", "object_id": "p1"})
            return {item["queue_item_id"]: item["marker"] for item in proxy.get_queue(guest)["items"]
                    if "marker" in item}

        assert await marked_items() == {}
        assert (await proxy.perform(guest, "add_to_queue", params)).applied
        marker = {"color_id": 0, "mark_id": 0}
        assert await marked_items() == dict.fromkeys(expected, marker)
        if expected:
            stub.items.reverse()
            assert await marked_items() == dict.fromkeys(expected, marker)
            with core.connect() as db:
                db.execute("DELETE FROM devices WHERE id = ?", (device_id,))
            issue_access()  # Reuses the freed slot but must not inherit the queue association.
            assert proxy.get_queue(guest)["items"]
            assert all("marker" not in item for item in proxy.get_queue(guest)["items"])

    asyncio.run(scenario())


@pytest.mark.parametrize("failure", [
    "rejection", "timeout", "post-read", "inconsistent", "reset", "removed-item", "changed-queue",
])
def test_queue_markers_are_not_guessed_after_failure_or_reset(issue_access, failure) -> None:
    async def scenario():
        _, device_id, _ = issue_access()
        proxy, stub = make_proxy()
        guest = {**device("queue_add", "queue_visibility"), "device_id": device_id}
        original_request = stub.request
        fail_read = False
        revision = 0
        selected = "p1"

        async def request(command, args=None, timeout=None):
            nonlocal fail_read, revision
            if command == MA_COMMANDS["players"]:
                return [{"player_id": selected}]
            if command == MA_COMMANDS["queue"] and selected == "p2":
                raise MusicAssistantError("new queue state unavailable")
            if command == MA_COMMANDS["play_media"]:
                stub.items.append({"queue_item_id": "new", "uri": "library://track/1"})
                if failure == "rejection":
                    raise MusicAssistantCommandRejected("rejected")
                if failure == "timeout":
                    raise MusicAssistantError("timed out")
                fail_read = failure == "post-read"
                return None
            if command == MA_COMMANDS["queue"] and fail_read:
                fail_read = False
                raise MusicAssistantError("post-write read failed")
            reply = await original_request(command, args, timeout)
            if command == MA_COMMANDS["queue_items"] and failure == "inconsistent" and stub.items:
                revision += 1
            if command == MA_COMMANDS["queue"]:
                reply["items_last_updated"] = revision
            return reply

        stub.request = request
        event = {"event": "queue_items_updated", "object_id": "p1"}
        await proxy._on_event(event)
        params = VALID_PARAMS["add_to_queue"]
        proxy._remember_offers(device_id, {params["result_id"]: "library://track/1"})
        result = await proxy.perform(guest, "add_to_queue", params)
        assert result.applied is (failure not in {"rejection", "timeout"})
        if failure in ("reset", "removed-item", "changed-queue"):
            await proxy._on_event(event)
            assert proxy.get_queue(guest)["items"][0]["marker"] == {"color_id": 0, "mark_id": 0}
        if failure == "reset":
            await proxy._on_event({"event": "player_removed", "object_id": "p1"})
            await proxy._on_event({"event": "player_added", "data": {"player_id": "p2"}})
            assert "marker" not in proxy.get_queue(guest)["items"][0]
            await proxy._on_event({"event": "player_removed", "object_id": "p2"})
            await proxy._on_event({"event": "player_added", "data": {"player_id": "p1"}})
        if failure == "removed-item":
            removed = stub.items.pop()
            await proxy._on_event(event)
            assert proxy.get_queue(guest)["items"] == []
            stub.items.append(removed)
        if failure == "changed-queue":
            selected = "p2"
            await proxy._resync()
            selected = "p1"
            await proxy._resync()
        stub.request = original_request
        await proxy._on_event(event)
        assert [item["queue_item_id"] for item in proxy.get_queue(guest)["items"]] == ["new"]
        assert "marker" not in proxy.get_queue(guest)["items"][0]

    asyncio.run(scenario())


def test_actions_and_searches_are_limited_per_device() -> None:
    proxy, _ = make_proxy()
    for _ in range(ACTIONS_PER_MINUTE):
        assert asyncio.run(proxy.perform(device("playback_control"), "pause", {})).applied is True
    with pytest.raises(RateLimited) as limited:
        asyncio.run(proxy.perform(device("playback_control"), "pause", {}))
    assert limited.value.retry_after >= 1
    other = {"device_id": "other", "privileges": ["playback_control"]}
    assert asyncio.run(proxy.perform(other, "pause", {})).applied is True
    for _ in range(SEARCHES_PER_MINUTE):
        asyncio.run(proxy.search(device("search"), "x"))
    with pytest.raises(RateLimited):
        asyncio.run(proxy.search(device("search"), "x"))


def test_denied_actions_do_not_use_up_the_limit() -> None:
    proxy, _ = make_proxy()
    for _ in range(ACTIONS_PER_MINUTE + 5):
        assert asyncio.run(proxy.perform(device("volume"), "pause", {})).applied is False
    assert asyncio.run(proxy.perform(device("playback_control"), "pause", {})).applied is True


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


@pytest.mark.parametrize(("player", "expected"), [
    ({"volume_level": 30, "volume_muted": True}, (30, True)),
    ({"volume_level": None, "volume_muted": None}, (None, False)),
    ({}, (None, False)),
    ({"type": "group", "volume_level": None, "volume_muted": None, "group_volume": 25,
      "group_volume_muted": True}, (25, True)),
    ({"type": "player", "group_members": ["p1", "p2"], "volume_level": 10, "group_volume": 40}, (40, False)),
    ({"type": "group", "volume_level": 15, "group_volume": 0}, (15, False)),
])
def test_player_view_reports_the_audible_volume(player, expected) -> None:
    proxy, _ = make_proxy()
    proxy.player = {"player_id": "p1", **player}
    view = proxy._player_view()
    assert (view["volume"], view["muted"]) == expected


def test_group_players_get_group_volume_commands() -> None:
    proxy, stub = make_proxy()
    proxy.player = {"player_id": "g1", "type": "group"}
    assert asyncio.run(proxy.perform(device("volume"), "set_volume", {"volume": 20})).applied
    assert asyncio.run(proxy.perform(device("playback_control"), "mute", {"muted": True})).applied
    assert stub.calls == [("players/cmd/group_volume", {"player_id": "g1", "volume_level": 20}),
                          ("players/cmd/group_volume_mute", {"player_id": "g1", "muted": True})]


def test_track_position_advances_while_playing(monkeypatch) -> None:
    proxy, _ = make_proxy()
    now = 1000.0
    monkeypatch.setattr("app.services.ma_proxy.time.time", lambda: now)
    proxy.queue_state = {"state": "playing", "elapsed_time": 10, "elapsed_time_last_updated": 990.0,
                         "current_item": {"name": "Song", "duration": 200}}
    assert proxy._track()["position_seconds"] == 20
    now = 1500.0
    assert proxy._track()["position_seconds"] == 200  # never past the end of the track
    proxy.queue_state = {**proxy.queue_state, "state": "paused"}
    assert proxy._track()["position_seconds"] == 10


@pytest.mark.action_cooldown
def test_actions_right_after_another_are_ignored_per_device(monkeypatch) -> None:
    proxy, stub = make_proxy()
    now = 100.0
    monkeypatch.setattr("app.services.ma_proxy.time.monotonic", lambda: now)
    guest, other = device("playback_control"), {**device("playback_control"), "device_id": "d2"}
    assert asyncio.run(proxy.perform(guest, "play", {})).applied
    ignored = asyncio.run(proxy.perform(guest, "pause", {}))
    assert (ignored.applied, ignored.status) == (False, "rate_limited")
    assert asyncio.run(proxy.perform(other, "pause", {})).applied  # other devices are not held up
    now += ACTION_COOLDOWN_SECONDS - 0.01
    assert not asyncio.run(proxy.perform(guest, "pause", {})).applied  # ignored attempts do not extend it
    now += 0.01
    assert asyncio.run(proxy.perform(guest, "pause", {})).applied
    assert [command for command, _ in stub.calls] == [
        "player_queues/play", "player_queues/pause", "player_queues/pause"]
