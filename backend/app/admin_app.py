"""Admin application: configuration, invitations, devices and health, behind HA ingress.

Served only on the ingress port. It never connects to Music Assistant (it reads the status the
guest application stores) and has no guest player routes.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sqlite3
from contextlib import closing, suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError, field_validator
from starlette.responses import JSONResponse

from app.api.v1.admin_invitations import router as admin_invitations_router
from app.auth.admin import (
    IngressIdentity,
    admin_access,
    authorize_panel_request,
    maintenance_access,
    require_admin,
    validate_admin_ids,
    visible_admin_ids,
)
from app.core import (
    DB_PATH,
    connect,
    create_app,
    load_ma_status,
    now,
    record_event,
    wait_for_schema,
)
from app.db.backup import backup_database
from app.services.auto_cleaning import (
    AutoCleaningSettingsUnavailable,
    AutoCleaningUpdate,
    clean_empty_invitations,
    read_auto_cleaning,
    save_auto_cleaning,
)
from app.services.fast_invitations import FastInvitationPreset, read_fast_invitation
from app.services.invitations import purge_invitations

INVITATION_CLEANUP_INTERVAL_SECONDS = 60
logger = logging.getLogger(__name__)


class AdminConfig(BaseModel):
    public_player_enabled: bool = True
    allowed_admin_ids: list[str] | None = None
    fast_invitation: FastInvitationPreset = Field(
        default_factory=lambda: FastInvitationPreset(enabled=False, settings=None),
    )
    auto_cleaning: AutoCleaningUpdate = Field(
        default_factory=lambda: AutoCleaningUpdate(enabled=False),
    )

    @field_validator("allowed_admin_ids")
    @classmethod
    def normalize_admin_ids(cls, values: list[str] | None) -> list[str] | None:
        return validate_admin_ids(values) if values is not None else None


app = create_app(
    "GuestPlayer Admin",
    html_csp=(
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"
    ),
)


def clean_up_invitations() -> None:
    with closing(connect()) as db, db:
        purge_invitations(db, datetime.now(UTC))


def clean_up_empty_invitations() -> None:
    try:
        with closing(connect()) as db, db:
            clean_empty_invitations(db, datetime.now(UTC))
    except (sqlite3.Error, AutoCleaningSettingsUnavailable):
        logger.exception("Age-based invitation cleanup failed")


async def invitation_cleanup_loop() -> None:
    while True:
        await asyncio.sleep(INVITATION_CLEANUP_INTERVAL_SECONDS)
        try:
            await asyncio.to_thread(clean_up_invitations)
        except sqlite3.Error:
            logger.exception("Invitation cleanup failed")
        await asyncio.to_thread(clean_up_empty_invitations)


@app.on_event("startup")
async def startup() -> None:
    await asyncio.to_thread(wait_for_schema)
    await asyncio.to_thread(clean_up_invitations)
    await asyncio.to_thread(clean_up_empty_invitations)
    app.state.invitation_cleanup = asyncio.create_task(invitation_cleanup_loop())


@app.on_event("shutdown")
async def shutdown() -> None:
    task = app.state.invitation_cleanup
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


@app.get("/api/v1/admin/config")
def admin_config(identity: Annotated[IngressIdentity, Depends(admin_access)]) -> dict[str, Any]:
    with connect() as db:
        config = db.execute("SELECT * FROM configuration WHERE id=1").fetchone()
        fast_invitation = read_fast_invitation(db)
        try:
            auto_cleaning = read_auto_cleaning(db)
        except AutoCleaningSettingsUnavailable as exc:
            raise HTTPException(503, str(exc)) from exc
    configuration: dict[str, Any] = {
        "public_player_enabled": bool(config["public_player_enabled"]),
        "fast_invitation": fast_invitation.model_dump(),
        "auto_cleaning": auto_cleaning.model_dump(),
    }
    allowed = visible_admin_ids(identity, config["allowed_admin_ids"])
    if allowed is not None:
        configuration["allowed_admin_ids"] = allowed
    return {"configuration": configuration}


@app.put("/api/v1/admin/config")
def save_admin_config(payload: AdminConfig, identity: Annotated[IngressIdentity, Depends(admin_access)]) -> dict[str, Any]:
    if payload.allowed_admin_ids is not None:
        require_admin(identity)
    result: dict[str, Any] = {"status": "saved"}
    with connect() as db:
        if "auto_cleaning" in payload.model_fields_set:
            try:
                saved = save_auto_cleaning(db, payload.auto_cleaning)
            except AutoCleaningSettingsUnavailable as exc:
                raise HTTPException(503, str(exc)) from exc
            except ValidationError as exc:
                raise HTTPException(422, "configure both auto-cleaning delays before enabling") from exc
            if not payload.auto_cleaning.is_legacy_full_save:
                result["auto_cleaning"] = saved.model_dump()
        if payload.allowed_admin_ids is not None:
            db.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1",
                       (json.dumps(payload.allowed_admin_ids),))
        if "fast_invitation" in payload.model_fields_set:
            db.execute("UPDATE configuration SET fast_invitation=? WHERE id=1",
                       (payload.fast_invitation.model_dump_json(),))
        if "public_player_enabled" in payload.model_fields_set:
            db.execute("UPDATE configuration SET public_player_enabled=?, updated_at=? WHERE id=1",
                       (int(payload.public_player_enabled), now()))
        else:
            db.execute("UPDATE configuration SET updated_at=? WHERE id=1", (now(),))
    record_event("config", "info", "configuration updated")
    return result


@app.get("/api/v1/admin/health", dependencies=[Depends(admin_access)])
def admin_health() -> dict[str, Any]:
    return {"service": "ok", "music_assistant": load_ma_status()}


@app.get("/api/v1/admin/events", dependencies=[Depends(maintenance_access)])
def admin_events(cursor: int = Query(0, ge=0)) -> dict[str, Any]:
    with connect() as db:
        rows = db.execute(
            "SELECT id, category, severity, message, details, created_at FROM events "
            "ORDER BY id DESC LIMIT 50 OFFSET ?", (cursor,)
        ).fetchall()
    return {"items": [dict(row) for row in rows]}


@app.post("/api/v1/admin/backup", dependencies=[Depends(maintenance_access)])
def backup() -> dict[str, str]:
    target = DB_PATH.with_name("guestplayer.backup.sqlite3")
    backup_database(DB_PATH, target)
    record_event("system", "info", "database backup created")
    return {"status": "created"}


@app.middleware("http")
async def protect_admin_assets(request, call_next):
    if request.url.path.startswith("/admin"):
        try:
            await run_in_threadpool(authorize_panel_request, request)
        except HTTPException:
            return JSONResponse({"error": {"code": "forbidden", "message": "ingress required"}}, status_code=404)
    return await call_next(request)


class CollapseSlashes:
    """Home Assistant ingress can forward the panel as //admin/ (ingress_entry joined to a URL that
    already ends in "/"). Collapse repeated slashes before routing, so //admin/ and //api/... reach
    the same routes, and the asset check above, as their single-slash forms."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] in ("http", "websocket") and "//" in scope["path"]:
            path = re.sub(r"/{2,}", "/", scope["path"])
            scope = {**scope, "path": path, "raw_path": path.encode("latin-1", "replace")}
        await self.inner(scope, receive, send)


# Added last, so it runs first: before protect_admin_assets and before routing.
app.add_middleware(CollapseSlashes)

project_root = Path(__file__).resolve().parents[2]
admin_dist = Path(os.getenv("GUESTPLAYER_ADMIN_DIST", str(project_root / "apps" / "admin" / "dist")))
if not admin_dist.exists():
    admin_dist = Path("/app/frontend/admin")

app.include_router(admin_invitations_router)
if admin_dist.exists():
    app.mount("/admin", StaticFiles(directory=admin_dist, html=True), name="admin")
