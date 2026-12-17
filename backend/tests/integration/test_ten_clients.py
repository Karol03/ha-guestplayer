from contextlib import ExitStack

from app.guest_app import app
from fastapi.testclient import TestClient


def test_ten_clients_receive_authoritative_snapshot(issue_access) -> None:
    headers = [issue_access()[0] for _ in range(10)]
    with TestClient(app) as client, ExitStack() as stack:
        sockets = [
            stack.enter_context(
                client.websocket_connect("/api/v1/playback/ws", headers=device_headers)
            )
            for device_headers in headers
        ]
        for socket in sockets:
            socket.send_json({"type": "subscribe"})
        assert all(socket.receive_json()["type"] == "state" for socket in sockets)
