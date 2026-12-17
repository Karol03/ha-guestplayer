from app.guest_app import app
from conftest import connected_state
from fastapi.testclient import TestClient


def test_queue_and_search_are_empty_when_denied(fake_ma, issue_access) -> None:
    headers = issue_access(["queue_add", "queue_edit", "queue_clear"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        assert client.get("/api/v1/player/queue", headers=headers).json() == {"items": []}
        assert client.get("/api/v1/player/search?q=x", headers=headers).json() == {
            "tracks": [], "albums": [], "playlists": []}
        assert client.get("/api/v1/player/queue").status_code == 401
    assert fake_ma.commands_named("music/search") == []


def test_queue_search_and_operations(fake_ma, issue_access) -> None:
    headers = issue_access(["search", "queue_add", "queue_visibility", "queue_edit", "queue_clear"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        assert len(client.get("/api/v1/player/queue", headers=headers).json()["items"]) == 2
        found = client.get("/api/v1/player/search?q=song", headers=headers).json()
        assert found["tracks"][0] == {"uri": "library://track/1", "title": "Found", "artist": "Z",
                                      "image_ref": None}

        def act(action, params=None):
            return client.post("/api/v1/player/actions", headers=headers,
                               json={"action": action, "params": params or {}}).json()

        assert act("add_to_queue", {"uri": "library://track/1", "mode": "next"})["applied"] is True
        assert act("remove_item", {"queue_item_id": "a"})["applied"] is True
        assert act("move_item", {"queue_item_id": "a", "new_position": 1})["applied"] is True
        assert act("clear_queue")["applied"] is True
        assert act("move_item", {"queue_item_id": "missing", "new_position": 0})["status"] == "error"
    assert fake_ma.commands_named("player_queues/play_media") == [
        {"queue_id": "p1", "media": "library://track/1", "option": "next"}]
    assert fake_ma.commands_named("player_queues/delete_item") == [{"queue_id": "p1", "item_id_or_index": "a"}]
    assert fake_ma.commands_named("player_queues/move_item") == [
        {"queue_id": "p1", "queue_item_id": "a", "pos_shift": 1}]
    assert len(fake_ma.commands_named("player_queues/clear")) == 1
