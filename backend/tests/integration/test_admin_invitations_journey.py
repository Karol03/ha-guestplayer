import sqlite3
from datetime import UTC, datetime, timedelta

from app import admin_app, core
from app.services.fast_invitations import create_fast_invitation
from app.services.invitations import deactivate_invitation, list_invitations
from conftest import create_invitation_row, wait_until
from fastapi.testclient import TestClient


def test_cleanup_removes_expired_and_legacy_deactivated_invitations(tmp_path, monkeypatch, issue_access) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    monkeypatch.setattr(admin_app, "INVITATION_CLEANUP_INTERVAL_SECONDS", 0.01)
    _, expired_device, expired = issue_access(end_offset=-1)
    _, deactivated_device, deactivated = issue_access()
    _, later_device, later = issue_access()
    _, future_device, future = issue_access(start_offset=3600, end_offset=7200)
    _, retained_device, retained = issue_access(end_offset=-1)
    current = datetime.now(UTC)
    with core.connect() as db:
        db.execute("UPDATE invitations SET active=0 WHERE id=?", (deactivated,))
        db.execute("UPDATE invitations SET usage_count=usage_limit WHERE id=?", (later,))
        db.execute("UPDATE devices SET active=0 WHERE id=?", (retained_device,))
        deactivate_invitation(db, retained)

    def remaining():
        with core.connect() as db:
            return (
                {row["id"] for row in db.execute("SELECT id FROM invitations")},
                {row["id"] for row in db.execute("SELECT id FROM devices")},
            )

    assert remaining() == (
        {expired, deactivated, later, future, retained},
        {expired_device, deactivated_device, later_device, future_device, retained_device},
    )
    with TestClient(admin_app.app):
        assert remaining() == ({later, future, retained}, {later_device, future_device, retained_device})
        with core.connect() as db:
            items = {item["id"]: item for item in list_invitations(db, current)}
            assert items[later]["status"] == "full"
            assert items[later]["usage_count"] == items[later]["usage_limit"]
            db.execute("UPDATE invitations SET end_at=? WHERE id=?",
                       ((current - timedelta(seconds=1)).isoformat(), later))
        wait_until(lambda: remaining() == ({future, retained}, {future_device, retained_device}))


def test_age_cleanup_runs_at_startup_and_on_tick(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    monkeypatch.setattr(admin_app, "INVITATION_CLEANUP_INTERVAL_SECONDS", 0.01)
    monkeypatch.setenv("GUESTPLAYER_PUBLIC_URL", "https://guest.example.test")
    core.run_migrations()
    with core.connect() as db:
        db.execute(
            """UPDATE configuration SET auto_cleaning='{"enabled":true,"delay_minutes":1,"dashboard_delay_minutes":3}',
            fast_invitation='{"enabled":true,"settings":{"lifetime_minutes":15,"usage_limit":1,
            "privileges":["volume"]}}' WHERE id=1"""
        )
    old = (datetime.now(UTC) - timedelta(minutes=2)).isoformat()
    with core.connect() as db:
        manual, _ = create_invitation_row(db)
        db.execute("UPDATE invitations SET created_at=?, source='addon' WHERE id=?", (old, manual))
    with core.connect() as db:
        dashboard, _, _ = create_fast_invitation(db)
        db.execute("UPDATE invitations SET created_at=? WHERE id=?", (old, dashboard["id"]))

    def remaining() -> set[str]:
        with core.connect() as db:
            return {row["id"] for row in db.execute("SELECT id FROM invitations")}

    with TestClient(admin_app.app):
        assert remaining() == {dashboard["id"]}
        with core.connect() as db:
            db.execute("UPDATE invitations SET created_at=? WHERE id=?", (
                (datetime.now(UTC) - timedelta(minutes=4)).isoformat(), dashboard["id"],
            ))
        wait_until(lambda: not remaining())


def test_age_cleanup_retries_after_failure_and_remains_disabled_after_restart(
    tmp_path, monkeypatch, caplog,
) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    monkeypatch.setattr(admin_app, "INVITATION_CLEANUP_INTERVAL_SECONDS", 0.01)
    core.run_migrations()
    old = (datetime.now(UTC) - timedelta(minutes=2)).isoformat()
    with core.connect() as db:
        db.execute(
            """UPDATE configuration SET auto_cleaning=
            '{"enabled":true,"delay_minutes":1,"dashboard_delay_minutes":3}' WHERE id=1"""
        )
        eligible, _ = create_invitation_row(db)
        db.execute("UPDATE invitations SET created_at=?, source='addon' WHERE id=?", (old, eligible))

    original = admin_app.clean_empty_invitations
    attempts = 0

    def fail_once(db, current):
        nonlocal attempts
        attempts += 1
        original(db, current)
        if attempts == 1:
            raise sqlite3.OperationalError("simulated failure")

    monkeypatch.setattr(admin_app, "clean_empty_invitations", fail_once)
    path = "/api/v1/admin/config"
    headers = {
        "X-HA-Verified-User": "admin", "X-HA-Verified-Source": "supervisor",
        "X-HA-Verified-Groups": "system-admin", "X-GuestPlayer-CSRF": "1",
    }

    def exists(invitation_id: str) -> bool:
        with core.connect() as db:
            return db.execute("SELECT 1 FROM invitations WHERE id=?", (invitation_id,)).fetchone() is not None

    disabled = {"enabled": False, "delay_minutes": 1, "dashboard_delay_minutes": 3}
    with TestClient(admin_app.app) as client:
        assert client.get(path, headers=headers).json()["configuration"]["auto_cleaning"] == {
            **disabled, "enabled": True,
        }
        wait_until(lambda: attempts >= 2 and not exists(eligible))
        assert "Age-based invitation cleanup failed" in caplog.text
        assert client.put(path, headers=headers, json={"auto_cleaning": disabled}).status_code == 200
        with core.connect() as db:
            retained, _ = create_invitation_row(db)
            expiring, _ = create_invitation_row(db, end_offset=-1)
            db.execute("UPDATE invitations SET created_at=?, source='addon' WHERE id=?", (old, retained))
    before_restart = attempts
    with TestClient(admin_app.app) as client:
        assert client.get(path, headers=headers).json()["configuration"]["auto_cleaning"] == disabled
        wait_until(lambda: attempts >= before_restart + 3)
        assert exists(retained)
        assert not exists(eligible)
        assert not exists(expiring)
