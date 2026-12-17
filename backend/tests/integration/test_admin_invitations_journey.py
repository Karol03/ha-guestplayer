from datetime import UTC, datetime, timedelta

from app import core
from app.services.invitations import list_invitations


def test_invitation_status_expires_and_preserves_usage(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    core.run_migrations()
    current = datetime.now(UTC)
    with core.connect() as db:
        db.execute(
            "INSERT INTO invitations(id,token,start_at,end_at,usage_count,usage_limit,active,created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                "expired",
                "expired-token",
                (current - timedelta(days=2)).isoformat(),
                (current - timedelta(days=1)).isoformat(),
                1,
                2,
                1,
                current.isoformat(),
            ),
        )
        db.execute(
            "INSERT INTO invitations(id,token,start_at,end_at,usage_count,usage_limit,active,created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                "exhausted",
                "exhausted-token",
                (current - timedelta(days=1)).isoformat(),
                (current + timedelta(days=1)).isoformat(),
                2,
                2,
                1,
                current.isoformat(),
            ),
        )
        items = list_invitations(db, current)
    assert {item["id"]: item["status"] for item in items} == {
        "exhausted": "inactive",
        "expired": "inactive",
    }
    assert next(item for item in items if item["id"] == "exhausted")["usage_count"] == 2
