import pytest
from app import core, guest_app
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect


@pytest.fixture
def player_dist(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<html>player</html>")
    (tmp_path / "app.js").write_text("console.log(1)")
    monkeypatch.setattr(guest_app, "player_dist", tmp_path)
    return tmp_path


def test_player_pages_and_assets_need_token(issue_access, player_dist) -> None:
    headers = issue_access()[0]
    with TestClient(guest_app.app) as client:
        for path in ("/", "/app.js", "/missing"):
            assert client.get(path).status_code == 404
        assert client.get("/api/v1/health").status_code == 200
        page = client.get("/", headers=headers)
        assert page.status_code == 200 and "player" in page.text
        assert client.get("/app.js", headers=headers).status_code == 200
        assert client.get("/../../etc/passwd", headers=headers).status_code == 404


def _revocations(issue_access):
    headers, device_id, invitation_id = issue_access(["playback_control"])
    yield "device", headers, "UPDATE devices SET active=0 WHERE id=?", device_id
    headers, device_id, invitation_id = issue_access(["playback_control"])
    yield "invitation", headers, "UPDATE invitations SET active=0 WHERE id=?", invitation_id
    headers, device_id, invitation_id = issue_access(["playback_control"])
    yield "ended", headers, "UPDATE invitations SET end_at='2000-01-01T00:00:00+00:00' WHERE id=?", invitation_id


def test_revocation_and_expiry_apply_on_next_request(issue_access, player_dist) -> None:
    with TestClient(guest_app.app) as client:
        for name, headers, sql, key in _revocations(issue_access):
            assert client.get("/api/v1/session", headers=headers).status_code == 200, name
            with core.connect() as db:
                db.execute(sql, (key,))
            assert client.get("/api/v1/session", headers=headers).status_code == 401, name
            assert client.get("/", headers=headers).status_code == 404, name
            with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect(
                "/api/v1/playback/ws", headers=headers
            ):
                pass
            assert closed.value.code == 4401


def test_not_yet_started_invitation_is_refused(issue_access) -> None:
    headers = issue_access(start_offset=3600, end_offset=7200)[0]
    with TestClient(guest_app.app) as client:
        assert client.get("/api/v1/session", headers=headers).status_code == 401


def test_open_socket_refuses_next_message_after_revocation(issue_access) -> None:
    headers, device_id, _ = issue_access()
    with TestClient(guest_app.app) as client, client.websocket_connect(
        "/api/v1/playback/ws", headers=headers
    ) as socket:
        socket.send_json({"type": "subscribe"})
        assert socket.receive_json()["type"] == "state"
        with core.connect() as db:
            db.execute("UPDATE devices SET active=0 WHERE id=?", (device_id,))
        socket.send_json({"type": "subscribe"})
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code == 4401


def test_idle_socket_is_closed_without_client_message_after_revocation(issue_access) -> None:
    headers, device_id, _ = issue_access()
    with TestClient(guest_app.app) as client, client.websocket_connect(
        "/api/v1/playback/ws", headers=headers
    ) as socket:
        socket.send_json({"type": "subscribe"})
        assert socket.receive_json()["type"] == "state"
        with core.connect() as db:
            db.execute("UPDATE devices SET active=0 WHERE id=?", (device_id,))
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code == 4401

def test_closed_sockets_leave_the_hub(issue_access) -> None:
    headers = issue_access(["playback_control"])[0]
    with TestClient(guest_app.app) as client:
        with client.websocket_connect("/api/v1/playback/ws", headers=headers) as socket:
            socket.send_json({"type": "subscribe"})
            assert socket.receive_json()["type"] == "state"
            socket.send_text("not json")  # the server closes the socket itself (4000)
            with pytest.raises(WebSocketDisconnect) as closed:
                socket.receive_json()
            assert closed.value.code == 4000
        with client.websocket_connect("/api/v1/playback/ws", headers=headers) as socket:
            socket.send_json({"type": "nope"})
            with pytest.raises(WebSocketDisconnect):
                socket.receive_json()
        from conftest import wait_until

        wait_until(lambda: guest_app.hub.clients == {})
        with client.websocket_connect("/api/v1/playback/ws", headers=headers) as socket:
            socket.send_json({"type": "subscribe"})
            assert socket.receive_json()["type"] == "state"


def test_websocket_accepts_the_configured_public_origin(issue_access, monkeypatch) -> None:
    monkeypatch.setenv("GUESTPLAYER_PUBLIC_URL", "https://music.example/")
    headers = {**issue_access()[0], "Origin": "https://music.example"}
    with TestClient(guest_app.app) as client, client.websocket_connect(
        "/api/v1/playback/ws", headers=headers
    ) as socket:
        socket.send_json({"type": "subscribe"})
        assert socket.receive_json()["type"] == "state"
