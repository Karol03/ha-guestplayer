import logging
from datetime import UTC, datetime

from app import admin_app, core, guest_app
from fastapi.testclient import TestClient

ADMIN = {
    "X-HA-Verified-User": "admin",
    "X-HA-Verified-Source": "supervisor",
    "X-HA-Verified-Groups": "system-admin",
}


def test_redeemed_device_is_listed_and_secrets_stay_out_of_logs(
    make_invitation, caplog, tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    core.run_migrations()
    with core.connect() as db:
        db.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1", ('["admin"]',))
    invitation_id, token = make_invitation(["volume"])
    caplog.set_level(logging.DEBUG)
    with TestClient(guest_app.app, base_url="https://testserver") as client, TestClient(admin_app.app) as admin:
        before = datetime.now(UTC)
        response = client.post(
            "/invitation", json={"token": token},
            headers={
                "Origin": "https://testserver",
                "User-Agent": "Private test user agent",
                "Sec-CH-UA-Model": '"Pixel 8"',
                "Sec-CH-UA-Platform": '"Android"',
                "Sec-CH-UA-Platform-Version": '"15.0.0"',
                "Sec-CH-UA-Full-Version-List": '"Chromium";v="131.0", "Google Chrome";v="131.0.6778.81"',
            },
        )
        assert response.status_code == 204
        access = response.cookies["gp_access"]
        session = client.get("/api/v1/session")
        assert session.status_code == 200 and "Pixel 8" not in session.text
        assert client.get("/api/v1/admin/devices").status_code == 404
        assert admin.get("/api/v1/admin/devices").status_code == 401
        listed = admin.get("/api/v1/admin/devices", headers=ADMIN).json()["items"]

    assert len(listed) == 1
    device = listed[0]
    assert device["invitation_id"] == invitation_id
    assert device["key"]
    assert device["name"] == "Pixel 8"
    assert device["device_summary"] == {
        "model": "Pixel 8", "system": "Android", "system_version": "15",
        "browser": "Chrome", "browser_version": "131.0.6778.81",
    }
    assert before <= datetime.fromisoformat(device["created_at"]) <= datetime.now(UTC)
    assert "Private test user agent" not in str(listed)
    assert "token_hash" not in device
    with core.connect() as db:
        stored = db.execute("SELECT token_hash FROM devices").fetchone()[0]
    assert stored != access and access not in str(listed)
    # The test client (httpx) logs request URLs itself; only server-side logs matter.
    app_logs = "\n".join(r.getMessage() for r in caplog.records if r.name != "httpx")
    assert token not in app_logs and access not in app_logs
    assert "Pixel 8" not in app_logs
