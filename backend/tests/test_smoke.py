from app.guest_app import app
from fastapi.testclient import TestClient


def test_health_and_session(player_headers) -> None:
    with TestClient(app) as client:
        assert client.get("/api/v1/health").json()["status"] == "ok"
        assert client.get("/api/v1/session", headers=player_headers).status_code == 200
