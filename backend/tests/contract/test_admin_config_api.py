import pytest
from app import core
from app.admin_app import app
from fastapi.testclient import TestClient

ADMIN = {
    "X-HA-Verified-User": "admin",
    "X-HA-Verified-Source": "supervisor",
    "X-HA-Verified-Groups": "system-admin",
}


def test_admin_is_denied_without_ingress_identity() -> None:
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/config").status_code == 401

def test_admin_requires_supervisor_source() -> None:
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/config", headers={"X-HA-Verified-User": "admin"}).status_code == 401


@pytest.mark.parametrize(("header", "value", "status"), [
    ("X-HA-Verified-User", None, 401),
    ("X-HA-Verified-User", "", 401),
    ("X-HA-Verified-User", " ", 401),
    ("X-HA-Verified-Groups", None, 403),
    ("X-HA-Verified-Groups", "", 403),
    ("X-HA-Verified-Groups", " , ", 403),
    ("X-HA-Verified-Groups", "system-users", 403),
])
def test_admin_requires_verified_id_and_admin_group(header, value, status) -> None:
    headers = ADMIN.copy()
    if value is None:
        del headers[header]
    else:
        headers[header] = value
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/config", headers=headers).status_code == status


@pytest.mark.parametrize(("method", "path"), [
    ("PUT", "/config"),
    ("POST", "/backup"),
    ("POST", "/invitations"),
    ("POST", "/invitations/invitation-id/deactivate"),
    ("DELETE", "/invitations/invitation-id"),
    ("POST", "/devices/device-id/deactivate"),
])
def test_admin_mutations_require_csrf_header(method, path) -> None:
    with TestClient(app) as client:
        response = client.request(method, f"/api/v1/admin{path}", headers=ADMIN, json={})
    assert response.status_code == 403
    assert response.json()["error"]["message"] == "CSRF check failed"


def test_ingress_rejects_cross_origin_fetch_metadata_and_has_no_csrf_preflight() -> None:
    with TestClient(app) as client:
        response = client.put("/api/v1/admin/config", json={}, headers={
            **ADMIN,
            "X-GuestPlayer-CSRF": "1", "Sec-Fetch-Site": "same-site",
        })
        assert response.status_code == 403
        preflight = client.options("/api/v1/admin/config", headers={
            "Origin": "https://other.example", "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "X-GuestPlayer-CSRF",
        })
        assert "access-control-allow-origin" not in preflight.headers


@pytest.mark.parametrize("stored", ['["admin"]', "invalid"])
def test_delegated_config_cannot_read_or_change_admin_policy(monkeypatch, stored) -> None:
    monkeypatch.setenv("GUESTPLAYER_ADMIN_ONLY", "0")
    core.run_migrations()
    with core.connect() as db:
        db.execute("UPDATE configuration SET allowed_admin_ids=?", (stored,))
    path = "/api/v1/admin/config"
    headers = {**ADMIN, "X-HA-Verified-User": "member", "X-HA-Verified-Groups": "system-users"}
    with TestClient(app, headers=headers) as client:
        view = client.get(path)
        assert view.status_code == 200
        initial = view.json()["configuration"]
        assert "allowed_admin_ids" not in initial
        owner = client.get(path, headers=ADMIN).json()["configuration"]
        if stored == "invalid":
            assert "allowed_admin_ids" not in owner
        else:
            assert owner["allowed_admin_ids"] == ["admin"]

        payload = {"public_player_enabled": not initial["public_player_enabled"]}
        response = client.put(path, json=payload)
        assert response.status_code == 403
        assert response.json()["error"]["message"] == "CSRF check failed"
        csrf = {"X-GuestPlayer-CSRF": "1"}
        assert client.put(path, headers=csrf, json={**payload, "allowed_admin_ids": []}).status_code == 403
        assert client.get(path).json()["configuration"] == initial
        assert client.put(path, headers=csrf, json={**payload, "allowed_admin_ids": None}).status_code == 200
        assert client.get(path).json()["configuration"]["public_player_enabled"] == payload["public_player_enabled"]
        with core.connect() as db:
            assert db.execute("SELECT allowed_admin_ids FROM configuration").fetchone()[0] == stored
        if stored != "invalid":
            assert client.put(path, headers={**ADMIN, **csrf}, json={"allowed_admin_ids": []}).status_code == 200


