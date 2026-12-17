from app.guest_app import app
from conftest import connected_state, wait_until
from fastapi.testclient import TestClient


def test_queue_journey(fake_ma, issue_access) -> None:
    headers = issue_access(["search", "queue_add", "queue_visibility", "queue_clear"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        track = client.get("/api/v1/player/search?q=found", headers=headers).json()["tracks"][0]
        added = client.post("/api/v1/player/actions", headers=headers,
                            json={"action": "add_to_queue",
                                  "params": {"result_id": track["result_id"], "mode": "end"}})
        assert added.json()["applied"] is True
        fake_ma.push("queue_items_updated", None, "p1")
        wait_until(lambda: len(client.get("/api/v1/player/queue", headers=headers).json()["items"]) == 3)
        client.post("/api/v1/player/actions", headers=headers,
                    json={"action": "remove_item", "params": {"queue_item_id": "added-1"}})
        client.post("/api/v1/player/actions", headers=headers, json={"action": "clear_queue"})
    assert fake_ma.commands_named("player_queues/delete_item")[0]["item_id_or_index"] == "added-1"
    assert len(fake_ma.commands_named("player_queues/clear")) == 1


def test_queue_limit_uses_fresh_state_and_matches_http_and_websocket(fake_ma, issue_access) -> None:
    headers = issue_access(["search", "queue_add"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        # These edits deliberately do not publish an event to the proxy.
        fake_ma.items = [{"queue_item_id": f"entry-{i}"} for i in range(350)]
        fake_ma.queue["current_index"] = 250  # 99 waiting, behind a long playback history
        track = client.get("/api/v1/player/search?q=found", headers=headers).json()["tracks"][0]
        action = {"action": "add_to_queue", "params": {"result_id": track["result_id"], "mode": "end"}}
        assert client.post("/api/v1/player/actions", headers=headers, json=action).json()["applied"]
        response = client.post("/api/v1/player/actions", headers=headers, json=action).json()
        assert (response["applied"], response["status"]) == (False, "queue_full")
        with client.websocket_connect("/api/v1/playback/ws", headers=headers) as socket:
            socket.send_json({"type": "subscribe"})
            socket.send_json({"type": "action", "id": "full", **action})
            for _ in range(5):
                result = socket.receive_json()
                if result["type"] == "result":
                    break
            assert result == {"type": "result", "id": "full", **response}
        fake_ma.items.extend({"queue_item_id": f"external-{i}"} for i in range(150))
        assert client.post("/api/v1/player/actions", headers=headers, json=action).json() == response
    assert len(fake_ma.commands_named("player_queues/play_media")) == 1


def test_device_quota_follows_pending_entries_across_devices_and_queue_changes(fake_ma, issue_access) -> None:
    headers = issue_access(["search", "queue_add", "queue_clear"])[0]
    other = issue_access(["search", "queue_add"])[0]
    fake_ma.album_tracks = [{"uri": "library://track/1"}] * 20
    with TestClient(app) as client:
        connected_state(client, headers)
        found, other_found = [
            client.get("/api/v1/player/search?q=mixed+search", headers=guest).json()
            for guest in (headers, other)
        ]

        def act(guest, action, **params):
            return client.post("/api/v1/player/actions", headers=guest,
                               json={"action": action, "params": params}).json()

        album, track = found["albums"][0]["result_id"], found["tracks"][0]["result_id"]
        assert act(headers, "add_to_queue", result_id=album)["applied"]
        assert act(headers, "add_to_queue", result_id=album)["applied"]
        assert act(headers, "add_to_queue", result_id=track)["status"] == "device_queue_limit"
        assert act(other, "add_to_queue", result_id=other_found["tracks"][0]["result_id"])["applied"]
        assert act(headers, "remove_item", queue_item_id="added-2")["applied"]
        assert act(headers, "add_to_queue", result_id=track)["applied"]
        fake_ma.queue["current_index"] = 2  # the first added track is now playing
        assert act(headers, "add_to_queue", result_id=track)["applied"]
        assert act(headers, "add_to_queue", result_id=track)["status"] == "device_queue_limit"
        assert act(headers, "clear_queue")["applied"]
        assert act(headers, "add_to_queue", result_id=album)["applied"]
