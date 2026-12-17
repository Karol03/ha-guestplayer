from app.guest_app import app
from conftest import connected_state
from fastapi.testclient import TestClient


def test_queue_journey(fake_ma, issue_access) -> None:
    headers = issue_access(["queuing", "queue_visibility", "queue_operations", "stop"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        track = client.get("/api/v1/player/search?q=found", headers=headers).json()["tracks"][0]
        added = client.post("/api/v1/player/actions", headers=headers,
                            json={"action": "add_to_queue", "params": {"uri": track["uri"], "mode": "end"}})
        assert added.json()["applied"] is True
        fake_ma.items.append({"queue_item_id": "c", "name": "Found"})
        fake_ma.push("queue_items_updated", None, "p1")
        from conftest import wait_until

        wait_until(lambda: len(client.get("/api/v1/player/queue", headers=headers).json()["items"]) == 3)
        client.post("/api/v1/player/actions", headers=headers,
                    json={"action": "remove_item", "params": {"queue_item_id": "c"}})
        client.post("/api/v1/player/actions", headers=headers, json={"action": "clear_queue"})
    assert fake_ma.commands_named("player_queues/delete_item")[0]["item_id_or_index"] == "c"
    assert len(fake_ma.commands_named("player_queues/clear")) == 1
