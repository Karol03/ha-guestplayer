import pytest
from app.guest_app import app
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect


def test_websocket_requires_access_token_and_subscription(player_headers) -> None:
    with TestClient(app) as client, client.websocket_connect(
        "/api/v1/playback/ws", headers=player_headers
    ) as socket:
        socket.send_json({"type": "subscribe"})
        assert socket.receive_json()["type"] == "state"


def test_websocket_handshake_without_valid_cookie_is_closed() -> None:
    with TestClient(app) as client:
        for headers in ({}, {"X-HA-User": "user"}, {"Cookie": "gp_access=bad"}):
            with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect(
                "/api/v1/playback/ws", headers=headers
            ):
                pass
            assert closed.value.code == 4401


def test_websocket_rejects_cross_site_origin(player_headers) -> None:
    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect) as closed, client.websocket_connect(
            "/api/v1/playback/ws", headers={**player_headers, "Origin": "https://evil.example"}
        ):
            pass
        assert closed.value.code == 4403
        with client.websocket_connect(
            "/api/v1/playback/ws", headers={**player_headers, "Origin": "http://testserver"}
        ) as socket:
            socket.send_json({"type": "subscribe"})
            assert socket.receive_json()["type"] == "state"
