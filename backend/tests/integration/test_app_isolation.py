"""The guest and admin applications are separate: no shared routes, no shared MA connection."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from app import admin_app, core, guest_app
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient

ADMIN = {
    "X-HA-Verified-User": "admin",
    "X-HA-Verified-Source": "supervisor",
    "X-HA-Verified-Groups": "system-admin",
}
ROOT = Path(__file__).resolve().parents[3]


def test_guest_app_has_no_admin_routes_even_with_spoofed_ingress_headers() -> None:
    with TestClient(guest_app.app) as client:
        for path in ("/api/v1/admin/config", "/api/v1/admin/devices", "/api/v1/admin/invitations",
                     "/api/v1/admin/health", "/admin/"):
            assert client.get(path, headers=ADMIN).status_code == 404
        assert client.post("/api/v1/admin/invitations", headers=ADMIN, json={}).status_code in (404, 405)
        assert client.post("/api/v1/admin/invitations/fast", headers=ADMIN, json={}).status_code in (404, 405)


def test_admin_app_has_no_guest_player_routes(player_headers) -> None:
    with TestClient(admin_app.app) as client:
        for path in ("/api/v1/player/state", "/api/v1/session", "/api/v1/playback", "/invitation?token=x"):
            assert client.get(path, headers=player_headers).status_code == 404
        assert client.post("/api/v1/player/actions", headers=player_headers,
                           json={"action": "pause"}).status_code == 404


def test_guest_csp_covers_the_player_and_html_errors_only(tmp_path, monkeypatch, player_headers) -> None:
    (tmp_path / "index.html").write_text("<!doctype html>", encoding="utf-8")
    (tmp_path / "player.js").write_text("export {};", encoding="utf-8")
    monkeypatch.setattr(guest_app, "player_dist", tmp_path)

    with TestClient(guest_app.app) as client:
        page = client.get("/", headers=player_headers)
        assert page.status_code == 200
        policies = page.headers.get_list("content-security-policy")
        assert len(policies) == 1
        assert "frame-ancestors 'none'" in policies[0]
        assert "script-src 'self'" in policies[0]
        assert "connect-src 'self'" in policies[0]

        missing = client.get("/")
        assert missing.status_code == 404
        assert missing.headers.get_list("content-security-policy") == ["default-src 'none'; frame-ancestors 'none'"]
        for path in ("/player.js", "/api/v1/session"):
            response = client.get(path, headers=player_headers)
            assert response.status_code == 200
            assert "content-security-policy" not in response.headers


def test_admin_app_never_imports_music_assistant() -> None:
    code = ("import sys; import app.admin_app; "
            "bad = [m for m in sys.modules if m.endswith(('ma_proxy', 'music_assistant', 'guest_app'))]; "
            "print(','.join(bad)); sys.exit(1 if bad else 0)")
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    result = subprocess.run([sys.executable, "-c", code], check=False, cwd=ROOT / "backend",
                            capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stdout + result.stderr


def test_admin_health_shows_status_stored_by_guest_app() -> None:
    core.run_migrations()
    core.save_ma_status("connected", "2026-12-17T10:00:00+00:00")
    with core.connect() as db:
        db.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1", ('["admin"]',))
    with TestClient(admin_app.app) as client:
        health = client.get("/api/v1/admin/health", headers=ADMIN).json()
    assert health["music_assistant"]["status"] == "connected"
    assert health["music_assistant"]["last_synced_at"] == "2026-12-17T10:00:00+00:00"


def test_applications_wait_for_migrations_instead_of_running_them(tmp_path, monkeypatch) -> None:
    import pytest

    monkeypatch.setattr(core, "DB_PATH", tmp_path / "empty.sqlite3")
    monkeypatch.setenv("GUESTPLAYER_SCHEMA_WAIT_SECONDS", "0.3")
    for application in (admin_app.app, guest_app.app):
        with pytest.raises(RuntimeError, match="schema"), TestClient(application):
            pass
    assert core.schema_version() == 0
    core.run_migrations()
    with TestClient(admin_app.app), TestClient(guest_app.app):
        assert core.schema_version() == len(core.MIGRATIONS)


@pytest.mark.parametrize("admin_only", [None, "1", "invalid"])
def test_admin_paths_with_doubled_slashes_from_ingress_require_full_authorization(
    tmp_path, monkeypatch, admin_only,
) -> None:
    # Supervisor forwards the panel as //admin/ when ingress_entry is joined to a URL ending in "/".
    if admin_only is None:
        monkeypatch.delenv("GUESTPLAYER_ADMIN_ONLY", raising=False)
    else:
        monkeypatch.setenv("GUESTPLAYER_ADMIN_ONLY", admin_only)
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "admin.sqlite3")
    core.run_migrations()
    with core.connect() as db:
        db.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1", ('["admin"]',))
    (tmp_path / "index.html").write_text("admin panel", encoding="utf-8")
    (tmp_path / "panel.js").write_text("admin script", encoding="utf-8")
    router = admin_app.app.router
    monkeypatch.setattr(router, "routes", [route for route in router.routes if getattr(route, "name", None) != "admin"])
    admin_app.app.mount("/admin", StaticFiles(directory=tmp_path, html=True), name="admin")

    with TestClient(admin_app.app) as client:
        assert client.get("http://testserver//api/v1/admin/config", headers=ADMIN).status_code == 200
        assert client.get("http://testserver//api/v1/admin/config").status_code == 401
        for path, content in (("//admin/", "admin panel"), ("//admin/panel.js", "admin script")):
            url = f"http://testserver{path}"
            assert client.get(url).status_code == 404
            for overrides in (
                {"X-HA-Verified-Source": ""},
                {"X-HA-Verified-User": ""},
                {"X-HA-Verified-Groups": ""},
                {"X-HA-Verified-Groups": "system-users"},
                {"X-HA-Verified-User": "not-allowed"},
            ):
                assert client.get(url, headers={**ADMIN, **overrides}).status_code == 404
            response = client.get(url, headers=ADMIN)
            assert response.status_code == 200
            assert response.text == content
            policies = response.headers.get_list("content-security-policy")
            if path.endswith("/"):
                assert len(policies) == 1
                assert "frame-ancestors 'self'" in policies[0]
            else:
                assert not policies
            monkeypatch.setenv("GUESTPLAYER_INGRESS_TOKEN", "test-token")
            assert client.get(url, headers=ADMIN).status_code == 404
            assert client.get(url, headers={**ADMIN, "X-Ingress-Token": "test-token"}).status_code == 200
            monkeypatch.delenv("GUESTPLAYER_INGRESS_TOKEN")
        monkeypatch.setenv("GUESTPLAYER_ADMIN_INGRESS_READY", "0")
        assert client.get("http://testserver//api/v1/admin/config", headers=ADMIN).status_code == 503
        assert client.get("http://testserver//admin/", headers=ADMIN).status_code == 404


def test_delegated_ingress_still_requires_verified_identity_and_is_not_public(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("GUESTPLAYER_ADMIN_ONLY", "0")
    monkeypatch.setenv("GUESTPLAYER_INGRESS_TOKEN", "test-token")
    (tmp_path / "index.html").write_text("admin panel", encoding="utf-8")
    router = admin_app.app.router
    monkeypatch.setattr(router, "routes", [route for route in router.routes if getattr(route, "name", None) != "admin"])
    admin_app.app.mount("/admin", StaticFiles(directory=tmp_path, html=True), name="admin")
    user = {"X-HA-Verified-User": "member", "X-HA-Verified-Source": "supervisor", "X-Ingress-Token": "test-token"}
    api = "/api/v1/admin/config"
    with TestClient(admin_app.app) as admin, TestClient(guest_app.app) as guest:
        assert admin.get("/admin/", headers=user).text == "admin panel"
        assert admin.get(api, headers=user).status_code == 200
        assert guest.get("/admin/", headers=user).status_code == 404
        assert guest.get(api, headers=user).status_code == 404
        for header in user:
            missing = {key: value for key, value in user.items() if key != header}
            assert admin.get("/admin/", headers=missing).status_code == 404
            assert admin.get(api, headers=missing).status_code == 401
        monkeypatch.setenv("GUESTPLAYER_ADMIN_ONLY", "1")
        assert admin.get("/admin/", headers=user).status_code == 404
        assert admin.get(api, headers=user).status_code == 403
        monkeypatch.setenv("GUESTPLAYER_ADMIN_ONLY", "0")
        monkeypatch.setenv("GUESTPLAYER_ADMIN_INGRESS_READY", "0")
        assert admin.get("/admin/", headers=user).status_code == 404
        assert admin.get(api, headers=user).status_code == 503
