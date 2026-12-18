from datetime import UTC, datetime, timedelta

import pytest
from app import core
from app.services.invitations import create_invitation, list_invitations
from conftest import create_invitation_row
from fastapi import HTTPException


def test_creation_generates_64_random_bytes_as_base64(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    core.run_migrations()
    current = datetime.now(UTC)
    with core.connect() as db:
        invitation, token = create_invitation(
            db,
            current + timedelta(minutes=1),
            current + timedelta(days=1),
            1,
            ["volume"],
            current,
            source="addon",
        )
    assert len(token) == 88
    assert invitation["usage_count"] == 0


@pytest.mark.parametrize(
    ("active", "end_offset", "expected_status"),
    [(1, 1, "full"), (0, 1, "inactive"), (1, 0, "inactive")],
)
def test_status_when_usage_is_exhausted(tmp_path, monkeypatch, active, end_offset, expected_status) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    core.run_migrations()
    current = datetime.now(UTC)
    with core.connect() as db:
        db.execute(
            "INSERT INTO invitations(id,token,start_at,end_at,usage_count,usage_limit,active,created_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (
                "invitation",
                "token",
                (current - timedelta(minutes=1)).isoformat(),
                (current + timedelta(days=end_offset)).isoformat(),
                1,
                1,
                active,
                current.isoformat(),
            ),
        )
        assert list_invitations(db, current)[0]["status"] == expected_status


def test_creation_rejects_invalid_date_range(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    core.run_migrations()
    current = datetime.now(UTC)
    with core.connect() as db, pytest.raises(HTTPException, match="end_at must be after start_at"):
        create_invitation(
            db, current + timedelta(hours=2), current + timedelta(hours=1), 1, ["volume"], current, source="addon",
        )


@pytest.mark.parametrize(("short", "long"), [("addon", "dashboard"), ("dashboard", "addon")])
def test_auto_cleaning_uses_each_creation_age_and_protects_linked_and_legacy(
    tmp_path, monkeypatch, issue_access, short, long,
) -> None:
    from app.services.auto_cleaning import clean_empty_invitations

    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    core.run_migrations()
    current = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
    _, device, linked = issue_access()
    with core.connect() as db:
        old, _ = create_invitation_row(db, ["volume"], start_offset=180, end_offset=7200)
        edge, _ = create_invitation_row(db)
        young, _ = create_invitation_row(db)
        other, _ = create_invitation_row(db)
        other_edge, _ = create_invitation_row(db)
        legacy, _ = create_invitation_row(db)
        for invitation, age, source in (
            (old, 120, short), (edge, 60, short), (young, 59.999999, short),
            (other, 120, long), (other_edge, 180, long), (linked, 240, long), (legacy, 240, "unknown"),
        ):
            db.execute("UPDATE invitations SET created_at=?, source=? WHERE id=?",
                       ((current - timedelta(seconds=age)).isoformat(), source, invitation))
        db.execute("UPDATE devices SET active=0 WHERE id=?", (device,))
        db.execute("UPDATE invitations SET usage_count=1 WHERE id=?", (old,))

    def run() -> None:
        with core.connect() as db:
            clean_empty_invitations(db, current)

    def remaining() -> set[str]:
        with core.connect() as db:
            return {row["id"] for row in db.execute("SELECT id FROM invitations")}

    run()
    assert remaining() == {old, edge, young, other, other_edge, linked, legacy}
    with core.connect() as db:
        delays = {short: 1, long: 3}
        db.execute(
            "UPDATE configuration SET auto_cleaning=json_set(auto_cleaning, '$.enabled', json('true'), "
            "'$.delay_minutes', ?, '$.dashboard_delay_minutes', ?) WHERE id=1",
            (delays["addon"], delays["dashboard"]),
        )
    run()
    assert remaining() == {young, other, linked, legacy}
    with core.connect() as db:
        assert db.execute("SELECT id FROM devices").fetchone()["id"] == device
        assert db.execute("SELECT 1 FROM invitation_privileges WHERE invitation_id=?", (old,)).fetchone() is None
