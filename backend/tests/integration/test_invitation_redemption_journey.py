import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from app import admin_app, core, guest_app
from fastapi.testclient import TestClient

ADMIN = {
    "X-HA-Verified-User": "admin",
    "X-HA-Verified-Source": "supervisor",
    "X-HA-Verified-Groups": "system-admin",
}


def test_invitation_admits_only_32_distinct_devices(make_invitation) -> None:
    _, token = make_invitation(usage_limit=32)
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        def redeem(_):
            request = client.build_request("POST", "/invitation", json={"token": token},
                                           headers={"Origin": "https://testserver"})
            request.headers.pop("cookie", None)
            return client.send(request).status_code

        assert [redeem(i) for i in range(31)] == [204] * 31
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(redeem, range(2))) == [204, 404]


@pytest.mark.parametrize("source", ["addon", "dashboard"])
def test_admin_created_invitation_admits_32_devices_and_preserves_sessions(source, monkeypatch) -> None:
    monkeypatch.setenv("GUESTPLAYER_PUBLIC_URL", "https://music.example")
    with core.connect() as db:
        db.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1", ('["admin"]',))
    headers = {**ADMIN, "X-GuestPlayer-CSRF": "1", "X-GuestPlayer-Expected-User": "admin"}
    path = "/api/v1/admin/invitations"
    settings = {"usage_limit": 32, "privileges": ["volume"]}
    with TestClient(admin_app.app, headers=headers) as admin:
        if source == "dashboard":
            saved = admin.put("/api/v1/admin/config", json={"fast_invitation": {
                "enabled": True, "settings": {**settings, "lifetime_minutes": 15},
            }})
            assert saved.status_code == 200
            created = admin.post(f"{path}/fast", json={})
        else:
            now = datetime.now(UTC)
            created = admin.post(path, json={
                **settings, "start_at": now.isoformat(), "end_at": (now + timedelta(minutes=15)).isoformat(),
            })
        assert created.status_code == 200
        invitation = created.json()
        assert invitation["invitation"]["source"] == source
        assert invitation["invitation"]["usage_limit"] == 32

        with TestClient(guest_app.app, base_url="https://testserver") as guest:
            def redeem(cookie=None):
                guest.cookies.clear()
                headers = {"Origin": "https://testserver"}
                if cookie:
                    headers["Cookie"] = f"gp_access={cookie}"
                return guest.post("/invitation", json={"token": invitation["token"]}, headers=headers)

            sessions = []
            for _ in range(32):
                joined = redeem()
                assert joined.status_code == 204
                sessions.append(joined.cookies["gp_access"])
            assert len(set(sessions)) == 32
            denied = redeem()
            assert denied.status_code == 404 and not denied.cookies
            for cookie in sessions:
                session = guest.get("/api/v1/session", headers={"Cookie": f"gp_access={cookie}"})
                assert session.status_code == 200
            rejoined = redeem(sessions[0])
            assert rejoined.status_code == 204 and not rejoined.cookies

        listed = admin.get(path).json()["items"]
        assert listed[0]["id"] == invitation["invitation"]["id"]
        assert listed[0]["usage_count"] == 32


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
