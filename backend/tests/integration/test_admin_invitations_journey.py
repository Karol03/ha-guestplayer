from datetime import UTC, datetime, timedelta

from app import admin_app, core
from app.services.invitations import list_invitations
from conftest import wait_until
from fastapi.testclient import TestClient


def test_cleanup_removes_expired_and_legacy_deactivated_invitations(tmp_path, monkeypatch, issue_access) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    monkeypatch.setattr(admin_app, "INVITATION_CLEANUP_INTERVAL_SECONDS", 0.01)
    _, expired_device, expired = issue_access(end_offset=-1)
    _, deactivated_device, deactivated = issue_access()
    _, later_device, later = issue_access()
    _, future_device, future = issue_access(start_offset=3600, end_offset=7200)
    current = datetime.now(UTC)
    with core.connect() as db:
        db.execute("UPDATE invitations SET active=0 WHERE id=?", (deactivated,))
        db.execute("UPDATE invitations SET usage_count=usage_limit WHERE id=?", (later,))

    def remaining():
        with core.connect() as db:
            return (
                {row["id"] for row in db.execute("SELECT id FROM invitations")},
                {row["id"] for row in db.execute("SELECT id FROM devices")},
            )

    assert remaining() == (
        {expired, deactivated, later, future},
        {expired_device, deactivated_device, later_device, future_device},
    )
    with TestClient(admin_app.app):
        assert remaining() == ({later, future}, {later_device, future_device})
        with core.connect() as db:
            items = {item["id"]: item for item in list_invitations(db, current)}
            assert items[later]["status"] == "inactive"
            assert items[later]["usage_count"] == items[later]["usage_limit"]
            db.execute("UPDATE invitations SET end_at=? WHERE id=?",
                       ((current - timedelta(seconds=1)).isoformat(), later))
        wait_until(lambda: remaining() == ({future}, {future_device}))
