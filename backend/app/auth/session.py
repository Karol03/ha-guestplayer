from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, Request

from app.core import connect
from app.services.access_tokens import hash_token
from app.services.invitation_limits import marker_coordinates

COOKIE_NAME = "gp_access"
LAST_SEEN_INTERVAL_SECONDS = 60
# Canonical unpadded URL-safe Base64 for the 64 bytes emitted by generate_token().
_ACCESS_TOKEN = re.compile(r"[A-Za-z0-9_-]{85}[AQgw]")


def verify_access_token(db, raw_token: str | None) -> dict[str, Any] | None:
    """Return the device identity and privileges, or None if the token grants no access."""
    if not raw_token or not public_player_enabled(db):
        return None
    row = db.execute(
        "SELECT d.id AS device_id, d.last_seen_at AS last_seen_at, d.marker_slot AS marker_slot, "
        "CASE WHEN d.device_summary IS NULL THEN d.name ELSE 'Unknown device' END AS name, "
        "i.id AS invitation_id, i.start_at AS start_at, i.end_at AS end_at "
        "FROM devices d JOIN invitations i ON i.id = d.invitation_id "
        "WHERE d.token_hash=? AND d.active=1 AND (i.active=1 OR i.deactivated_at IS NOT NULL)",
        (hash_token(raw_token),),
    ).fetchone()
    if not row:
        return None
    current = datetime.now(UTC)
    start_at = datetime.fromisoformat(row["start_at"])
    end_at = datetime.fromisoformat(row["end_at"])
    start_at = start_at if start_at.tzinfo else start_at.replace(tzinfo=UTC)
    end_at = end_at if end_at.tzinfo else end_at.replace(tzinfo=UTC)
    if not start_at <= current < end_at:
        return None
    privileges = [
        item["privilege"]
        for item in db.execute(
            "SELECT privilege FROM invitation_privileges WHERE invitation_id=? ORDER BY privilege",
            (row["invitation_id"],),
        )
    ]
    _touch_last_seen(db, row["device_id"], row["last_seen_at"], current)
    return {"device_id": row["device_id"], "name": row["name"],
            "invitation_id": row["invitation_id"], "privileges": privileges,
            "marker": marker_coordinates(row["marker_slot"])}


def public_player_enabled(db) -> bool:
    """The administrator can switch the whole guest player off; every token then stops working."""
    row = db.execute("SELECT public_player_enabled FROM configuration WHERE id=1").fetchone()
    return row is None or bool(row["public_player_enabled"])


def _touch_last_seen(db, device_id: str, last_seen_at: str | None, current: datetime) -> None:
    if last_seen_at:
        previous = datetime.fromisoformat(last_seen_at)
        if (current - previous).total_seconds() < LAST_SEEN_INTERVAL_SECONDS:
            return
    db.execute("UPDATE devices SET last_seen_at=? WHERE id=?", (current.isoformat(), device_id))
    db.commit()


def identify(raw_token: str | None) -> dict[str, Any] | None:
    if not raw_token or not _ACCESS_TOKEN.fullmatch(raw_token):
        return None
    db = connect()
    try:
        return verify_access_token(db, raw_token)
    finally:
        db.close()


def has_privilege(device: dict[str, Any] | None, privilege: str) -> bool:
    return device is not None and privilege in device["privileges"]


def require_player(request: Request, privilege: str | None = None) -> dict[str, Any]:
    device = identify(request.cookies.get(COOKIE_NAME))
    if device is None:
        raise HTTPException(401, {"code": "unauthorized", "message": "access denied"})
    if privilege and privilege not in device["privileges"]:
        raise HTTPException(403, {"code": "forbidden", "message": "privilege not granted"})
    return device
