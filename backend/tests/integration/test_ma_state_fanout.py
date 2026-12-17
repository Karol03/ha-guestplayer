import json

import pytest
from app.guest_app import app
from conftest import connected_state, wait_until
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect


def receive_until(socket, predicate, limit: int = 20):
    for _ in range(limit):
        message = socket.receive_json()
        if predicate(message):
            return message
    raise AssertionError("expected message not received")


def test_ma_changes_fan_out_to_all_clients_with_per_client_privileges(fake_ma, issue_access) -> None:
    plain = issue_access(["playback_control"])[0]
    viewer = issue_access(["queue_visibility"])[0]
    with TestClient(app) as client:
        connected_state(client, plain)
        with client.websocket_connect("/api/v1/playback/ws", headers=plain) as one, \
                client.websocket_connect("/api/v1/playback/ws", headers=viewer) as two:
            for socket in (one, two):
                socket.send_json({"type": "subscribe"})
            first = receive_until(one, lambda m: m["type"] == "state")
            assert first["player"]["state"] == "paused"
            receive_until(two, lambda m: m["type"] == "state")

            fake_ma.push("player_updated", {**fake_ma.players[0], "playback_state": "playing"}, "p1")
            for socket in (one, two):
                state = receive_until(socket, lambda m: m["type"] == "state"
                                      and m["player"]["state"] == "playing")
                assert state["connection"]["status"] == "connected"
            fake_ma.items.append({"queue_item_id": "c", "name": "Three"})
            fake_ma.push("queue_items_updated", None, "p1")
            seen_by_viewer = receive_until(two, lambda m: m["type"] == "state" and len(m["queue"]) == 3)
            assert seen_by_viewer["queue"][2]["title"] == "Three"
            assert receive_until(one, lambda m: m["type"] == "state" and m["queue"] == []) is not None


def test_upcoming_queue_tracks_playback_and_external_reorder(fake_ma, issue_access) -> None:
    headers = issue_access(["queue_visibility", "queue_edit"])[0]
    fake_ma.items += [
        {"queue_item_id": "c", "name": "Three"},
        {"queue_item_id": "d", "name": "Four"},
    ]
    with TestClient(app) as client:
        connected_state(client, headers)
        with client.websocket_connect("/api/v1/playback/ws", headers=headers) as socket:
            socket.send_json({"type": "subscribe"})
            receive_until(socket, lambda m: m["type"] == "state")

            fake_ma.queue.update(current_index=1, current_item=fake_ma.items[1])
            fake_ma.push("queue_updated", fake_ma.queue, "p1")
            state = receive_until(socket, lambda m: m["type"] == "state"
                                  and m["track"]["title"] == "Two")
            assert [item["queue_item_id"] for item in state["queue"]] == ["c", "d"]

            fake_ma.items[2:] = [fake_ma.items[3], fake_ma.items[2]]
            fake_ma.queue["items_last_updated"] = 1.0
            fake_ma.push("queue_updated", fake_ma.queue, "p1")
            state = receive_until(socket, lambda m: m["type"] == "state")
            assert [item["queue_item_id"] for item in state["queue"]] == ["d", "c"]
            assert [item["position"] for item in state["queue"]] == [0, 1]
            assert client.get("/api/v1/player/queue", headers=headers).json()["items"] == state["queue"]

            moved = client.post("/api/v1/player/actions", headers=headers,
                                json={"action": "move_item", "params": {"queue_item_id": "c", "new_position": 0}})
            assert moved.json()["applied"] is True
            same_position = client.post(
                "/api/v1/player/actions", headers=headers,
                json={"action": "move_item", "params": {"queue_item_id": "d", "new_position": 0}})
            assert same_position.json()["applied"] is False
            assert fake_ma.commands_named("player_queues/move_item") == [
                {"queue_id": "p1", "queue_item_id": "c", "pos_shift": -1},
            ]

            fake_ma.queue.update(current_index=3, current_item=fake_ma.items[3])
            fake_ma.push("queue_updated", fake_ma.queue, "p1")
            state = receive_until(socket, lambda m: m["type"] == "state" and m["track"]["title"] == "Three")
            assert state["queue"] == []


def test_upcoming_queue_starts_after_current_track_beyond_first_page(fake_ma, issue_access) -> None:
    headers = issue_access(["queue_visibility"])[0]
    fake_ma.items = [{"queue_item_id": str(i), "name": f"Track {i}"} for i in range(203)]
    fake_ma.queue.update(current_index=200, current_item=fake_ma.items[200])
    with TestClient(app) as client:
        state = connected_state(client, headers)
        assert [item["queue_item_id"] for item in state["queue"]] == ["201", "202"]


def test_websocket_actions_reply_with_results(fake_ma, issue_access) -> None:
    headers = issue_access(["playback_control"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        with client.websocket_connect("/api/v1/playback/ws", headers=headers) as socket:
            socket.send_json({"type": "subscribe"})
            socket.send_json({"type": "action", "id": "1", "action": "pause"})
            socket.send_json({"type": "action", "id": "2", "action": "next"})
            socket.send_json({"type": "action", "id": "3", "action": "set_volume", "params": {"volume": -1}})
            results = {}
            while len(results) < 3:
                message = socket.receive_json()
                if message["type"] == "result":
                    results[message["id"]] = message
            assert results["1"]["applied"] is True
            assert results["2"]["applied"] is False and results["2"]["status"] == "ok"
            assert results["3"]["status"] == "error"
        wait_until(lambda: fake_ma.commands_named("player_queues/pause"))
        assert fake_ma.commands_named("player_queues/next") == []


def test_playback_websocket_preserves_polish_text_in_both_directions(fake_ma, issue_access) -> None:
    headers = issue_access(["playback_control", "queue_visibility"])[0]
    request_id, title = "żądanie-Łódź", "Zażółć gęślą jaźń"
    with TestClient(app) as client:
        connected_state(client, headers)
        with client.websocket_connect("/api/v1/playback/ws", headers=headers) as socket:
            socket.send_json({"type": "subscribe"})
            receive_until(socket, lambda m: m["type"] == "state")
            socket.send_text(json.dumps({"type": "action", "id": request_id, "action": "pause"},
                                        ensure_ascii=False))
            result = receive_until(socket, lambda m: m["type"] == "result")
            assert (result["id"], result["applied"]) == (request_id, True)

            fake_ma.items.append({"queue_item_id": "ł", "name": title})
            fake_ma.push("queue_items_updated", None, "p1")
            state = receive_until(socket, lambda m: m["type"] == "state" and len(m["queue"]) == 3)
            assert (state["queue"][2]["queue_item_id"], state["queue"][2]["title"]) == ("ł", title)


def test_malformed_websocket_message_closes_the_socket(fake_ma, issue_access) -> None:
    headers = issue_access(["playback_control"])[0]
    with TestClient(app) as client, client.websocket_connect("/api/v1/playback/ws", headers=headers) as socket:
        socket.send_text("not json")
        with pytest.raises(WebSocketDisconnect) as closed:
            while True:
                socket.receive_json()
        assert closed.value.code == 4000
