"""Administrator check for requests that arrive through Home Assistant ingress."""

from __future__ import annotations

import json
import os
from typing import Annotated

from fastapi import Header, HTTPException, Request

from app.api.origin import require_csrf
from app.core import connect, record_event

ADMIN_GROUP = "system-admin"


def require_admin(verified_user: str | None, verified_source: str | None = None,
                  ingress_token: str | None = None, verified_groups: str | None = None) -> None:
    expected_token = os.getenv("GUESTPLAYER_INGRESS_TOKEN")
    if not verified_user or verified_source != "supervisor":
        record_event("auth", "warning", "administrator authentication rejected")
        raise HTTPException(401, "administrator identity required")
    if expected_token and ingress_token != expected_token:
        record_event("auth", "warning", "administrator token rejected")
        raise HTTPException(401, "administrator identity required")
    # Supervisor already refuses non-administrators for a panel_admin add-on. When it also sends
    # the user's groups, check them here too, so a Supervisor change cannot silently open the panel.
    groups = {group.strip() for group in (verified_groups or "").split(",") if group.strip()}
    if groups and ADMIN_GROUP not in groups:
        record_event("auth", "warning", "administrator authorization denied: not an HA administrator")
        raise HTTPException(403, "administrator access denied")
    with connect() as db:
        row = db.execute("SELECT allowed_admin_ids FROM configuration WHERE id=1").fetchone()
        allowed = parse_admin_ids(row["allowed_admin_ids"] if row else "")
    # An empty allow-list means every Home Assistant administrator: the ingress panel is
    # registered with panel_admin, so Supervisor only lets HA administrators reach it.
    if allowed and verified_user not in allowed:
        record_event("auth", "warning", "administrator authorization denied")
        raise HTTPException(403, "administrator access denied")


def parse_admin_ids(raw: str | None) -> set[str]:
    raw = (raw or "").strip()
    if raw.startswith("["):
        try:
            values = json.loads(raw)
        except ValueError:
            values = []
        return {str(value).strip() for value in values if str(value).strip()} if isinstance(values, list) else set()
    return {value.strip() for value in raw.split(",") if value.strip()}




def admin_access(
    request: Request,
    x_ha_verified_user: Annotated[str | None, Header()] = None,
    x_ha_verified_source: Annotated[str | None, Header()] = None,
    x_ingress_token: Annotated[str | None, Header()] = None,
    x_ha_verified_groups: Annotated[str | None, Header()] = None,
) -> None:
    """FastAPI dependency for every administrator route."""
    require_admin(x_ha_verified_user, x_ha_verified_source, x_ingress_token, x_ha_verified_groups)
    require_csrf(request, ingress=True)
