"""Administrator check for requests that arrive through Home Assistant ingress."""

from __future__ import annotations

import json
import os
import re

from fastapi import HTTPException, Request

from app.api.origin import require_csrf
from app.core import connect, record_event

ADMIN_GROUP = "system-admin"
ADMIN_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]+")


def require_admin(verified_user: str | None, verified_source: str | None = None,
                  ingress_token: str | None = None, verified_groups: str | None = None) -> None:
    expected_token = os.getenv("GUESTPLAYER_INGRESS_TOKEN")
    if not (verified_user or "").strip() or verified_source != "supervisor":
        record_event("auth", "warning", "administrator authentication rejected")
        raise HTTPException(401, "administrator identity required")
    if expected_token and ingress_token != expected_token:
        record_event("auth", "warning", "administrator token rejected")
        raise HTTPException(401, "administrator identity required")
    groups = {group.strip() for group in (verified_groups or "").split(",") if group.strip()}
    if ADMIN_GROUP not in groups:
        record_event("auth", "warning", "administrator authorization denied: HA admin group not verified")
        raise HTTPException(403, "administrator access denied")
    with connect() as db:
        row = db.execute("SELECT allowed_admin_ids FROM configuration WHERE id=1").fetchone()
    allowed = configured_admin_ids(row["allowed_admin_ids"] if row else None)
    # An empty allow-list permits any verified Home Assistant administrator.
    if allowed and verified_user not in allowed:
        record_event("auth", "warning", "administrator authorization denied")
        raise HTTPException(403, "administrator access denied")


def validate_admin_ids(values: object) -> list[str]:
    if not isinstance(values, list):
        raise TypeError("administrator IDs must be a list")
    normalized = []
    for value in values:
        if not isinstance(value, str):
            raise TypeError("administrator IDs must be strings")
        admin_id = value.strip()
        if not ADMIN_ID_PATTERN.fullmatch(admin_id):
            raise ValueError("administrator IDs must contain only ASCII letters, digits, hyphens or underscores")
        normalized.append(admin_id)
    return normalized


def configured_admin_ids(raw: str | None) -> set[str]:
    if isinstance(raw, str):
        try:
            return set(validate_admin_ids(json.loads(raw)))
        except (TypeError, ValueError, RecursionError):
            pass
    record_event("auth", "warning", "administrator authorization denied: invalid allow-list configuration")
    raise HTTPException(403, "administrator access denied")


def authorize_admin_request(request: Request) -> None:
    if os.getenv("GUESTPLAYER_ADMIN_INGRESS_READY") == "0":
        raise HTTPException(503, "administrator ingress unavailable")
    headers = request.headers
    require_admin(
        headers.get("x-ha-verified-user"),
        headers.get("x-ha-verified-source"),
        headers.get("x-ingress-token"),
        headers.get("x-ha-verified-groups"),
    )


def admin_access(request: Request) -> None:
    authorize_admin_request(request)
    require_csrf(request, ingress=True)
