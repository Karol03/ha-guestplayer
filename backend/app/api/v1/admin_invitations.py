from __future__ import annotations

import os
import sqlite3
from datetime import UTC, datetime
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.auth.admin import admin_access
from app.core import connect
from app.services.invitations import (
    PRIVILEGES,
    Privilege,
    create_invitation,
    deactivate_device,
    deactivate_invitation,
    delete_invitation,
    list_devices,
    list_invitations,
)

router = APIRouter(prefix="/api/v1/admin", tags=["admin-invitations"])


class InvitationCreateRequest(BaseModel):
    start_at: datetime
    end_at: datetime
    usage_limit: int = Field(ge=1, le=16)
    privileges: list[Privilege] = Field(default_factory=list)


@router.get("/devices", dependencies=[Depends(admin_access)])
def get_devices() -> dict:
    with connect() as db:
        return {"items": list_devices(db)}


@router.post("/devices/{device_id}/deactivate", dependencies=[Depends(admin_access)])
def post_deactivate_device(device_id: str) -> dict[str, str]:
    with connect() as db:
        return deactivate_device(db, device_id)


@router.get("/invitations", dependencies=[Depends(admin_access)])
def get_invitations() -> dict:
    with connect() as db:
        return {"items": list_invitations(db, datetime.now(UTC))}


@router.post("/invitations/{invitation_id}/deactivate", dependencies=[Depends(admin_access)])
def post_deactivate_invitation(invitation_id: str) -> dict[str, str]:
    with connect() as db:
        return deactivate_invitation(db, invitation_id)


@router.delete("/invitations/{invitation_id}", dependencies=[Depends(admin_access)])
def delete_admin_invitation(invitation_id: str) -> dict[str, str]:
    with connect() as db:
        return delete_invitation(db, invitation_id)


@router.post("/invitations", dependencies=[Depends(admin_access)])
def post_invitation(payload: InvitationCreateRequest) -> dict:
    public_url = os.getenv("GUESTPLAYER_PUBLIC_URL", "").strip().rstrip("/")
    try:
        url = urlsplit(public_url)
    except ValueError:
        url = None
    if url is None or url.scheme != "https" or not url.hostname:
        raise HTTPException(422, "set the public_url add-on option to an HTTPS URL before generating invitations")
    current = datetime.now(UTC)
    try:
        with connect() as db:
            invitation, token = create_invitation(
                db,
                payload.start_at,
                payload.end_at,
                payload.usage_limit,
                list(payload.privileges),
                current,
            )
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(503, "invitation generation failed") from exc
    return {"invitation": invitation, "token": token, "public_url": public_url}


__all__ = ["PRIVILEGES", "router"]
