from app.guest_app import app
from conftest import connected_state
from fastapi.testclient import TestClient


def test_player_endpoints_require_a_valid_token(fake_ma, issue_access) -> None:
    headers = issue_access(["playback_control"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        for anonymous in ({}, {"Cookie": "gp_access=bad"}):
            for path in ("/api/v1/player/state", "/api/v1/player/queue", "/api/v1/player/search?q=x"):
                response = client.get(path, headers=anonymous)
                assert response.status_code == 401
                assert "connection" not in response.text
            assert client.post("/api/v1/player/actions", headers={**anonymous, "Origin": "http://testserver"},
                               json={"action": "pause"}).status_code == 401
    assert fake_ma.commands_named("player_queues/pause") == []


def test_state_shape_and_queue_visibility(fake_ma, issue_access) -> None:
    plain = issue_access(["playback_control"])[0]
    viewer = issue_access(["queue_visibility"])[0]
    with TestClient(app) as client:
        state = connected_state(client, plain)
        assert state["player"]["name"] == "Kitchen"
        assert state["track"]["title"] == "Song"
        assert state["track"]["artist"] == "Artist"
        assert state["queue"] == []
        queue = client.get("/api/v1/player/state", headers=viewer).json()["queue"]
        assert [item["title"] for item in queue] == ["One", "Two"]
        assert queue[1]["position"] == 1
