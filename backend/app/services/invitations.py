from __future__ import annotations

import base64
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, get_args
from uuid import uuid4

from fastapi import HTTPException

from app.services.access_tokens import hash_token

START_GRACE = timedelta(minutes=2)

Privilege = Literal[
    "playback_control",
    "track_navigation",
    "seek",
    "volume",
    "search",
    "queue_add",
    "queue_visibility",
    "queue_edit",
    "queue_clear",
]
PRIVILEGES = get_args(Privilege)


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _iso(value: datetime) -> str:
    return _utc(value).isoformat()


def _effective_status(row: Any, current: datetime) -> str:
    start_at = datetime.fromisoformat(row["start_at"])
    end_at = datetime.fromisoformat(row["end_at"])
    active = bool(row["active"])
    usable = _utc(start_at) <= current < _utc(end_at)
    within_usage = row["usage_count"] < row["usage_limit"]
    return "active" if active and usable and within_usage else "inactive"


def _privileges(db, invitation_id: str) -> list[str]:
    rows = db.execute(
        "SELECT privilege FROM invitation_privileges "
        "WHERE invitation_id=? ORDER BY privilege",
        (invitation_id,),
    ).fetchall()
    return [row["privilege"] for row in rows]


def list_devices(db) -> list[dict[str, Any]]:
    rows = db.execute(
        "SELECT id, name, key, invitation_id, active, created_at, deactivated_at "
        "FROM devices ORDER BY name, id"
    ).fetchall()
    return [
        {
            **dict(row),
            "active": bool(row["active"]),
        }
        for row in rows
    ]


def deactivate_device(db, device_id: str) -> dict[str, str]:
    row = db.execute("SELECT id FROM devices WHERE id=?", (device_id,)).fetchone()
    if not row:
        raise HTTPException(404, "device not found")
    db.execute(
        "UPDATE devices SET active=0, deactivated_at=COALESCE(deactivated_at, ?) "
        "WHERE id=?",
        (datetime.now(UTC).isoformat(), device_id),
    )
    return {"status": "deactivated", "device_id": device_id}


def list_invitations(db, current: datetime) -> list[dict[str, Any]]:
    rows = db.execute(
        "SELECT id, start_at, end_at, usage_count, usage_limit, active, "
        "deactivated_at, created_at FROM invitations ORDER BY created_at DESC, id"
    ).fetchall()
    return [
        {
            "id": row["id"],
            "status": _effective_status(row, current),
            "start_at": row["start_at"],
            "end_at": row["end_at"],
            "usage_count": row["usage_count"],
            "usage_limit": row["usage_limit"],
            "privileges": _privileges(db, row["id"]),
            "deactivated_at": row["deactivated_at"],
            "created_at": row["created_at"],
        }
        for row in rows
    ]


def deactivate_invitation(db, invitation_id: str) -> dict[str, str]:
    if not _delete_invitations(db, "id=?", (invitation_id,)):
        raise HTTPException(404, "invitation not found")
    return {"status": "deactivated", "invitation_id": invitation_id}


def purge_invitations(db, current: datetime) -> None:
    _delete_invitations(db, "active=0 OR end_at<=?", (_iso(current),))


def _delete_invitations(db, condition: str, params: tuple[str, ...]) -> int:
    # The first DELETE acquires the write lock before a concurrent redemption can add a device.
    db.execute(
        "DELETE FROM devices WHERE invitation_id IN "
        f"(SELECT id FROM invitations WHERE {condition})",
        params,
    )
    return db.execute(f"DELETE FROM invitations WHERE {condition}", params).rowcount


def create_invitation(db, start_at: datetime, end_at: datetime, usage_limit: int,
                      privileges: list[str], current: datetime) -> tuple[dict[str, Any], str]:
    start = _utc(start_at)
    end = _utc(end_at)
    # The admin form has minute precision and the request takes time to arrive, so a start
    # slightly in the past means "now" rather than an error.
    if start < current - START_GRACE:
        raise HTTPException(422, "start_at must not be earlier than now")
    start = max(start, current)
    if end <= start:
        raise HTTPException(422, "end_at must be after start_at")
    try:
        max_end = current.replace(year=current.year + 1)
    except ValueError:
        max_end = current.replace(year=current.year + 1, day=28)
    if end > max_end:
        raise HTTPException(422, "end_at must be no more than one year ahead")
    unknown = sorted(set(privileges) - set(PRIVILEGES))
    if unknown:
        raise HTTPException(422, detail={"message": "unknown privilege", "privileges": unknown})

    invitation_id = str(uuid4())
    token = base64.b64encode(secrets.token_bytes(64)).decode("ascii")
    created_at = current.isoformat()
    db.execute(
        "INSERT INTO invitations(id, token, start_at, end_at, usage_count, usage_limit, "
        "active, deactivated_at, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
        # Only the hash is stored: the raw token is shown to the administrator once.
        (invitation_id, hash_token(token), _iso(start), _iso(end), 0, usage_limit, 1, None, created_at),
    )
    db.executemany(
        "INSERT INTO invitation_privileges(invitation_id, privilege) VALUES(?, ?)",
        [(invitation_id, privilege) for privilege in sorted(set(privileges))],
    )
    invitation = {
        "id": invitation_id,
        "status": _effective_status(
            {
                "start_at": _iso(start),
                "end_at": _iso(end),
                "usage_count": 0,
                "usage_limit": usage_limit,
                "active": 1,
            },
            current,
        ),
        "start_at": _iso(start),
        "end_at": _iso(end),
        "usage_count": 0,
        "usage_limit": usage_limit,
        "privileges": sorted(set(privileges)),
        "created_at": created_at,
    }
    return invitation, token
