"""The player API behind the Home Assistant dashboard card."""

import pytest
from app import admin_app, core
from app.guest_app import app
from conftest import wait_until
from fastapi.testclient import TestClient

KEY = "fixture-key"
USER = {
    "X-GuestPlayer-Dashboard": KEY, "X-HA-Verified-User": "owner", "X-HA-Verified-Source": "supervisor",
    "X-HA-Verified-Groups": "system-admin", "X-GuestPlayer-CSRF": "1",
}
STATE = "/api/v1/dashboard/state"
ACTIONS = "/api/v1/dashboard/actions"


@pytest.fixture(autouse=True)
def dashboard_key(monkeypatch):
    monkeypatch.setenv("GUESTPLAYER_DASHBOARD_KEY", KEY)
    monkeypatch.delenv("GUESTPLAYER_ADMIN_ONLY", raising=False)
    monkeypatch.delenv("GUESTPLAYER_ADMIN_INGRESS_READY", raising=False)


def connected(client):
    return wait_until(lambda: (state := client.get(STATE, headers=USER).json())["player"] and state)


def without(*names):
    return {name: value for name, value in USER.items() if name not in names}


@pytest.mark.parametrize("sent", [None, "", "wrong", "\u00e9"])
def test_requests_without_the_ingress_key_find_nothing(sent) -> None:
    headers = without("X-GuestPlayer-Dashboard")
    if sent is not None:
        headers["X-GuestPlayer-Dashboard"] = sent.encode("latin-1")
    with TestClient(app) as client:
        for path in (STATE, "/api/v1/dashboard/search?q=x", "/api/v1/dashboard/search-artwork/x"):
            assert client.get(path, headers=headers).status_code == 404
        assert client.post(ACTIONS, headers=headers, json={"action": "pause"}).status_code == 404


def test_the_api_is_closed_when_no_key_is_configured(monkeypatch) -> None:
    monkeypatch.delenv("GUESTPLAYER_DASHBOARD_KEY")
    with TestClient(app) as client:
        assert client.get(STATE, headers={**USER, "X-GuestPlayer-Dashboard": ""}).status_code == 404


def test_a_guest_session_does_not_open_the_dashboard_api(player_headers) -> None:
    with TestClient(app) as client:
        assert client.get(STATE, headers=player_headers).status_code == 404
        assert client.get(STATE, headers={**player_headers, "X-GuestPlayer-Dashboard": KEY}).status_code == 401


def test_access_follows_the_admin_only_option(monkeypatch) -> None:
    member = {**USER, "X-HA-Verified-User": "member", "X-HA-Verified-Groups": "system-users"}
    with TestClient(app) as client:
        assert client.get(STATE, headers=USER).status_code == 200
        assert client.get(STATE, headers=member).status_code == 403
        with core.connect() as db:
            db.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1", ('["somebody-else"]',))
        assert client.get(STATE, headers=USER).status_code == 403
        monkeypatch.setenv("GUESTPLAYER_ADMIN_ONLY", "0")
        assert client.get(STATE, headers=member).status_code == 200
        monkeypatch.setenv("GUESTPLAYER_ADMIN_INGRESS_READY", "0")
        assert client.get(STATE, headers=USER).status_code == 503


def test_actions_require_the_csrf_header(fake_ma) -> None:
    with TestClient(app) as client:
        connected(client)
        denied = client.post(ACTIONS, headers=without("X-GuestPlayer-CSRF"), json={"action": "pause"})
        assert denied.status_code == 403
        assert fake_ma.commands_named("player_queues/pause") == []
        allowed = client.post(ACTIONS, headers=USER, json={"action": "pause"})
        assert allowed.json() == {"applied": True, "status": "ok"}
        assert len(fake_ma.commands_named("player_queues/pause")) == 1
        assert client.post(ACTIONS, headers=USER, json={"action": "format"}).status_code == 422


def test_dashboard_works_while_guest_access_is_switched_off(fake_ma) -> None:
    with core.connect() as db:
        db.execute("UPDATE configuration SET public_player_enabled=0 WHERE id=1")
    with TestClient(app) as client:
        assert connected(client)["connection"]["status"] == "connected"


def test_dashboard_sees_the_marks_of_guests_but_adds_without_one(fake_ma, player_headers) -> None:
    def add(prefix, headers):
        found = client.get(f"/api/v1/{prefix}/search", params={"q": "mixed search"}, headers=headers).json()
        result = client.post(f"/api/v1/{prefix}/actions", headers=headers, json={
            "action": "add_to_queue", "params": {"result_id": found["tracks"][0]["result_id"]}})
        assert result.json()["applied"], result.text

    with TestClient(app) as client:
        before = len(connected(client)["queue"])
        add("player", player_headers)
        queue = wait_until(lambda: (q := client.get(STATE, headers=USER).json()["queue"])[before:]
                           and "marker" in q[-1] and q)
        assert queue[-1]["marker"] == {"color_id": 0, "mark_id": 0}
        add("dashboard", USER)
        queue = wait_until(lambda: len(q := client.get(STATE, headers=USER).json()["queue"]) == before + 2 and q)
        assert [("marker" in item) for item in queue[before:]] == [True, False]


def test_search_reports_sources_and_serves_artwork_to_the_same_user(fake_ma) -> None:
    with TestClient(app) as client:
        connected(client)
        response = client.get("/api/v1/dashboard/search?q=artwork+search", headers=USER)
        assert response.headers["cache-control"] == "private, no-store"
        track = response.json()["tracks"][0]
        assert track["has_artwork"] is True
        url = f"/api/v1/dashboard/search-artwork/{track['result_id']}"
        # An <img> sends neither the CSRF header nor anything else of the card's own.
        image = client.get(url, headers=without("X-GuestPlayer-CSRF"))
        assert image.status_code == 200 and image.headers["content-type"] == "image/png"
        assert client.get(url, headers={**USER, "X-HA-Verified-User": "other"}).status_code == 404


def test_the_admin_application_has_no_dashboard_player() -> None:
    with TestClient(admin_app.app) as client:
        assert client.get(STATE, headers=USER).status_code == 404
