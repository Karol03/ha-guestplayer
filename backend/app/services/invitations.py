from __future__ import annotations

import base64
import json
import os
import secrets
from datetime import UTC, datetime
from typing import Any, Literal, get_args
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import HTTPException
from pydantic import AnyHttpUrl

from app.services.access_tokens import hash_token
from app.services.invitation_limits import MAX_INVITATION_GROUPS, marker_coordinates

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
InvitationCreationSource = Literal["addon", "dashboard"]


def invitation_public_url() -> str:
    public_url = os.getenv("GUESTPLAYER_PUBLIC_URL", "").strip().rstrip("/")
    try:
        parts = urlsplit(public_url)
        if (
            parts.scheme == "https" and parts.hostname and parts.port != 0 and parts.username is None
            and "?" not in public_url and "#" not in public_url
            and not any(char.isspace() or char == "\\" or ord(char) < 32 for char in public_url)
        ):
            AnyHttpUrl(public_url)
            return public_url
    except ValueError:
        pass
    raise HTTPException(422, "set the public_url add-on option to an HTTPS URL before generating invitations")


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _iso(value: datetime) -> str:
    return _utc(value).isoformat()


def _effective_status(row: Any, current: datetime) -> str:
    start_at = datetime.fromisoformat(row["start_at"])
    end_at = datetime.fromisoformat(row["end_at"])
    usable = _utc(start_at) <= current < _utc(end_at)
    if not row["active"] or not usable:
        return "inactive"
    return "full" if row["usage_count"] >= row["usage_limit"] else "active"


def _privileges(db, invitation_id: str) -> list[str]:
    rows = db.execute(
        "SELECT privilege FROM invitation_privileges "
        "WHERE invitation_id=? ORDER BY privilege",
        (invitation_id,),
    ).fetchall()
    return [row["privilege"] for row in rows]


def list_devices(db) -> list[dict[str, Any]]:
    rows = db.execute(
        "SELECT id, name, key, invitation_id, active, created_at, deactivated_at, device_summary, marker_slot "
        "FROM devices ORDER BY name, id"
    ).fetchall()
    devices = []
    for row in rows:
        device = dict(row)
        device["marker"] = marker_coordinates(device.pop("marker_slot"))
        device["active"] = bool(device["active"])
        if device["device_summary"] is not None:
            device["device_summary"] = json.loads(device["device_summary"])
        devices.append(device)
    return devices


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
        "deactivated_at, created_at, source FROM invitations ORDER BY created_at DESC, id"
    ).fetchall()
    return [
        {
            "id": row["id"],
            "source": row["source"],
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


_NO_JOINED_DEVICES = "NOT EXISTS (SELECT 1 FROM devices WHERE invitation_id=invitations.id)"


def deactivate_invitation(db, invitation_id: str) -> dict[str, str]:
    # Acquire the write lock before checking device membership, serializing with redemption.
    updated = db.execute(
        "UPDATE invitations SET active=0, deactivated_at=COALESCE(deactivated_at, ?) WHERE id=?",
        (_iso(datetime.now(UTC)), invitation_id),
    )
    if not updated.rowcount:
        raise HTTPException(404, "invitation not found")
    db.execute(f"DELETE FROM invitations WHERE id=? AND {_NO_JOINED_DEVICES}", (invitation_id,))
    return {"status": "deactivated", "invitation_id": invitation_id}


def delete_invitation(db, invitation_id: str) -> dict[str, str]:
    if not _delete_invitations(db, "id=?", (invitation_id,)):
        raise HTTPException(404, "invitation not found")
    return {"status": "deleted", "invitation_id": invitation_id}


def purge_invitations(db, current: datetime) -> None:
    _delete_invitations(
        db,
        "(active=1 AND end_at<=?) "
        f"OR (active=0 AND (deactivated_at IS NULL OR {_NO_JOINED_DEVICES}))",
        (_iso(current),),
    )


def _delete_invitations(db, condition: str, params: tuple[str, ...]) -> int:
    # The first DELETE acquires the write lock before a concurrent redemption can add a device.
    db.execute(
        "DELETE FROM devices WHERE invitation_id IN "
        f"(SELECT id FROM invitations WHERE {condition})",
        params,
    )
    return db.execute(f"DELETE FROM invitations WHERE {condition}", params).rowcount


def create_invitation(db, start_at: datetime, end_at: datetime, usage_limit: int,
                      privileges: list[str], current: datetime, *,
                      source: InvitationCreationSource) -> tuple[dict[str, Any], str]:
    start = max(_utc(start_at), current)
    end = _utc(end_at)
    if end <= start:
        raise HTTPException(422, "end_at must be after start_at")
    try:
        max_end = current.replace(year=current.year + 1)
    except ValueError:
        max_end = current.replace(year=current.year + 1, day=28)
    if end > max_end:
        raise HTTPException(422, "end_at must be no more than one year ahead")
    if not privileges:
        raise HTTPException(422, "at least one privilege is required")
    unknown = sorted(set(privileges) - set(PRIVILEGES))
    if unknown:
        raise HTTPException(422, detail={"message": "unknown privilege", "privileges": unknown})

    if db.execute("SELECT COUNT(*) FROM invitations").fetchone()[0] >= MAX_INVITATION_GROUPS:
        raise HTTPException(409, detail={
            "code": "invitation_group_limit",
            "message": f"The limit of {MAX_INVITATION_GROUPS} invitation groups was reached. Remove an invitation first.",
        })

    invitation_id = str(uuid4())
    token = base64.b64encode(secrets.token_bytes(64)).decode("ascii")
    created_at = current.isoformat()
    db.execute(
        "INSERT INTO invitations(id, token, start_at, end_at, usage_count, usage_limit, "
        "active, deactivated_at, created_at, source) VALUES(?,?,?,?,?,?,?,?,?,?)",
        # Only the hash is stored: the raw token is shown to the administrator once.
        (invitation_id, hash_token(token), _iso(start), _iso(end), 0, usage_limit, 1, None, created_at, source),
    )
    db.executemany(
        "INSERT INTO invitation_privileges(invitation_id, privilege) VALUES(?, ?)",
        [(invitation_id, privilege) for privilege in sorted(set(privileges))],
    )
    invitation = {
        "id": invitation_id,
        "source": source,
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
