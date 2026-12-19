import asyncio
from contextlib import ExitStack, suppress
from types import SimpleNamespace

import pytest
from app import guest_app
from app.guest_app import app
from app.services import rate_limit
from conftest import connected_state, wait_until
from fastapi.testclient import TestClient
from starlette.websockets import WebSocket, WebSocketDisconnect


def test_websocket_requires_access_token_and_subscription(player_headers) -> None:
    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/playback/ws", headers=player_headers
    ) as socket:
        socket.send_json({"type": "subscribe"})
        assert socket.receive_json()["type"] == "state"


@pytest.mark.parametrize(("action", "params", "key"), [
    ("seek", {"position_seconds": 43_201}, "position_seconds"),
    ("move_item", {"queue_item_id": "a", "new_position": 10_001}, "new_position"),
])
def test_websocket_replies_with_position_validation_error(player_headers, action, params, key) -> None:
    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/playback/ws", headers=player_headers
    ) as socket:
        socket.send_json({"type": "subscribe"})
        assert socket.receive_json()["type"] == "state"
        socket.send_json({"type": "action", "id": "position", "action": action, "params": params})
        assert socket.receive_json() == {
            "type": "result", "id": "position", "applied": False, "status": "error",
            "message": f"{key} is out of range",
        }


def test_guest_state_and_queue_omit_internal_metadata(fake_ma, issue_access) -> None:
    headers = issue_access(["queue_visibility"])[0]
    fake_ma.queue["current_item"]["image"] = {"path": "/private/current-art"}
    fake_ma.items[0].update(image={"path": "/private/queue-art"}, added_by="internal-user")

    def assert_public_queue(items):
        assert items[0]["queue_item_id"] == "a"
        assert all("image_ref" not in item and "added_by" not in item for item in items)

    def assert_public_state(state):
        assert state["player"]["name"] == "Kitchen"
        assert "player_id" not in state["player"]
        assert state["track"]["title"] == "Song"
        assert "image_ref" not in state["track"]
        assert_public_queue(state["queue"])

    with TestClient(app) as client:
        connected_state(client, headers)
        assert_public_state(client.get("/api/v1/player/state", headers=headers).json())
        assert_public_queue(client.get("/api/v1/player/queue", headers=headers).json()["items"])
        with client.websocket_connect("/api/v1/playback/ws", headers=headers) as socket:
            socket.send_json({"type": "subscribe"})
            state = socket.receive_json()
            assert state["type"] == "state"
            assert_public_state(state)


def test_only_queue_viewers_receive_marker_coordinates(fake_ma, issue_access) -> None:
    guest, device_id, _ = issue_access(["search", "queue_add"])
    viewer = issue_access(["queue_visibility"])[0]
    with TestClient(app) as client:
        connected_state(client, guest)
        offer = client.get("/api/v1/player/search", headers=guest, params={"q": "song"}).json()["tracks"][0]
        body = {"action": "add_to_queue", "params": {"result_id": offer["result_id"]}}
        assert client.post("/api/v1/player/actions", headers=guest, json=body).json()["applied"]
        fake_ma.push("queue_items_updated", None, "p1")
        wait_until(lambda: len(client.get("/api/v1/player/queue", headers=viewer).json()["items"]) == 3)

        assert client.get("/api/v1/player/queue", headers=guest).json() == {"items": []}
        assert client.get("/api/v1/player/state", headers=guest).json()["queue"] == []
        with client.websocket_connect("/api/v1/playback/ws", headers=guest) as socket:
            socket.send_json({"type": "subscribe"})
            assert socket.receive_json()["queue"] == []
        with client.websocket_connect("/api/v1/playback/ws", headers=viewer) as socket:
            socket.send_json({"type": "subscribe"})
            queue = socket.receive_json()["queue"]
            assert queue[-1] == {
                "queue_item_id": "added-1", "position": 2, "title": "Found", "artist": None,
                "album": None, "duration": None, "marker": {"color_id": 0, "mark_id": 0},
            }
            assert device_id not in str(queue)
            assert all("marker" not in row for row in queue[:-1])


def test_websocket_handshake_without_valid_cookie_is_closed() -> None:
    with TestClient(app) as client:
        for headers in ({}, {"X-HA-User": "user"}, {"Cookie": "gp_access=bad"}):
            with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect(
                "/api/v1/playback/ws", headers={**headers, "Origin": "http://testserver"}
            ):
                pass
            assert closed.value.code == 4401


@pytest.mark.parametrize("origin", [None, "https://evil.example", "https://testserver"])
def test_websocket_rejects_missing_or_mismatched_origin(player_headers, origin) -> None:
    headers = {key: value for key, value in player_headers.items() if key != "Origin"}
    if origin is not None:
        headers["Origin"] = origin
    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect(
            "/api/v1/playback/ws", headers=headers
        ):
            pass
        assert closed.value.code == 4403
        with client.websocket_connect(
            "/api/v1/playback/ws", headers={**player_headers, "Origin": "http://testserver"}
        ) as socket:
            socket.send_json({"type": "subscribe"})
            assert socket.receive_json()["type"] == "state"


