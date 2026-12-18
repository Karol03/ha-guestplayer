from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from app.auth.admin import admin_access
from app.core import connect
from app.services.fast_invitations import create_fast_invitation
from app.services.invitations import (
    PRIVILEGES,
    Privilege,
    create_invitation,
    deactivate_device,
    deactivate_invitation,
    delete_invitation,
    invitation_public_url,
    list_devices,
    list_invitations,
)

router = APIRouter(prefix="/api/v1/admin", tags=["admin-invitations"])


class InvitationCreateRequest(BaseModel):
    start_at: datetime
    end_at: datetime
    usage_limit: int = Field(ge=1, le=16)
    privileges: list[Privilege] = Field(default_factory=list)


class FastInvitationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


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
    public_url = invitation_public_url()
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
                source="addon",
            )
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(503, "invitation generation failed") from exc
    return {"invitation": invitation, "token": token, "public_url": public_url}


@router.get("/invitations/fast/context", dependencies=[Depends(admin_access)])
def fast_invitation_context(request: Request) -> dict[str, str]:
    return {"user_id": request.headers["x-ha-verified-user"]}


@router.post("/invitations/fast", dependencies=[Depends(admin_access)])
def post_fast_invitation(request: Request, _payload: FastInvitationCreateRequest) -> dict:
    if request.headers.getlist("x-guestplayer-expected-user") != [request.headers["x-ha-verified-user"]]:
        raise HTTPException(403, "dashboard and ingress users do not match")
    try:
        with closing(connect()) as db, db:
            invitation, token, public_url = create_fast_invitation(db)
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(503, "invitation generation failed") from exc
    return {"invitation": invitation, "token": token, "public_url": public_url}


__all__ = ["PRIVILEGES", "router"]