def test_fast_preset_round_trip_and_atomic_partial_updates(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "fast-preset.sqlite3")
    core.run_migrations()
    headers = {**ADMIN, "X-GuestPlayer-CSRF": "1"}
    path = "/api/v1/admin/config"
    settings = {"lifetime_minutes": 15, "usage_limit": 2, "privileges": ["volume", "volume"]}
    with TestClient(app) as client:
        assert client.get(path, headers=headers).json()["configuration"]["fast_invitation"] == {
            "enabled": False, "settings": None,
        }
        assert client.put(path, headers=headers, json={
            "fast_invitation": {"enabled": True, "settings": settings},
        }).status_code == 200
        assert client.put(path, headers=headers, json={"public_player_enabled": False}).status_code == 200
        config = client.get(path, headers=headers).json()["configuration"]
        assert config["fast_invitation"] == {"enabled": True, "settings": {**settings, "privileges": ["volume"]}}
        assert config["public_player_enabled"] is False
        for invalid in (
            None,
            {"enabled": True, "settings": None},
            {"enabled": True, "settings": {**settings, "lifetime_minutes": 525601}},
            {"enabled": True, "settings": {**settings, "lifetime_minutes": 0}},
            {"enabled": True, "settings": {**settings, "usage_limit": 17}},
            {"enabled": True, "settings": {**settings, "privileges": []}},
            {"enabled": True, "settings": {**settings, "privileges": ["admin"]}},
        ):
            assert client.put(path, headers=headers, json={
                "public_player_enabled": True, "fast_invitation": invalid,
            }).status_code == 422
            assert client.get(path, headers=headers).json()["configuration"] == config


def test_auto_cleaning_requires_admin_and_preserves_partial_config(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "auto-cleaning.sqlite3")
    core.run_migrations()
    headers = {**ADMIN, "X-GuestPlayer-CSRF": "1"}
    path = "/api/v1/admin/config"
    settings = {"enabled": True, "delay_minutes": 15, "dashboard_delay_minutes": 5}
    with TestClient(app) as client:
        initial = client.get(path, headers=headers).json()["configuration"]
        assert initial["auto_cleaning"] == {"enabled": False, "delay_minutes": None, "dashboard_delay_minutes": None}
        assert client.put(path, headers={**headers, "X-HA-Verified-Groups": "system-users"}, json={
            "auto_cleaning": settings,
        }).status_code == 403
        assert client.get(path, headers=headers).json()["configuration"] == initial
        assert client.put(path, headers=headers, json={"auto_cleaning": settings}).json() == {
            "status": "saved", "auto_cleaning": settings,
        }
        config = {**initial, "auto_cleaning": settings}
        assert client.get(path, headers=headers).json()["configuration"] == config
        assert client.put(path, headers=headers, json={"public_player_enabled": False}).status_code == 200
        config["public_player_enabled"] = False
        for invalid in (
            None,
            {"enabled": True, "delay_minutes": None},
            {"enabled": False, "delay_minutes": None, "dashboard_delay_minutes": 10},
            {"enabled": 1, "delay_minutes": 15},
            *({"enabled": False, "delay_minutes": value} for value in (0, 525_601, 1.5, "15", True)),
            *({"delay_minutes": 20, "dashboard_delay_minutes": value}
              for value in (None, 0, 525_601, 1.5, "15", True)),
        ):
            assert client.put(path, headers=headers, json={
                "auto_cleaning": invalid, "public_player_enabled": True,
            }).status_code == 422
            assert client.get(path, headers=headers).json()["configuration"] == config
        assert client.put(path, headers=headers, json={
            "auto_cleaning": {"enabled": False, "delay_minutes": None},
        }).json() == {"status": "saved"}
        assert client.get(path, headers=headers).json()["configuration"] == {
            **config,
            "auto_cleaning": {**settings, "enabled": False, "delay_minutes": None},
        }


def test_auto_cleaning_actions_preserve_other_sessions_changes(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "auto-cleaning.sqlite3")
    core.run_migrations()
    headers = {**ADMIN, "X-GuestPlayer-CSRF": "1"}
    path = "/api/v1/admin/config"
    with TestClient(app) as client:
        def save(action):
            return client.put(path, headers=headers, json={"auto_cleaning": action})

        assert save({"enabled": True}).status_code == 422
        assert save({"delay_minutes": None}).status_code == 422
        assert save({"enabled": True, "delay_minutes": 15}).status_code == 422
        assert save({"delay_minutes": 15, "dashboard_delay_minutes": 5}).json()["auto_cleaning"] == {
            "enabled": False, "delay_minutes": 15, "dashboard_delay_minutes": 5,
        }
        assert save({"enabled": True, "delay_minutes": 15}).json() == {"status": "saved"}

        # A properties dialog opened while enabled can save after another session disables it.
        assert save({"enabled": False}).json()["auto_cleaning"] == {
            "enabled": False, "delay_minutes": 15, "dashboard_delay_minutes": 5,
        }
        assert save({"delay_minutes": 30, "dashboard_delay_minutes": 10}).json()["auto_cleaning"] == {
            "enabled": False, "delay_minutes": 30, "dashboard_delay_minutes": 10,
        }

        # A switch loaded at 30 minutes can be used after another session updates the delay.
        assert save({"delay_minutes": 60}).json()["auto_cleaning"] == {
            "enabled": False, "delay_minutes": 60, "dashboard_delay_minutes": 10,
        }
        expected = {"enabled": True, "delay_minutes": 60, "dashboard_delay_minutes": 10}
        assert save({"enabled": True}).json()["auto_cleaning"] == expected
        assert client.get(path, headers=headers).json()["configuration"]["auto_cleaning"] == expected
