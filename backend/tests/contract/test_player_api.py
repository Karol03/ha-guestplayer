from app.guest_app import app
from fastapi.testclient import TestClient


def test_player_contract(player_headers) -> None:
    with TestClient(app) as client:
        session = client.get("/api/v1/session", headers=player_headers)
        assert session.status_code == 200
        assert session.json()["device_name"] == "Test browser"
        assert "volume" in session.json()["privileges"]


def test_player_routes_require_access_token(issue_access) -> None:
    with TestClient(app) as client:
        for headers in ({}, {"Cookie": "gp_access=malformed"}, {"X-HA-User": "user", "X-Device-Key": "k"}):
            denied = client.get("/api/v1/session", headers=headers)
            assert denied.status_code == 401
            assert denied.json() == {"error": {"code": "unauthorized", "message": "access denied"}}
        assert client.get("/api/v1/health").status_code == 200


def test_old_file_source_routes_are_gone(player_headers) -> None:
    with TestClient(app) as client:
        for path in ("/api/v1/collection", "/api/v1/playback"):
            assert client.get(path, headers=player_headers).headers["content-type"].startswith("text/html")
        assert client.post("/api/v1/playback/commands", headers=player_headers,
                           json={}).status_code in (404, 405)
