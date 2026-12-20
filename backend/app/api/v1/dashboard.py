"""Player API for the Home Assistant dashboard card, used only through ingress.

It lives in the guest application because that process owns the Music Assistant connection and the
record of which guest added each queue item. Public requests never reach it: nginx answers 404 on the
public port, and only its ingress listener adds the per-start key checked here.
"""

from __future__ import annotations

import os
import secrets
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from app.api.v1.player import PlayerAction, artwork_response, player_action, player_search
from app.auth.admin import admin_access
from app.services.invitations import PRIVILEGES
from app.services.ma_proxy import ma_proxy

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


def dashboard_device(request: Request) -> dict[str, Any]:
    """A Home Assistant user as a player client: every privilege, the guests' limits, no mark."""
    key = os.getenv("GUESTPLAYER_DASHBOARD_KEY", "")
    sent = request.headers.get("x-guestplayer-dashboard", "")
    if not key or not secrets.compare_digest(sent.encode(), key.encode()):
        raise HTTPException(404, {"code": "not_found", "message": "not found"})
    identity = admin_access(request)
    return {"device_id": f"dashboard:{identity.user_id}", "privileges": list(PRIVILEGES), "marker": None}


Device = Annotated[dict[str, Any], Depends(dashboard_device)]


@router.get("/state")
async def dashboard_state(device: Device) -> dict[str, Any]:
    return ma_proxy.state_view(device)


@router.post("/actions")
async def dashboard_action(body: PlayerAction, device: Device) -> dict[str, Any]:
    return await player_action(body, device)


@router.get("/search")
async def dashboard_search(device: Device, q: str = Query("", max_length=200)) -> dict[str, list]:
    return await player_search(device, q)


@router.get("/search-artwork/{result_id}")
async def dashboard_search_artwork(device: Device, result_id: str) -> Response:
    return await artwork_response(device, result_id)
