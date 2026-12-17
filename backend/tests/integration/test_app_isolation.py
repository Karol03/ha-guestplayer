"""The guest and admin applications are separate: no shared routes, no shared MA connection."""

import os
import subprocess
import sys
from pathlib import Path

from app import admin_app, core, guest_app
from fastapi.testclient import TestClient

ADMIN = {"X-HA-Verified-User": "admin", "X-HA-Verified-Source": "supervisor"}
ROOT = Path(__file__).resolve().parents[3]


def test_guest_app_has_no_admin_routes_even_with_spoofed_ingress_headers() -> None:
    with TestClient(guest_app.app) as client:
        for path in ("/api/v1/admin/config", "/api/v1/admin/devices", "/api/v1/admin/invitations",
                     "/api/v1/admin/health", "/admin/"):
            assert client.get(path, headers=ADMIN).status_code == 404
        assert client.post("/api/v1/admin/invitations", headers=ADMIN, json={}).status_code in (404, 405)


def test_admin_app_has_no_guest_player_routes(player_headers) -> None:
    with TestClient(admin_app.app) as client:
        for path in ("/api/v1/player/state", "/api/v1/session", "/api/v1/playback", "/invitation?token=x"):
            assert client.get(path, headers=player_headers).status_code == 404
        assert client.post("/api/v1/player/actions", headers=player_headers,
                           json={"action": "pause"}).status_code == 404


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
        db.execute("UPDATE configuration SET allowed_admin_ids='admin' WHERE id=1")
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
