from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from time import sleep

import pytest
from app import admin_app, core, guest_app
from app.services import invitations as invitation_service
from fastapi.testclient import TestClient


def _authorized_database(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("GUESTPLAYER_PUBLIC_URL", "https://music.example")
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    core.run_migrations()
    with core.connect() as db:
        db.execute(
            "UPDATE configuration SET allowed_admin_ids=? WHERE id=1",
            ('["admin"]',),
        )


def _headers() -> dict[str, str]:
    return {
        "X-HA-Verified-User": "admin",
        "X-HA-Verified-Source": "supervisor",
        "X-HA-Verified-Groups": "system-admin",
        "X-GuestPlayer-CSRF": "1",
    }


@pytest.mark.parametrize(("allowance", "status"), [(0, 422), (1, 200), (32, 200), (33, 422)])
def test_manual_and_dashboard_report_full_allowance_range(tmp_path, monkeypatch, allowance, status) -> None:
    _authorized_database(tmp_path, monkeypatch)
    now = datetime.now(UTC)
    settings = {"usage_limit": allowance, "privileges": ["volume"]}
    with TestClient(admin_app.app, headers=_headers()) as client:
        manual = client.post("/api/v1/admin/invitations", json={
            **settings, "start_at": now.isoformat(), "end_at": (now + timedelta(hours=1)).isoformat(),
        })
        dashboard = client.put("/api/v1/admin/config", json={"fast_invitation": {
            "enabled": True, "settings": {**settings, "lifetime_minutes": 15},
        }})
        assert manual.status_code == dashboard.status_code == status
        if status == 200:
            assert manual.json()["invitation"]["usage_limit"] == allowance
            config = client.get("/api/v1/admin/config").json()["configuration"]
            assert config["fast_invitation"]["settings"]["usage_limit"] == allowance
        else:
            for response in (manual, dashboard):
                error = response.json()["error"]
                assert error["code"] == "http_422"
                details = [detail for detail in error["details"] if detail["field"].endswith(".usage_limit")]
                assert len(details) == 1
                assert "between 1 and 32" in details[0]["message"]


def test_manual_and_dashboard_share_last_group_slot(tmp_path, monkeypatch, make_invitation) -> None:
    _authorized_database(tmp_path, monkeypatch)
    invitations = [make_invitation()[0] for _ in range(15)]
    headers = {**_headers(), "X-GuestPlayer-Expected-User": "admin"}
    now = datetime.now(UTC)
    base = "/api/v1/admin/invitations"
    payload = {"start_at": now.isoformat(), "end_at": (now + timedelta(hours=1)).isoformat(),
               "usage_limit": 1, "privileges": ["volume"]}
    with TestClient(admin_app.app, headers=headers) as client:
        assert client.put("/api/v1/admin/config", json={"fast_invitation": {
            "enabled": True, "settings": {"lifetime_minutes": 15, "usage_limit": 1, "privileges": ["volume"]},
        }}).status_code == 200
        with core.connect() as db:
            db.execute("UPDATE invitations SET active=0, deactivated_at=? WHERE id=?",
                       (now.isoformat(), invitations[0]))
        with ThreadPoolExecutor(max_workers=2) as pool:
            manual = pool.submit(client.post, base, json=payload)
            dashboard = pool.submit(client.post, f"{base}/fast", json={})
            assert sorted((manual.result().status_code, dashboard.result().status_code)) == [200, 409]
        for path, body in [(base, payload), (f"{base}/fast", {})]:
            failure = client.post(path, json=body)
            assert failure.status_code == 409
            assert failure.json()["error"]["code"] == "invitation_group_limit"
            assert "token" not in failure.json()
        assert client.delete(f"{base}/{invitations[1]}").status_code == 200
        assert client.post(f"{base}/fast", json={}).status_code == 200
        legacy_id, _ = make_invitation()
        assert len(client.get(base).json()["items"]) == 17
        assert client.post(base, json=payload).status_code == 409
        assert client.delete(f"{base}/{legacy_id}").status_code == 200
        assert client.post(base, json=payload).status_code == 409


def test_admin_device_markers_are_unique_and_do_not_leak_credentials(tmp_path, monkeypatch, issue_access) -> None:
    _authorized_database(tmp_path, monkeypatch)
    _, first, _ = issue_access()
    _, second, _ = issue_access()
    with core.connect() as db:
        db.execute("UPDATE devices SET invitation_id=NULL, active=0 WHERE id=?", (second,))
        db.execute("INSERT INTO devices(id,name,key,created_at) VALUES('old','Old','old','now')")
    with TestClient(admin_app.app, headers=_headers()) as client:
        devices = {item["id"]: item for item in client.get("/api/v1/admin/devices").json()["items"]}
        assert devices[first]["marker"] != devices[second]["marker"]
        assert devices["old"]["marker"] is None
        assert all(not {"token", "token_hash", "marker_slot"}.intersection(item) for item in devices.values())
        assert client.get("/api/v1/admin/devices").json()["items"] == list(devices.values())


def test_delegated_member_can_generate_and_manage_invitations(tmp_path, monkeypatch) -> None:
    _authorized_database(tmp_path, monkeypatch)
    monkeypatch.setenv("GUESTPLAYER_ADMIN_ONLY", "0")
    headers = {
        **_headers(),
        "X-HA-Verified-User": "member",
        "X-HA-Verified-Groups": "system-users",
        "X-GuestPlayer-Expected-User": "member",
    }
    base = "/api/v1/admin"
    with TestClient(admin_app.app, headers=headers) as client, \
            TestClient(guest_app.app, base_url="https://testserver") as guest:
        assert client.put(f"{base}/config", json={"fast_invitation": {
            "enabled": True, "settings": {"lifetime_minutes": 15, "usage_limit": 2, "privileges": ["volume"]},
        }}).status_code == 200
        assert client.get(f"{base}/invitations/fast/context").status_code == 200
        created = client.post(f"{base}/invitations/fast", json={})
        assert created.status_code == 200
        invitation_id = created.json()["invitation"]["id"]
        assert guest.post("/invitation", json={"token": created.json()["token"]},
                          headers={"Origin": "https://testserver"}).status_code == 204
        device_id = client.get(f"{base}/devices").json()["items"][0]["id"]
        assert client.post(f"{base}/devices/{device_id}/deactivate").status_code == 200
        assert guest.get("/api/v1/session").status_code == 401
        assert client.get(f"{base}/invitations").json()["items"][0]["id"] == invitation_id
        assert client.post(f"{base}/invitations/{invitation_id}/deactivate").status_code == 200


def test_fast_generation_uses_saved_snapshot_and_does_not_change_prior_invitations(tmp_path, monkeypatch) -> None:
    _authorized_database(tmp_path, monkeypatch)
    headers = {**_headers(), "X-GuestPlayer-Expected-User": "admin"}
    path = "/api/v1/admin/invitations/fast"
    settings = {"lifetime_minutes": 15, "usage_limit": 32, "privileges": ["volume"]}
    with TestClient(admin_app.app) as client:
        def save(enabled, settings):
            return client.put("/api/v1/admin/config", headers=headers, json={
                "fast_invitation": {"enabled": enabled, "settings": settings},
            })

        assert client.post(path, headers=headers, json={}).status_code == 409
        for invalid_limit in (0, 33):
            rejected = save(True, {**settings, "usage_limit": invalid_limit})
            assert rejected.status_code == 422
            assert any(item["field"].endswith("usage_limit") for item in rejected.json()["error"]["details"])
        assert save(True, settings).status_code == 200
        for omitted, status in (
            ("X-HA-Verified-User", 401), ("X-GuestPlayer-CSRF", 403), ("X-GuestPlayer-Expected-User", 403),
        ):
            denied = {key: value for key, value in headers.items() if key != omitted}
            assert client.post(path, headers=denied, json={}).status_code == status
        assert client.post(path, headers={**headers, "X-GuestPlayer-Expected-User": "other"}, json={}).status_code == 403
        assert client.post(path, headers={**headers, "X-HA-Verified-User": "other",
                                          "X-GuestPlayer-Expected-User": "other"}, json={}).status_code == 403
        assert client.post(path, headers={**headers, "X-HA-Verified-Groups": "system-users"}, json={}).status_code == 403
        assert client.post(path, headers=headers, json={"usage_limit": 16}).status_code == 422
        with monkeypatch.context() as invalid:
            invalid.setenv("GUESTPLAYER_PUBLIC_URL", "https://music.example?query=invalid")
            assert client.post(path, headers=headers, json={}).status_code == 422
        assert client.get("/api/v1/admin/invitations", headers=headers).json()["items"] == []

        before = datetime.now(UTC)
        response = client.post(path, headers=headers, json={})
        assert response.status_code == 200
        assert "no-store" in response.headers["cache-control"]
        first = response.json()
        details = first["invitation"]
        assert details["source"] == "dashboard"
        start = datetime.fromisoformat(details["start_at"])
        assert before <= start <= datetime.now(UTC)
        assert datetime.fromisoformat(details["end_at"]) - start == timedelta(minutes=15)
        assert details["usage_limit"] == 32 and details["privileges"] == ["volume"]
        assert first["public_url"] == "https://music.example"

        changed = {**settings, "usage_limit": 1, "privileges": ["seek"]}
        assert save(True, changed).status_code == 200
        second = client.post(path, headers=headers, json={}).json()
        assert second["token"] != first["token"]
        assert second["invitation"]["id"] != details["id"]
        assert second["invitation"]["privileges"] == ["seek"]
        assert save(False, changed).status_code == 200
        assert client.post(path, headers=headers, json={}).status_code == 409
        rows = client.get("/api/v1/admin/invitations", headers=headers).json()["items"]
        assert {row["id"]: row["usage_limit"] for row in rows} == {
            details["id"]: 32, second["invitation"]["id"]: 1,
        }
        assert all("token" not in row for row in rows)
        assert {row["source"] for row in rows} == {"dashboard"}


def test_fast_generation_rejects_malformed_browser_hostname(tmp_path, monkeypatch) -> None:
    _authorized_database(tmp_path, monkeypatch)
    monkeypatch.setenv("GUESTPLAYER_PUBLIC_URL", "https://ex%ample.test")
    headers = {**_headers(), "X-GuestPlayer-Expected-User": "admin"}
    with TestClient(admin_app.app, headers=headers) as client:
        assert client.put("/api/v1/admin/config", json={
            "fast_invitation": {
                "enabled": True,
                "settings": {"lifetime_minutes": 15, "usage_limit": 1, "privileges": ["volume"]},
            },
        }).status_code == 200
        response = client.post("/api/v1/admin/invitations/fast", json={})
        assert response.status_code == 422
        assert "public_url" in response.json()["error"]["message"]
        assert client.get("/api/v1/admin/invitations").json()["items"] == []

        monkeypatch.setenv("GUESTPLAYER_PUBLIC_URL", "https://[::1]:8123/guest/")
        response = client.post("/api/v1/admin/invitations/fast", json={})
        assert response.status_code == 200
        assert response.json()["public_url"] == "https://[::1]:8123/guest"


def test_fast_generation_checks_disabled_preset_before_missing_address(tmp_path, monkeypatch) -> None:
    _authorized_database(tmp_path, monkeypatch)
    monkeypatch.setenv("GUESTPLAYER_PUBLIC_URL", "")
    headers = {**_headers(), "X-GuestPlayer-Expected-User": "admin"}
    with TestClient(admin_app.app, headers=headers) as client:
        path = "/api/v1/admin/invitations/fast"
        assert client.post(path, headers={"X-GuestPlayer-Expected-User": "other"}, json={}).status_code == 403
        response = client.post(path, json={})
        assert response.status_code == 409
        assert response.json()["error"]["message"] == "fast invitations are disabled"
        assert client.put("/api/v1/admin/config", json={
            "fast_invitation": {
                "enabled": True,
                "settings": {"lifetime_minutes": 15, "usage_limit": 1, "privileges": ["volume"]},
            },
        }).status_code == 200
        response = client.post(path, json={})
        assert response.status_code == 422
        assert "public_url" in response.json()["error"]["message"]
        assert client.get("/api/v1/admin/invitations").json()["items"] == []


def test_admin_invitation_routes_require_ingress_identity(tmp_path, monkeypatch) -> None:
    _authorized_database(tmp_path, monkeypatch)
    with TestClient(admin_app.app) as client:
        assert client.get("/api/v1/admin/devices").status_code == 401
        assert client.get("/api/v1/admin/invitations").status_code == 401
        path = "/api/v1/admin/invitations/fast/context"
        assert client.get(path).status_code == 401
        assert client.get(path, headers={**_headers(), "X-HA-Verified-Groups": "system-users"}).status_code == 403
        context = client.get(path, headers=_headers())
        assert context.json() == {"user_id": "admin"}
        assert context.headers["cache-control"] == "private, no-store"
        assert client.delete("/api/v1/admin/invitations/unknown").status_code == 401
        denied = client.get("http://testserver//api/v1/admin/config")
        assert denied.status_code == 401
        assert denied.headers["cache-control"] == "private, no-store"
        config = client.get("http://testserver//api/v1/admin/config", headers=_headers())
        assert config.status_code == 200
        assert config.headers["cache-control"] == "private, no-store"


def test_device_list_and_deactivation_are_admin_only(tmp_path, monkeypatch) -> None:
    _authorized_database(tmp_path, monkeypatch)
    with core.connect() as db:
        db.execute(
            "INSERT INTO devices(id,name,key,invitation_id,active,created_at) "
            "VALUES(?,?,?,?,?,?)",
            ("device-1", "Living room", "device-key", None, 1, datetime.now(UTC).isoformat()),
        )
    with TestClient(admin_app.app) as client:
        listed = client.get("/api/v1/admin/devices", headers=_headers())
        assert listed.status_code == 200
        assert listed.json()["items"][0]["name"] == "Living room"
        assert listed.json()["items"][0]["device_summary"] is None
        assert client.post(
            "/api/v1/admin/devices/device-1/deactivate",
            headers=_headers(),
        ).json() == {"status": "deactivated", "device_id": "device-1"}
        assert client.get("/api/v1/admin/devices", headers=_headers()).json()["items"][0]["active"] is False


def test_invitation_creation_validates_boundaries_and_hides_tokens_from_lists(tmp_path, monkeypatch) -> None:
    _authorized_database(tmp_path, monkeypatch)
    start = datetime.now(UTC) + timedelta(seconds=1)
    end = start + timedelta(days=1)
    privileges = [
        "playback_control", "track_navigation", "seek", "volume", "search", "queue_add",
        "queue_visibility", "queue_edit", "queue_clear",
    ]
    with TestClient(admin_app.app) as client:
        response = client.post(
            "/api/v1/admin/invitations",
            headers=_headers(),
            json={
                "start_at": start.isoformat(),
                "end_at": end.isoformat(),
                "usage_limit": 32,
                "privileges": privileges,
            },
        )
        assert response.status_code == 200
        assert response.headers["cache-control"] == "private, no-store"
        body = response.json()
        assert len(body["token"]) == 88
        assert body["invitation"]["source"] == "addon"
        assert body["invitation"]["privileges"] == sorted(privileges)
        listed = client.get("/api/v1/admin/invitations", headers=_headers())
        assert listed.status_code == 200
        assert "token" not in listed.json()["items"][0]
        assert listed.json()["items"][0]["privileges"] == sorted(privileges)
        assert listed.json()["items"][0]["source"] == "addon"
        with core.connect() as db:
            db.execute(
                "INSERT INTO invitations(id,token,start_at,end_at,usage_limit,created_at) VALUES(?,?,?,?,?,?)",
                ("legacy", "legacy-token", start.isoformat(), end.isoformat(), 1, start.isoformat()),
            )
        listed = client.get("/api/v1/admin/invitations", headers=_headers()).json()["items"]
        assert {row["id"]: row["source"] for row in listed} == {
            "legacy": "unknown", body["invitation"]["id"]: "addon",
        }

        legacy = client.post(
            "/api/v1/admin/invitations",
            headers=_headers(),
            json={
                "start_at": start.isoformat(),
                "end_at": end.isoformat(),
                "usage_limit": 1,
                "privileges": ["stop"],
            },
        )
        assert legacy.status_code == 422
        assert legacy.headers["cache-control"] == "private, no-store"

        invalid = client.post(
            "/api/v1/admin/invitations",
            headers=_headers(),
            json={
                "start_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
                "end_at": end.isoformat(),
                "usage_limit": 33,
                "privileges": ["volume"],
            },
        )
        assert invalid.status_code == 422


def test_full_invitation_deletion_removes_invitation_and_its_device_tokens(tmp_path, monkeypatch, issue_access) -> None:
    _authorized_database(tmp_path, monkeypatch)
    headers, device_id, invitation_id = issue_access(["volume"])
    other_headers, other_device_id, other_invitation_id = issue_access()
    with core.connect() as db:
        db.execute("UPDATE invitations SET usage_count=usage_limit WHERE id=?", (invitation_id,))
        db.execute(
            "INSERT INTO devices(id,name,key,invitation_id,active,created_at,token_hash,marker_slot) "
            "VALUES(?,?,?,?,0,?,?,511)",
            ("second-device", "Second device", "second-key", invitation_id,
             datetime.now(UTC).isoformat(), "second-device-hash"),
        )
    with TestClient(admin_app.app) as client, TestClient(guest_app.app) as guest:
        assert guest.get("/api/v1/session", headers=headers).status_code == 200
        result = client.delete(
            f"/api/v1/admin/invitations/{invitation_id}",
            headers=_headers(),
        )
        assert result.json() == {"status": "deleted", "invitation_id": invitation_id}
        assert guest.get("/api/v1/session", headers=headers).status_code == 401
        assert guest.get("/api/v1/session", headers=other_headers).status_code == 200
        invitations = client.get("/api/v1/admin/invitations", headers=_headers()).json()["items"]
        devices = client.get("/api/v1/admin/devices", headers=_headers()).json()["items"]
        assert [item["id"] for item in invitations] == [other_invitation_id]
        assert [item["id"] for item in devices] == [other_device_id]
    with core.connect() as db:
        assert db.execute("SELECT id FROM invitations WHERE id=?", (invitation_id,)).fetchone() is None
        assert db.execute("SELECT id FROM devices WHERE id IN (?, 'second-device')", (device_id,)).fetchall() == []
        assert db.execute("SELECT * FROM invitation_privileges WHERE invitation_id=?", (invitation_id,)).fetchall() == []


def test_deactivation_preserves_devices_and_access_but_blocks_new_joins(
    tmp_path, monkeypatch, make_invitation, issue_access,
) -> None:
    _authorized_database(tmp_path, monkeypatch)
    invitation_id, token = make_invitation(["volume"], usage_limit=3)
    other_headers, _, _ = issue_access()
    path = f"/api/v1/admin/invitations/{invitation_id}"
    with (
        TestClient(admin_app.app) as admin,
        TestClient(guest_app.app, base_url="https://testserver") as guest,
    ):
        origin = {"Origin": "https://testserver"}
        cookies = []
        for index in range(2):
            redeemed = guest.post("/invitation", json={"token": token}, headers=origin)
            assert redeemed.status_code == 204
            cookies.append({"Cookie": f"gp_access={redeemed.cookies['gp_access']}"})
            guest.cookies.clear()
            if index == 0:
                devices = admin.get("/api/v1/admin/devices", headers=_headers()).json()["items"]
                inactive_device = next(device["id"] for device in devices if device["invitation_id"] == invitation_id)
        response = admin.post(f"/api/v1/admin/devices/{inactive_device}/deactivate", headers=_headers())
        assert response.status_code == 200

        assert admin.post(f"{path}/deactivate", headers=_headers()).json() == {
            "status": "deactivated", "invitation_id": invitation_id,
        }
        assert guest.post("/invitation", json={"token": token}, headers=origin).status_code == 404
        items = admin.get("/api/v1/admin/invitations", headers=_headers()).json()["items"]
        retained = next(item for item in items if item["id"] == invitation_id)
        assert (retained["status"], retained["usage_count"], retained["privileges"]) == ("inactive", 2, ["volume"])
        assert retained["deactivated_at"]
        devices = admin.get("/api/v1/admin/devices", headers=_headers()).json()["items"]
        assert sorted(device["active"] for device in devices if device["invitation_id"] == invitation_id) == [False, True]
        assert guest.get("/api/v1/session", headers=cookies[0]).status_code == 401
        session = guest.get("/api/v1/session", headers=cookies[1])
        assert session.status_code == 200
        assert session.json()["privileges"] == ["volume"]
        assert guest.get("/api/v1/session", headers=other_headers).status_code == 200

        with core.connect() as db:
            db.execute("UPDATE invitations SET end_at=? WHERE id=?",
                       ((datetime.now(UTC) - timedelta(seconds=1)).isoformat(), invitation_id))
        assert guest.get("/api/v1/session", headers=cookies[1]).status_code == 401
        assert admin.delete(path, headers=_headers()).status_code == 200
        assert admin.delete(path, headers=_headers()).status_code == 404
        items = admin.get("/api/v1/admin/invitations", headers=_headers()).json()["items"]
        assert all(item["id"] != invitation_id for item in items)
        devices = admin.get("/api/v1/admin/devices", headers=_headers()).json()["items"]
        assert all(device["invitation_id"] != invitation_id for device in devices)


def test_deactivation_removes_invitation_without_devices(tmp_path, monkeypatch, make_invitation) -> None:
    _authorized_database(tmp_path, monkeypatch)
    invitation_id, _ = make_invitation(["volume"])
    with TestClient(admin_app.app) as admin:
        path = f"/api/v1/admin/invitations/{invitation_id}/deactivate"
        assert admin.post(path, headers=_headers()).status_code == 200
        assert admin.get("/api/v1/admin/invitations", headers=_headers()).json()["items"] == []
        assert admin.post(path, headers=_headers()).status_code == 404


def test_redeemed_device_is_listed_and_deactivated_device_is_denied(tmp_path, monkeypatch) -> None:
    _authorized_database(tmp_path, monkeypatch)
    start = datetime.now(UTC) + timedelta(seconds=1)
    end = start + timedelta(days=1)
    with TestClient(admin_app.app) as client, TestClient(guest_app.app, base_url="https://testserver") as guest:
        created = client.post(
            "/api/v1/admin/invitations",
            headers=_headers(),
            json={
                "start_at": start.isoformat(),
                "end_at": end.isoformat(),
                "usage_limit": 1,
                "privileges": ["volume"],
            },
        ).json()
        sleep(1.2)
        body = {"token": created["token"]}
        headers = {"User-Agent": "Kitchen tablet", "Origin": "https://testserver"}
        redeemed = guest.post("/invitation", json=body, headers=headers)
        assert redeemed.status_code == 204
        cookie = {"Cookie": f"gp_access={redeemed.cookies['gp_access']}"}
        guest.cookies.clear()  # a second, different device tries the exhausted invitation
        exhausted = guest.post("/invitation", json=body, headers=headers)
        assert exhausted.status_code == 404
        device = client.get("/api/v1/admin/devices", headers=_headers()).json()["items"][0]
        assert device["name"] == "Unknown"
        assert device["device_summary"] == dict.fromkeys(
            ("model", "system", "system_version", "browser", "browser_version")
        )
        assert "token_hash" not in device
        assert guest.get("/api/v1/session", headers=cookie).status_code == 200
        client.post(f"/api/v1/admin/devices/{device['id']}/deactivate", headers=_headers())
        assert guest.get("/api/v1/session", headers=cookie).status_code == 401


def test_invitation_generation_failure_returns_actionable_error(tmp_path, monkeypatch) -> None:
    _authorized_database(tmp_path, monkeypatch)
    monkeypatch.setattr(invitation_service.secrets, "token_bytes", lambda _: (_ for _ in ()).throw(OSError("entropy unavailable")))
    current = datetime.now(UTC)
    with TestClient(admin_app.app) as client:
        response = client.post(
            "/api/v1/admin/invitations",
            headers=_headers(),
            json={
                "start_at": (current + timedelta(minutes=1)).isoformat(),
                "end_at": (current + timedelta(days=1)).isoformat(),
                "usage_limit": 1,
                "privileges": ["volume"],
            },
        )
    assert response.status_code == 503
    assert response.json()["error"]["message"] == "invitation generation failed"


def test_empty_allow_list_admits_any_ingress_administrator(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    core.run_migrations()
    headers = {**_headers(), "X-HA-Verified-User": "8f2c0a"}
    with TestClient(admin_app.app) as client:
        assert client.get("/api/v1/admin/invitations", headers=headers).status_code == 200
        with core.connect() as db:
            db.execute("UPDATE configuration SET allowed_admin_ids='[\"someone-else\"]' WHERE id=1")
        assert client.get("/api/v1/admin/invitations", headers=headers).status_code == 403
        member = {**headers, "X-HA-Verified-User": "someone-else"}
        assert client.get("/api/v1/admin/invitations", headers=member).status_code == 200


@pytest.mark.parametrize("stored", ['["admin"]'[:-1], "{}", "[1]", "", None])
def test_invalid_or_missing_allow_list_denies_ingress_administrator(tmp_path, monkeypatch, stored) -> None:
    _authorized_database(tmp_path, monkeypatch)
    with core.connect() as db:
        if stored is None:
            db.execute("DELETE FROM configuration WHERE id=1")
        else:
            db.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1", (stored,))
    with TestClient(admin_app.app) as client:
        assert client.get("/api/v1/admin/invitations", headers=_headers()).status_code == 403
    with core.connect() as db:
        assert db.execute(
            "SELECT message FROM events WHERE category='auth' ORDER BY id DESC LIMIT 1"
        ).fetchone()[0] == "administrator authorization denied: invalid allow-list configuration"


def test_past_start_is_clamped_to_now(tmp_path, monkeypatch) -> None:
    _authorized_database(tmp_path, monkeypatch)
    monkeypatch.setenv("GUESTPLAYER_PUBLIC_URL", "https://music.example/")
    now = datetime.now(UTC)
    start = now - timedelta(days=1)
    end = now + timedelta(hours=1)
    with TestClient(admin_app.app) as client:
        response = client.post("/api/v1/admin/invitations", headers=_headers(), json={
            "start_at": start.isoformat(), "end_at": end.isoformat(),
            "usage_limit": 1, "privileges": ["volume"]})
        assert response.status_code == 200
        assert response.json()["public_url"] == "https://music.example"
        invitation = client.get("/api/v1/admin/invitations", headers=_headers()).json()["items"][0]
        assert now <= datetime.fromisoformat(invitation["start_at"]) <= datetime.now(UTC)
        assert invitation["start_at"] == invitation["created_at"]
        assert invitation["status"] == "active"

        expired = client.post("/api/v1/admin/invitations", headers=_headers(), json={
            "start_at": start.isoformat(), "end_at": (now - timedelta(minutes=5)).isoformat(),
            "usage_limit": 1, "privileges": ["volume"]})
        assert expired.status_code == 422
        assert expired.json()["error"]["message"] == "end_at must be after start_at"


@pytest.mark.parametrize("privilege_payload", [{}, {"privileges": []}])
def test_invitation_requires_at_least_one_privilege(tmp_path, monkeypatch, privilege_payload) -> None:
    _authorized_database(tmp_path, monkeypatch)
    now = datetime.now(UTC)
    with TestClient(admin_app.app) as client:
        response = client.post("/api/v1/admin/invitations", headers=_headers(), json={
            "start_at": (now + timedelta(minutes=5)).isoformat(),
            "end_at": (now + timedelta(hours=1)).isoformat(),
            "usage_limit": 1,
            **privilege_payload,
        })
        assert response.status_code == 422
        assert response.json()["error"]["message"] == "at least one privilege is required"
    with core.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM invitations").fetchone()[0] == 0


def test_supervisor_groups_must_include_ha_administrator(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    core.run_migrations()
    base = {"X-HA-Verified-User": "8f2c0a", "X-HA-Verified-Source": "supervisor"}
    with TestClient(admin_app.app) as client:
        user = {**base, "X-HA-Verified-Groups": "system-users"}
        admin = {**base, "X-HA-Verified-Groups": "system-users,system-admin"}
        assert client.get("/api/v1/admin/invitations", headers=user).status_code == 403
        assert client.get("/api/v1/admin/config", headers=user).status_code == 403
        assert client.get("/api/v1/admin/invitations", headers=admin).status_code == 200
        assert client.get("/api/v1/admin/config", headers=admin).status_code == 200


@pytest.mark.parametrize("public_url", ["", "http://music.example", "https:///music.example", "https://ex%ample.test"])
def test_invitations_need_a_configured_https_public_url(tmp_path, monkeypatch, public_url) -> None:
    _authorized_database(tmp_path, monkeypatch)
    monkeypatch.setenv("GUESTPLAYER_PUBLIC_URL", public_url)
    start = datetime.now(UTC)
    with TestClient(admin_app.app) as client:
        response = client.post("/api/v1/admin/invitations", headers=_headers(), json={
            "start_at": start.isoformat(), "end_at": (start + timedelta(hours=1)).isoformat(),
            "usage_limit": 1, "privileges": ["volume"]})
        assert response.status_code == 422
        assert "public_url" in response.json()["error"]["message"]
    with core.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM invitations").fetchone()[0] == 0
