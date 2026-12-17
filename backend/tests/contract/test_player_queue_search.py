import pytest
from app.guest_app import app
from conftest import connected_state
from fastapi.testclient import TestClient


def test_queue_and_search_are_empty_when_denied(fake_ma, issue_access) -> None:
    headers = issue_access(["queue_add", "queue_edit", "queue_clear"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        assert client.get("/api/v1/player/queue", headers=headers).json() == {"items": []}
        assert client.get("/api/v1/player/search?q=x", headers=headers).json() == {
            "tracks": [], "albums": [], "playlists": [], "artists": []}
        assert client.get("/api/v1/player/queue").status_code == 401
    assert fake_ma.commands_named("music/search") == []


def test_search_returns_artist_bucket_without_removing_albums(fake_ma, issue_access) -> None:
    headers = issue_access(["search"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        response = client.get("/api/v1/player/search", params={"q": "mixed search"}, headers=headers)
    assert response.status_code == 200
    found = response.json()
    assert found["tracks"][0]["title"] == "Shared Name"
    assert found["artists"] == [
        {"uri": "library://artist/2", "title": "Shared Name", "artist": None, "image_ref": None}]
    assert found["playlists"][0]["title"] == "Guest Mix"
    assert found["albums"][0]["title"] == "Standalone Album"
    [args] = fake_ma.commands_named("music/search")
    assert set(args["media_types"]) == {"track", "album", "playlist", "artist"}
    assert args["search_query"] == "mixed search"


def test_search_preserves_polish_input_and_metadata(fake_ma, issue_access, monkeypatch) -> None:
    headers = issue_access(["search"])[0]
    title, artist = "Zażółć gęślą jaźń", "Łąki Łan"
    query = f"{title} + & %"
    reply = fake_ma._reply

    def polish_reply(message: dict) -> dict:
        response = reply(message)
        if message["command"] == "music/search":
            response["result"]["tracks"][0].update(name=title, artists=[{"name": artist}])
        return response

    monkeypatch.setattr(fake_ma, "_reply", polish_reply)
    with TestClient(app) as client:
        connected_state(client, headers)
        response = client.get("/api/v1/player/search", params={"q": query}, headers=headers)
        assert response.status_code == 200
        track = response.json()["tracks"][0]
        assert (track["title"], track["artist"]) == (title, artist)
    assert [args["search_query"] for args in fake_ma.commands_named("music/search")] == [query]


def test_search_distinguishes_upstream_failure_from_no_matches(fake_ma, issue_access) -> None:
    headers = issue_access(["search"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        empty = client.get("/api/v1/player/search", params={"q": "no match"}, headers=headers)
        failed = client.get("/api/v1/player/search", params={"q": "search failure"}, headers=headers)
    assert empty.status_code == 200
    assert empty.json() == {"tracks": [], "artists": [], "playlists": [], "albums": []}
    assert failed.status_code == 502
    assert failed.json() == {"error": {"code": "search_failed", "message": "music search failed"}}


@pytest.mark.parametrize("reply", [None, {"artists": None}, {"artists": {"name": "Unexpected object"}}])
def test_search_rejects_malformed_upstream_replies(fake_ma, issue_access, monkeypatch, reply) -> None:
    headers = issue_access(["search"])[0]
    original_reply = fake_ma._reply

    def malformed_search_reply(message: dict) -> dict:
        response = original_reply(message)
        if message["command"] == "music/search":
            response["result"] = reply
        return response

    monkeypatch.setattr(fake_ma, "_reply", malformed_search_reply)
    with TestClient(app, raise_server_exceptions=False) as client:
        connected_state(client, headers)
        result = client.get("/api/v1/player/search", params={"q": "song"}, headers=headers)
    assert result.status_code == 502
    assert result.json() == {"error": {"code": "search_failed", "message": "music search failed"}}


def test_search_offers_tracks_and_playlists_but_not_artists_for_queueing(fake_ma, issue_access) -> None:
    headers = issue_access(["search", "queue_add"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        found = client.get("/api/v1/player/search", params={"q": "mixed search"}, headers=headers).json()
        for category in ("tracks", "playlists", "artists"):
            result = client.post("/api/v1/player/actions", headers=headers, json={
                "action": "add_to_queue", "params": {"uri": found[category][0]["uri"], "mode": "end"},
            })
            if category == "artists":
                assert result.status_code == 422
            else:
                assert result.json()["applied"] is True
    assert fake_ma.commands_named("player_queues/play_media") == [
        {"queue_id": "p1", "media": found["tracks"][0]["uri"], "option": "add"},
        {"queue_id": "p1", "media": ["library://track/4", "library://track/5"], "option": "add"},
    ]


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
        assert act("move_item", {"queue_item_id": "a", "new_position": 1})["applied"] is True
        assert act("remove_item", {"queue_item_id": "a"})["applied"] is True
        assert act("clear_queue")["applied"] is True
        assert act("move_item", {"queue_item_id": "missing", "new_position": 0})["status"] == "error"
    assert fake_ma.commands_named("player_queues/play_media") == [
        {"queue_id": "p1", "media": "library://track/1", "option": "next"}]
    assert fake_ma.commands_named("player_queues/delete_item") == [{"queue_id": "p1", "item_id_or_index": "a"}]
    assert fake_ma.commands_named("player_queues/move_item") == [
        {"queue_id": "p1", "queue_item_id": "a", "pos_shift": 1}]
    assert len(fake_ma.commands_named("player_queues/clear")) == 1


@pytest.mark.parametrize(("category", "mode", "uri", "partial"), [
    ("albums", "next", "library://album/3", False),
    ("playlists", "end", "library://playlist/4", True),
])
def test_oversized_collections_are_not_queued(fake_ma, issue_access, monkeypatch, category, mode, uri, partial) -> None:
    fake_ma.album_tracks = [{"uri": "library://track/1"}] * 21
    original_reply = fake_ma._reply

    def reply(message):
        response = original_reply(message)
        if partial and message["command"] == "music/playlists/playlist_tracks":
            response.update(partial=True, result=[{"uri": "library://track/1"}] * 500)
        return response

    monkeypatch.setattr(fake_ma, "_reply", reply)
    headers = issue_access(["search", "queue_add"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        result = client.get("/api/v1/player/search?q=mixed+search", headers=headers).json()
        assert result[category][0]["uri"] == uri
        denied = client.post("/api/v1/player/actions", headers=headers, json={
            "action": "add_to_queue", "params": {"uri": uri, "mode": mode},
        }).json()
        assert (denied["applied"], denied["status"]) == (False, "queue_add_limit")
    assert fake_ma.commands_named("player_queues/play_media") == []
