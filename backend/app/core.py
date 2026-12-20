"""Shared by the guest and admin applications: database, migrations, events and error format.

Nothing here talks to Music Assistant; the admin application imports only this module,
the invitation services and the session helpers.
"""

from __future__ import annotations

import importlib
import os
import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

DB_PATH = Path(os.getenv("GUESTPLAYER_DB", "/data/guestplayer/guestplayer.sqlite3"))
if not DB_PATH.parent.exists():
    DB_PATH = Path(os.getenv("GUESTPLAYER_DB", ".data/guestplayer.sqlite3"))

MIGRATIONS = ("0001_initial_schema", "0002_indexes", "0003_admin_invitations",
              "0004_device_access_tokens", "0005_queue_privileges", "0006_ma_status",
              "0007_hash_invitation_tokens", "0008_remove_file_music_source",
              "0009_granular_privileges", "0010_device_summary", "0011_admin_ids_json",
              "0012_fast_invitation_preset", "0013_auto_cleaning", "0014_invitation_source_cleanup",
              "0015_invitation_limits_token_markers")


def now() -> str:
    return datetime.now(UTC).isoformat()


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=5000")
    return db


def run_migrations() -> None:
    """Bring the database schema up to date.

    Only one process may run this: start.sh calls it once before either application starts.
    The applications themselves only wait for the schema (wait_for_schema)."""
    with connect() as db:
        version = _schema_version(db)
        migrations = [
            (revision, importlib.import_module(f"backend.migrations.versions.{module_name}"))
            for revision, module_name in enumerate(MIGRATIONS, start=1) if revision > version
        ]
        for _, migration in migrations:
            if preflight := getattr(migration, "preflight", None):
                preflight(db)
        db.execute(
            "CREATE TABLE IF NOT EXISTS schema_version "
            "(id INTEGER PRIMARY KEY CHECK (id = 1), version INTEGER NOT NULL)"
        )
        for revision, migration in migrations:
            rebuild = getattr(migration, "rebuilds_foreign_key_parent", False)
            if rebuild:
                # SQLite only changes foreign-key enforcement outside a transaction.
                db.commit()
                db.execute("PRAGMA foreign_keys=OFF")
            try:
                previous_orphans = set()
                if rebuild:
                    db.execute("BEGIN IMMEDIATE")
                    previous_orphans = {tuple(row) for row in db.execute("PRAGMA foreign_key_check")}
                migration.upgrade(db)
                if rebuild and {tuple(row) for row in db.execute("PRAGMA foreign_key_check")} - previous_orphans:
                    raise sqlite3.IntegrityError("database migration introduced invalid foreign keys")
                db.execute(
                    "INSERT INTO schema_version(id, version) VALUES(1, ?) "
                    "ON CONFLICT(id) DO UPDATE SET version=excluded.version",
                    (revision,),
                )
                if rebuild:
                    db.commit()
            finally:
                if rebuild:
                    db.rollback()
                    db.execute("PRAGMA foreign_keys=ON")


def schema_version() -> int:
    with connect() as db:
        return _schema_version(db)


def _schema_version(db: sqlite3.Connection) -> int:
    exists = db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_version'").fetchone()
    row = db.execute("SELECT version FROM schema_version WHERE id=1").fetchone() if exists else None
    return row["version"] if row else 0


def wait_for_schema(timeout: float | None = None, interval: float = 0.2) -> None:
    """Block until the migrations run by start.sh have finished, or fail after the timeout."""
    if timeout is None:
        timeout = float(os.getenv("GUESTPLAYER_SCHEMA_WAIT_SECONDS", "30"))
    deadline = time.monotonic() + timeout
    while True:
        try:
            if schema_version() >= len(MIGRATIONS):
                return
        except sqlite3.OperationalError:
            pass  # the database is being migrated right now
        if time.monotonic() >= deadline:
            raise RuntimeError("database schema is not up to date: run the migrations first")
        time.sleep(interval)


def record_event(category: str, severity: str, message: str, details: str | None = None) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO events(category, severity, message, details, created_at) VALUES(?,?,?,?,?)",
            (category, severity, message, details, now()),
        )
        db.execute("DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY id DESC LIMIT 500)")


# Music Assistant connection status: written by the guest application (which owns the only
# connection), read by the admin application (which never connects).

def save_ma_status(status: str, last_synced_at: str | None) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO ma_status(id, status, last_synced_at, updated_at) VALUES(1,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET status=excluded.status, "
            "last_synced_at=excluded.last_synced_at, updated_at=excluded.updated_at",
            (status, last_synced_at, now()),
        )


def load_ma_status() -> dict[str, Any]:
    with connect() as db:
        row = db.execute("SELECT status, last_synced_at, updated_at FROM ma_status WHERE id=1").fetchone()
    if row is None:
        return {"status": "unknown", "last_synced_at": None, "updated_at": None}
    return dict(row)


def create_app(title: str, *, html_csp: str) -> FastAPI:
    """A FastAPI app with shared response defaults and without public API docs."""
    app = FastAPI(title=title, version="1", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def set_response_headers(
        request: Request, call_next: RequestResponseEndpoint,
    ) -> Response:
        response = await call_next(request)
        path = request.scope["path"]
        if path in {"/api/v1/session", "/api/v1/player", "/api/v1/admin"} or path.startswith(
            ("/api/v1/player/", "/api/v1/admin/", "/api/v1/dashboard/"),
        ):
            response.headers["Cache-Control"] = "private, no-store"
        if response.headers.get("content-type", "").partition(";")[0] == "text/html":
            policy = "default-src 'none'; frame-ancestors 'none'" if response.status_code >= 400 else html_csp
            response.headers.setdefault("Content-Security-Policy", policy)
        return response

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        detail = dict(exc.detail) if isinstance(exc.detail, dict) else {"message": str(exc.detail)}
        code = detail.pop("code", f"http_{exc.status_code}")
        message = detail.pop("message", str(exc.detail))
        body: dict[str, Any] = {"error": {"code": code, "message": message}}
        if detail:
            body["error"]["details"] = detail
        return JSONResponse(status_code=exc.status_code, content=body, headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "http_422",
                    "message": "request validation failed",
                    "details": [{"field": ".".join(str(part) for part in error["loc"]),
                                 "message": error["msg"]} for error in exc.errors()],
                }
            },
        )

    return app
