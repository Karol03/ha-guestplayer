from datetime import UTC, datetime, timedelta

import pytest
from app import core
from app.services.invitations import create_invitation, list_invitations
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
            db, current + timedelta(hours=2), current + timedelta(hours=1), 1, ["volume"], current,
        )
