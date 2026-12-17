import logging

from app import admin_app, core, guest_app
from fastapi.testclient import TestClient

ADMIN = {"X-HA-Verified-User": "admin", "X-HA-Verified-Source": "supervisor"}


def test_redeemed_device_is_listed_and_secrets_stay_out_of_logs(
    make_invitation, caplog, tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    core.run_migrations()
    with core.connect() as db:
        db.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1", ("admin",))
    invitation_id, token = make_invitation(["volume"])
    caplog.set_level(logging.DEBUG)
    with TestClient(guest_app.app, base_url="https://testserver") as client, TestClient(admin_app.app) as admin:
        response = client.post(
            "/invitation", json={"token": token},
            headers={"User-Agent": "Kitchen\x07 tablet  " + "x" * 100, "Origin": "https://testserver"},
        )
        assert response.status_code == 204
        access = response.cookies["gp_access"]
        client.get("/api/v1/session", headers={"Cookie": f"gp_access={access}"})
        listed = admin.get("/api/v1/admin/devices", headers=ADMIN).json()["items"]

    assert len(listed) == 1
    device = listed[0]
    assert device["invitation_id"] == invitation_id
    assert device["key"]
    assert device["name"].startswith("Kitchen tablet") and len(device["name"]) <= 64
    assert "\x07" not in device["name"]
    assert "token_hash" not in device
    with core.connect() as db:
        stored = db.execute("SELECT token_hash FROM devices").fetchone()[0]
    assert stored != access and access not in str(listed)
    # The test client (httpx) logs request URLs itself; only server-side logs matter.
    app_logs = "\n".join(r.getMessage() for r in caplog.records if r.name != "httpx")
    assert token not in app_logs and access not in app_logs
