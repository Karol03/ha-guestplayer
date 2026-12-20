from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field

from app.api.origin import require_csrf
from app.auth.session import require_player
from app.services.ma_proxy import PLAYER_ACTIONS, InvalidParams, RateLimited, ma_proxy
from app.services.music_assistant import MusicAssistantError
from app.services.search_artwork import ArtworkBusy

router = APIRouter(prefix="/api/v1/player", tags=["player"])


class PlayerAction(BaseModel):
    action: str = Field(min_length=1, max_length=32)
    params: dict[str, Any] = Field(default_factory=dict)


def player_device(request: Request) -> dict[str, Any]:
    """Require a valid access token and protect mutations before using it."""
    require_csrf(request)
    return require_player(request)


Device = Annotated[dict[str, Any], Depends(player_device)]


@router.post("/actions")
async def player_action(body: PlayerAction, device: Device) -> dict[str, Any]:
    if body.action not in PLAYER_ACTIONS:
        raise HTTPException(422, {"code": "http_422", "message": "unknown action"})
    try:
        result = await ma_proxy.perform(device, body.action, body.params)
    except InvalidParams as exc:
        raise HTTPException(422, {"code": "http_422", "message": str(exc)}) from exc
    except RateLimited as exc:
        raise _too_many(exc) from exc
    return result.as_dict()


@router.get("/state")
async def player_state(device: Device) -> dict[str, Any]:
    # Keep queue snapshots on the same event loop as WebSocket fan-out and MA updates.
    return ma_proxy.state_view(device)


@router.get("/queue")
async def player_queue(device: Device) -> dict[str, Any]:
    return ma_proxy.get_queue(device)


@router.get("/search")
async def player_search(device: Device, q: str = Query("", max_length=200)) -> dict[str, list]:
    try:
        return await ma_proxy.search(device, q)
    except RateLimited as exc:
        raise _too_many(exc) from exc
    except MusicAssistantError as exc:
        raise HTTPException(502, {"code": "search_failed", "message": "music search failed"}) from exc


@router.get("/search-artwork/{result_id}")
async def player_search_artwork(request: Request, result_id: str) -> Response:
    return await artwork_response(require_player(request, "search"), result_id)


async def artwork_response(device: dict[str, Any], result_id: str) -> Response:
    try:
        artwork = await ma_proxy.search_artwork(device["device_id"], result_id)
    except ArtworkBusy as exc:
        raise HTTPException(429, {"code": "rate_limited", "message": "too many requests"}) from exc
    if artwork is None:
        raise HTTPException(404, {"code": "not_found", "message": "artwork unavailable"})
    media_type, data = artwork
    return Response(data, media_type=media_type, headers={"X-Content-Type-Options": "nosniff"})


def _too_many(exc: RateLimited) -> HTTPException:
    return HTTPException(429, {"code": "rate_limited", "message": "too many requests"},
                         headers={"Retry-After": str(exc.retry_after)})


__all__ = ["router"]

