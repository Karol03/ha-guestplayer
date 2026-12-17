import pytest
from app.guest_app import app
from conftest import connected_state
from fastapi.testclient import TestClient


def test_actions_reach_ma_only_with_privilege(fake_ma, issue_access) -> None:
    allowed = issue_access(["playback_control"])[0]
    denied = issue_access(["volume"])[0]
    with TestClient(app) as client:
        connected_state(client, allowed)
        ok = client.post("/api/v1/player/actions", headers=allowed, json={"action": "play"})
        assert ok.status_code == 200
        assert ok.json() == {"applied": True, "status": "ok"}
        assert fake_ma.commands_named("player_queues/play") == [{"queue_id": "p1"}]

        response = client.post("/api/v1/player/actions", headers=denied, json={"action": "pause"})
        assert response.status_code == 200
        assert response.json() == {"applied": False, "status": "ok"}
        for headers in ({}, {"Cookie": "gp_access=bad"}):
            response = client.post("/api/v1/player/actions", headers={**headers, "Origin": "http://testserver"},
                                   json={"action": "pause"})
            assert response.status_code == 401
        assert fake_ma.commands_named("player_queues/pause") == []


def test_http_action_preserves_unicode_queue_identifier(fake_ma, issue_access) -> None:
    headers = issue_access(["queue_clear"])[0]
    item_id = "utwór-Łąka"
    fake_ma.items[0]["queue_item_id"] = item_id
    with TestClient(app) as client:
        connected_state(client, headers)
        response = client.post("/api/v1/player/actions", headers=headers,
                               json={"action": "remove_item", "params": {"queue_item_id": item_id}})
        assert response.json() == {"applied": True, "status": "ok"}
    assert fake_ma.commands_named("player_queues/delete_item") == [
        {"queue_id": "p1", "item_id_or_index": item_id}]


@pytest.mark.parametrize("origin", [None, "null", "https://music.example", "http://music.example",
                                   "http://music.example:8443/path", "http://[broken"])
def test_actions_reject_missing_or_mismatched_origins(fake_ma, issue_access, origin) -> None:
    headers = issue_access(["playback_control"])[0]
    del headers["Origin"]
    if origin is not None:
        headers["Origin"] = origin
    with TestClient(app, base_url="http://music.example:8443") as client:
        connected_state(client, headers)
        refused = client.post("/api/v1/player/actions", headers=headers, json={"action": "pause"})
        assert refused.status_code == 403
        assert fake_ma.commands_named("player_queues/pause") == []
        applied = client.post("/api/v1/player/actions", headers={**headers, "Origin": "http://music.example:8443"},
                              json={"action": "pause"})
        assert applied.json()["applied"] is True


def test_actions_reject_scheme_mismatch_and_untrusted_forwarded_proto(issue_access) -> None:
    headers = {**issue_access(["playback_control"])[0], "Origin": "https://testserver", "X-Forwarded-Proto": "https"}
    with TestClient(app) as client:
        assert client.post("/api/v1/player/actions", headers=headers, json={"action": "pause"}).status_code == 403


def test_volume_and_seek_are_mapped(fake_ma, issue_access) -> None:
    headers = issue_access(["volume", "seek"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        client.post("/api/v1/player/actions", headers=headers, json={"action": "set_volume", "params": {"volume": 55}})
        client.post("/api/v1/player/actions", headers=headers, json={"action": "seek", "params": {"position_seconds": 12}})
    assert fake_ma.commands_named("players/cmd/volume_set") == [{"player_id": "p1", "volume_level": 55}]
    assert fake_ma.commands_named("player_queues/seek") == [{"queue_id": "p1", "position": 12}]


def test_removed_actions_are_unknown_even_with_all_privileges(fake_ma, issue_access) -> None:
    from app.services.invitations import PRIVILEGES

    headers = issue_access(PRIVILEGES)[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        for action, params in [
            ("shuffle", {"enabled": True}),
            ("repeat", {"mode": "all"}),
            ("play_item", {"queue_item_id": "a"}),
        ]:
            response = client.post("/api/v1/player/actions", headers=headers,
                                   json={"action": action, "params": params})
            assert response.status_code == 422
            assert response.json()["error"]["message"] == "unknown action"
    for command in ("shuffle", "repeat", "play_index"):
        assert fake_ma.commands_named(f"player_queues/{command}") == []


def test_malformed_requests_are_422(fake_ma, issue_access) -> None:
    headers = issue_access(["volume"])[0]
    with TestClient(app) as client:
        for body in ({}, {"action": "explode"}, {"action": "set_volume", "params": {"volume": 500}},
                     {"action": "set_volume", "params": {"volume": "x"}}):
            assert client.post("/api/v1/player/actions", headers=headers, json=body).status_code == 422


@pytest.mark.parametrize(("action", "params", "key", "privilege", "command"), [
    ("seek", {"position_seconds": 43_201}, "position_seconds", "seek", "player_queues/seek"),
    ("move_item", {"queue_item_id": "a", "new_position": 10_001}, "new_position", "queue_edit",
     "player_queues/move_item"),
])
def test_out_of_range_positions_are_422(fake_ma, issue_access, action, params, key, privilege, command) -> None:
    headers = issue_access([privilege])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        response = client.post("/api/v1/player/actions", headers=headers, json={"action": action, "params": params})
        assert response.status_code == 422
        assert response.json()["error"]["message"] == f"{key} is out of range"
    assert fake_ma.commands_named(command) == []


def test_ma_rejection_is_reported_as_error(fake_ma, issue_access) -> None:
    headers = issue_access(["track_navigation"])[0]
    fake_ma.fail_commands.add("player_queues/next")
    with TestClient(app) as client:
        connected_state(client, headers)
        body = client.post("/api/v1/player/actions", headers=headers, json={"action": "next"}).json()
    assert (body["applied"], body["status"]) == (False, "error")


def test_flooding_actions_gets_429_with_retry_after(fake_ma, issue_access) -> None:
    from app.services.ma_proxy import ACTIONS_PER_MINUTE

    headers = issue_access(["playback_control"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        for _ in range(ACTIONS_PER_MINUTE):
            assert client.post("/api/v1/player/actions", headers=headers,
                               json={"action": "pause"}).status_code == 200
        limited = client.post("/api/v1/player/actions", headers=headers, json={"action": "pause"})
        assert limited.status_code == 429
        assert int(limited.headers["retry-after"]) >= 1
