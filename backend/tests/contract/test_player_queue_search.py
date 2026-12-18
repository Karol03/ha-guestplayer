import asyncio

import httpx
import pytest
from app.guest_app import app
from app.services import search_artwork
from conftest import connected_state
from fake_music_assistant import BLUE_ART, RED_ART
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
    [artist] = found["artists"]
    assert artist["title"] == "Shared Name"
    assert artist["can_queue"] is False
    assert found["playlists"][0]["title"] == "Guest Mix"
    assert found["albums"][0]["title"] == "Standalone Album"
    [args] = fake_ma.commands_named("music/search")
    assert set(args["media_types"]) == {"track", "album", "playlist", "artist"}
    assert args["search_query"] == "mixed search"


def test_search_offers_artwork_only_to_searching_device(fake_ma, issue_access) -> None:
    headers = issue_access(["search"])[0]
    other_device = issue_access(["search"])[0]
    without_search = issue_access(["queue_add"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        result = client.get("/api/v1/player/search?q=artwork+search", headers=headers)
        found = result.json()
        red, blue, missing, unsupported = found["tracks"]
        [artist] = found["artists"]
        [playlist] = found["playlists"]
        [album] = found["albums"]
        assert red["title"] == blue["title"]
        assert not artist["can_queue"]
        assert all("has_artwork" not in item for item in (album, missing, unsupported))
        assert all(private not in result.text for private in ("/private/artwork", "red-art", "blue-art"))
        assert not fake_ma.artwork_requests

        for item, image in ((red, RED_ART), (blue, BLUE_ART), (artist, BLUE_ART), (playlist, RED_ART)):
            assert item["has_artwork"] is True
            url = f"/api/v1/player/search-artwork/{item['result_id']}"
            response = client.get(url, headers=headers)
            assert response.status_code == 200 and response.content == image
            assert response.headers["content-type"] == "image/png"
            assert response.headers["x-content-type-options"] == "nosniff"
            assert response.headers["cache-control"] == "private, no-store"
        assert client.get(url).status_code == 401
        assert client.get(url, headers=without_search).status_code == 403
        assert client.get(url, headers=other_device).status_code == 404
        assert len(fake_ma.artwork_requests) == 4


def test_search_projects_only_the_result_artwork_source(fake_ma, issue_access) -> None:
    headers = issue_access(["search"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        response = client.get("/api/v1/player/search", params={"q": "provider artwork"}, headers=headers)
        assert response.status_code == 200
        found = response.json()
        tracks = found["tracks"]
        assert [item.get("artwork_source") for item in tracks] == [
            "spotify", "youtube", "spotify", "local_library", None, None, None, None, None,
        ]
        assert tracks[0]["title"] == tracks[1]["title"]
        assert tracks[0]["can_queue"] and not tracks[1]["can_queue"]
        assert found["artists"][0]["artwork_source"] == "apple_music"
        assert found["playlists"][0]["artwork_source"] == "tidal"
        for item in (*tracks[4:], *found["albums"]):
            assert "artwork_source" not in item
        assert all(item.get("has_artwork") is True for item in tracks[:8])
        assert "has_artwork" not in tracks[8]
        assert "has_artwork" not in found["albums"][0]
        for item in tracks + found["artists"] + found["playlists"] + found["albums"]:
            assert item.keys() <= {"result_id", "title", "artist", "can_queue", "has_artwork", "artwork_source"}
        assert not fake_ma.artwork_requests
        artwork = client.get(f"/api/v1/player/search-artwork/{tracks[0]['result_id']}", headers=headers)
        assert artwork.status_code == 200 and artwork.content == RED_ART


def test_search_artwork_rejects_unavailable_upstream_responses(fake_ma, issue_access) -> None:
    headers = issue_access(["search"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        tracks = client.get("/api/v1/player/search?q=artwork+errors", headers=headers).json()["tracks"]
        for item in tracks[:4]:
            assert item["has_artwork"] is True
            response = client.get(f"/api/v1/player/search-artwork/{item['result_id']}", headers=headers)
            assert response.status_code == 404
            assert response.json()["error"]["message"] == "artwork unavailable"
        assert len(fake_ma.artwork_requests) == 4


def test_search_artwork_deadline_returns_not_found_and_frees_capacity(fake_ma, issue_access, monkeypatch) -> None:
    headers = issue_access(["search"])[0]
    monkeypatch.setattr(search_artwork, "MAX_FETCHES", 1)
    monkeypatch.setattr(search_artwork, "FETCH_TIMEOUT_SECONDS", 0.05)

    async def fetch_raster(url: str) -> tuple[str, bytes]:
        if "/delayed?" in url:
            await asyncio.sleep(1)
        return "image/png", RED_ART

    monkeypatch.setattr(search_artwork, "_fetch_raster", fetch_raster)
    with TestClient(app) as client:
        connected_state(client, headers)
        [_, _, _, _, delayed] = client.get(
            "/api/v1/player/search?q=artwork+errors", headers=headers,
        ).json()["tracks"]
        [ready, *_] = client.get("/api/v1/player/search?q=artwork+search", headers=headers).json()["tracks"]
        prefix = "/api/v1/player/search-artwork/"
        timeout = client.get(prefix + delayed["result_id"], headers=headers)
        assert timeout.status_code == 404
        assert timeout.json()["error"]["message"] == "artwork unavailable"
        response = client.get(prefix + ready["result_id"], headers=headers)
        assert response.status_code == 200 and response.content == RED_ART


def test_search_artwork_saturation_does_not_start_another_fetch(fake_ma, issue_access, monkeypatch) -> None:
    headers = issue_access(["search"])[0]
    monkeypatch.setattr(search_artwork, "MAX_FETCHES", 1)

    async def exercise(first_url: str, second_url: str) -> None:
        entered, release = asyncio.Event(), asyncio.Event()
        upstream_calls: list[str] = []

        async def fetch_raster(url: str) -> tuple[str, bytes]:
            upstream_calls.append(url)
            if len(upstream_calls) == 1:
                entered.set()
                await release.wait()
            return "image/png", RED_ART

        monkeypatch.setattr(search_artwork, "_fetch_raster", fetch_raster)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver", headers=headers,
        ) as client:
            in_flight = asyncio.create_task(client.get(first_url))
            try:
                await asyncio.wait_for(entered.wait(), timeout=2)
                response = await client.get(second_url)
                assert response.status_code == 429
                assert response.json()["error"]["code"] == "rate_limited"
                assert len(upstream_calls) == 1
            finally:
                release.set()
                completed = await in_flight
            assert completed.status_code == 200

    with TestClient(app) as client:
        connected_state(client, headers)
        [first, second, *_] = client.get("/api/v1/player/search?q=artwork+search", headers=headers).json()["tracks"]
        prefix = "/api/v1/player/search-artwork/"
        assert client.portal is not None
        client.portal.call(exercise, prefix + first["result_id"], prefix + second["result_id"])


def test_search_artwork_expires_and_evicts_oldest_offer(fake_ma, issue_access, monkeypatch) -> None:
    stamp = 0.0
    monkeypatch.setattr(search_artwork, "monotonic", lambda: stamp)
    monkeypatch.setattr(search_artwork, "MAX_OFFERS", 4)
    headers = issue_access(["search"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        query = "/api/v1/player/search?q=artwork+search"
        first = client.get(query, headers=headers).json()["tracks"][0]
        second = client.get(query, headers=headers).json()["tracks"][0]
        prefix = "/api/v1/player/search-artwork/"
        assert client.get(prefix + first["result_id"], headers=headers).status_code == 404
        assert client.get(prefix + second["result_id"], headers=headers).status_code == 200
        stamp += search_artwork.OFFER_TTL_SECONDS
        assert client.get(prefix + second["result_id"], headers=headers).status_code == 404
        assert len(fake_ma.artwork_requests) == 1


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


def test_search_hides_upstream_identifiers_and_offers_only_queueable_results(
    fake_ma, issue_access, monkeypatch,
) -> None:
    original_reply = fake_ma._reply

    def reply(message):
        response = original_reply(message)
        if message["command"] == "music/search":
            result = response["result"]
            result["tracks"].append({"uri": "builtin://track/private-source", "name": "Unavailable"})
            for bucket in result.values():
                for item in bucket:
                    item["image"] = {"path": "/private/artwork"}
        return response

    monkeypatch.setattr(fake_ma, "_reply", reply)
    headers = issue_access(["search", "queue_add"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        response = client.get("/api/v1/player/search", params={"q": "mixed search"}, headers=headers)
        found = response.json()
        assert all(value not in response.text for value in ("://", "private-source", "/private/artwork"))
        results = [item for bucket in found.values() for item in bucket]
        assert all(set(item) == {"result_id", "title", "artist", "can_queue"} for item in results)
        assert len({item["result_id"] for item in results}) == len(results)
        for item, can_queue in (
            (found["tracks"][0], True), (found["playlists"][0], True),
            (found["artists"][0], False), (found["tracks"][1], False),
        ):
            assert item["can_queue"] is can_queue
            result = client.post("/api/v1/player/actions", headers=headers, json={
                "action": "add_to_queue", "params": {"result_id": item["result_id"], "mode": "end"},
            })
            if can_queue:
                assert result.json()["applied"] is True
            else:
                assert result.status_code == 422
    assert fake_ma.commands_named("player_queues/play_media") == [
        {"queue_id": "p1", "media": "library://track/2", "option": "add"},
        {"queue_id": "p1", "media": ["library://track/4", "library://track/5"], "option": "add"},
    ]


def test_queue_search_and_operations(fake_ma, issue_access) -> None:
    headers = issue_access(["search", "queue_add", "queue_visibility", "queue_edit", "queue_clear"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        assert len(client.get("/api/v1/player/queue", headers=headers).json()["items"]) == 2
        found = client.get("/api/v1/player/search?q=song", headers=headers).json()
        [track] = found["tracks"]
        assert (track["title"], track["artist"], track["can_queue"]) == ("Found", "Z", True)

        def act(action, params=None):
            return client.post("/api/v1/player/actions", headers=headers,
                               json={"action": action, "params": params or {}}).json()

        assert act("add_to_queue", {"result_id": track["result_id"], "mode": "next"})["applied"] is True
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


@pytest.mark.parametrize(("category", "mode", "partial"), [
    ("albums", "next", False),
    ("playlists", "end", True),
])
def test_oversized_collections_are_not_queued(fake_ma, issue_access, monkeypatch, category, mode, partial) -> None:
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
        denied = client.post("/api/v1/player/actions", headers=headers, json={
            "action": "add_to_queue", "params": {"result_id": result[category][0]["result_id"], "mode": mode},
        }).json()
        assert (denied["applied"], denied["status"]) == (False, "queue_add_limit")
    assert fake_ma.commands_named("player_queues/play_media") == []
