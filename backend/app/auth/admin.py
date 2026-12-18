"""GuestPlayer access policies for verified Home Assistant ingress requests."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass

from fastapi import HTTPException, Request

from app.api.origin import require_csrf
from app.core import connect, record_event

ADMIN_GROUP = "system-admin"
ADMIN_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]+")


@dataclass(frozen=True)
class IngressIdentity:
    user_id: str
    groups: frozenset[str]

    @property
    def is_admin(self) -> bool:
        return ADMIN_GROUP in self.groups


def authenticate_ingress(request: Request) -> IngressIdentity:
    if os.getenv("GUESTPLAYER_ADMIN_INGRESS_READY") == "0":
        raise HTTPException(503, "administrator ingress unavailable")
    headers = request.headers
    user_id = headers.get("x-ha-verified-user", "")
    expected_token = os.getenv("GUESTPLAYER_INGRESS_TOKEN")
    if not user_id.strip() or headers.get("x-ha-verified-source") != "supervisor":
        record_event("auth", "warning", "administrator authentication rejected")
        raise HTTPException(401, "administrator identity required")
    if expected_token and headers.get("x-ingress-token") != expected_token:
        record_event("auth", "warning", "administrator token rejected")
        raise HTTPException(401, "administrator identity required")
    groups = frozenset(group.strip() for group in headers.get("x-ha-verified-groups", "").split(",") if group.strip())
    return IngressIdentity(user_id, groups)


def require_admin(identity: IngressIdentity) -> None:
    if not identity.is_admin:
        record_event("auth", "warning", "administrator authorization denied: HA admin group not verified")
        raise HTTPException(403, "administrator access denied")
    with connect() as db:
        row = db.execute("SELECT allowed_admin_ids FROM configuration WHERE id=1").fetchone()
    allowed = _parse_admin_ids(row["allowed_admin_ids"] if row else None)
    if allowed is None:
        record_event("auth", "warning", "administrator authorization denied: invalid allow-list configuration")
        raise HTTPException(403, "administrator access denied")
    if not _matches_allow_list(identity, allowed):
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


def _parse_admin_ids(raw: str | None) -> set[str] | None:
    if isinstance(raw, str):
        try:
            return set(validate_admin_ids(json.loads(raw)))
        except (TypeError, ValueError, RecursionError):
            pass
    return None


def _matches_allow_list(identity: IngressIdentity, allowed: set[str]) -> bool:
    return not allowed or identity.user_id in allowed


def visible_admin_ids(identity: IngressIdentity, raw: str | None) -> list[str] | None:
    if not identity.is_admin:
        return None
    allowed = _parse_admin_ids(raw)
    return sorted(allowed) if allowed is not None and _matches_allow_list(identity, allowed) else None


def authorize_panel_request(request: Request) -> IngressIdentity:
    identity = authenticate_ingress(request)
    if os.getenv("GUESTPLAYER_ADMIN_ONLY") != "0":
        require_admin(identity)
    return identity


def admin_access(request: Request) -> IngressIdentity:
    identity = authorize_panel_request(request)
    require_csrf(request, ingress=True)
    return identity


def maintenance_access(request: Request) -> None:
    require_admin(authenticate_ingress(request))
    require_csrf(request, ingress=True)