@pytest.mark.parametrize(
    ("global_limit", "ip_limit", "second_ip"),
    [(2, 1, "192.0.2.1"), (1, 2, "192.0.2.2")],
    ids=["per-ip", "global"],
)
def test_pending_authentication_consumes_connection_slots(
    monkeypatch, global_limit, ip_limit, second_ip
) -> None:
    monkeypatch.setattr(guest_app, "MAX_WS_CONNECTIONS", global_limit)
    monkeypatch.setattr(guest_app, "MAX_WS_CONNECTIONS_PER_IP", ip_limit)

    async def scenario() -> None:
        started = asyncio.Event()
        calls = 0

        async def refresh(_session) -> bool:
            nonlocal calls
            calls += 1
            if calls == 1:
                started.set()
                await asyncio.Future()
            return False

        async def connect(ip) -> int:
            closed = []

            async def send(message) -> None:
                closed.append(message["code"])

            async def receive():
                return {"type": "websocket.connect"}

            socket = WebSocket(
                {"type": "websocket", "client": (ip, 1234), "scheme": "ws",
                 "headers": [(b"host", b"testserver"), (b"origin", b"http://testserver")]},
                receive, send,
            )
            await guest_app.playback_socket(socket)
            return closed[0]

        monkeypatch.setattr(guest_app.SocketSession, "refresh", refresh)
        pending = asyncio.create_task(connect("192.0.2.1"))
        try:
            await started.wait()
            assert await connect(second_ip) == 1013
            assert calls == 1
        finally:
            pending.cancel()
            with suppress(asyncio.CancelledError):
                await pending

        assert await connect(second_ip) == 4401
        assert await connect(second_ip) == 4401

    asyncio.run(asyncio.wait_for(scenario(), timeout=2))


def test_device_connection_slot_is_reusable_after_disconnect(player_headers) -> None:
    with TestClient(app) as client, ExitStack() as stack:
        for _ in range(2):
            stack.enter_context(client.websocket_connect("/api/v1/playback/ws", headers=player_headers))
        with client.websocket_connect("/api/v1/playback/ws", headers=player_headers):
            with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect(
                "/api/v1/playback/ws", headers=player_headers
            ):
                pass
            assert closed.value.code == 1013
        with client.websocket_connect("/api/v1/playback/ws", headers=player_headers) as socket:
            socket.send_json({"type": "subscribe"})
            assert socket.receive_json()["type"] == "state"


def test_subscription_timeout_does_not_start_fanout(player_headers, monkeypatch) -> None:
    monkeypatch.setattr(guest_app, "WS_SUBSCRIBE_TIMEOUT_SECONDS", 0.05)

    def unexpected_fanout(*args):
        pytest.fail("fan-out started before subscription")

    monkeypatch.setattr(guest_app.hub, "register", unexpected_fanout)
    monkeypatch.setattr(guest_app.ma_proxy, "subscribe", unexpected_fanout)
    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/playback/ws", headers=player_headers
    ) as socket:
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code == 1008
        assert closed.value.reason == "subscription timeout"


@pytest.mark.parametrize("overflow", ["subscribe", "malformed"])
def test_message_over_limit_skips_parsing_authorization_and_snapshot(
    player_headers, monkeypatch, overflow
) -> None:
    now = 0.0
    monkeypatch.setattr(rate_limit, "time", SimpleNamespace(monotonic=lambda: now))
    send_loop = guest_app.hub.send_loop
    identify = guest_app.identify
    snapshot_for = guest_app.ma_proxy.snapshot_for
    loads = guest_app.json.loads
    checks = snapshots = 0

    async def send_without_background_auth(client, queue, _is_authorized):
        await send_loop(client, queue)

    def check_token(token):
        nonlocal checks
        checks += 1
        return identify(token)

    def snapshot(subscriber):
        nonlocal snapshots
        snapshots += 1
        return snapshot_for(subscriber)

    def parse(raw):
        assert raw != "unparsed"
        return loads(raw)

    monkeypatch.setattr(guest_app.hub, "send_loop", send_without_background_auth)
    monkeypatch.setattr(guest_app, "identify", check_token)
    monkeypatch.setattr(guest_app.ma_proxy, "snapshot_for", snapshot)
    monkeypatch.setattr(guest_app, "json", SimpleNamespace(loads=parse))
    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/playback/ws", headers=player_headers
    ) as socket:
        socket.send_json({"type": "subscribe"})
        assert socket.receive_json()["type"] == "state"
        if overflow == "malformed":
            now = 1.0
        repeats = 10 if now else 9
        for _ in range(repeats):
            socket.send_json({"type": "subscribe"})
            assert socket.receive_json()["type"] == "state"
        if overflow == "subscribe":
            socket.send_json({"type": "subscribe"})
        else:
            socket.send_text("unparsed")
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code == 1008
        assert closed.value.reason == "too many messages"
        assert checks == 2 + repeats  # handshake, first subscription, repeated subscriptions
        assert snapshots == 1 + repeats
