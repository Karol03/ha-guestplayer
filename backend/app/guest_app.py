"""Guest application: the public player, invitation redemption and the only Music Assistant link.

Served on the public port. It has no administrator routes and never serves the admin frontend.
The dashboard player routes are reachable only through Home Assistant ingress (see api/v1/dashboard.py).
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
from collections import Counter
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import FileResponse, Response

from app.api.errors import not_found_page
from app.api.origin import allowed_origins, is_same_site
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.invitation import router as invitation_router
from app.api.v1.player import router as player_router
from app.auth.session import COOKIE_NAME, identify, require_player
from app.core import create_app, save_ma_status, wait_for_schema
from app.services.ma_proxy import PLAYER_ACTIONS, InvalidParams, RateLimited, ma_proxy
from app.services.rate_limit import SlidingWindowLimiter


class Hub:
    def __init__(self) -> None:
        self.clients: dict[WebSocket, asyncio.Queue[dict[str, Any]]] = {}

    async def register(self, client: WebSocket) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=16)
        self.clients[client] = queue
        return queue

    def unregister(self, client: WebSocket) -> None:
        self.clients.pop(client, None)

    async def _drop(self, client: WebSocket) -> None:
        """Forget a client that cannot keep up; closing an already closed socket is not an error."""
        self.unregister(client)
        with contextlib.suppress(RuntimeError, ConnectionError, WebSocketDisconnect):
            await client.close(code=1013)

    async def enqueue(self, client: WebSocket, payload: dict[str, Any]) -> None:
        queue = self.clients.get(client)
        if queue is None:
            return
        try:
            queue.put_nowait(payload)
        except asyncio.QueueFull:
            await self._drop(client)

    def push_latest(self, client: WebSocket, payload: dict[str, Any]) -> None:
        """Queue a full-state payload; on overflow drop the stale backlog so the client resyncs."""
        queue = self.clients.get(client)
        if queue is None:
            return
        while queue.full():
            queue.get_nowait()
        queue.put_nowait(payload)

    async def send_loop(self, client: WebSocket, queue: asyncio.Queue[dict[str, Any]],
                        is_authorized: Callable[[], Awaitable[bool]] | None = None) -> None:
        try:
            while True:
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=2)
                except TimeoutError:
                    payload = None
                if is_authorized is not None and not await is_authorized():
                    self.unregister(client)
                    await client.close(code=4401)
                    return
                if payload is not None:
                    await client.send_json(payload)
        except (ConnectionError, RuntimeError, WebSocketDisconnect):
            self.unregister(client)


hub = Hub()
app = create_app(
    "GuestPlayer",
    html_csp=(
        "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
        "img-src 'self' data:; connect-src 'self'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
)
app.add_middleware(CORSMiddleware, allow_origins=allowed_origins(), allow_methods=["GET", "POST", "PUT"],
                   allow_headers=["content-type", "x-ingress-user", "x-ingress-source"])


async def _refresh_queue_markers() -> None:
    # Admin and guest run in separate processes, so deletions need not coincide with an MA event.
    while True:
        await asyncio.sleep(2)
        await ma_proxy.refresh_queue_markers()


@app.on_event("startup")
async def startup() -> None:
    await asyncio.to_thread(wait_for_schema)
    ma_proxy.on_health = lambda health: save_ma_status(health["status"], health["last_synced_at"])
    await ma_proxy.start()
    app.state.queue_marker_refresh = asyncio.create_task(_refresh_queue_markers())


@app.on_event("shutdown")
async def shutdown() -> None:
    task = app.state.queue_marker_refresh
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    await ma_proxy.stop()


def player_access(request: Request) -> dict[str, Any]:
    return require_player(request)


@app.get("/api/v1/session")
def session(device: Annotated[dict[str, Any], Depends(player_access)]) -> dict[str, Any]:
    return {"authenticated": True, "device_name": device["name"],
            "privileges": device["privileges"], "marker": device["marker"], "capabilities": ["player"]}


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# uvicorn rejects bigger frames before they are buffered (--ws-max-size in start.sh);
# this check also covers servers started without that option.
MAX_WS_MESSAGE_BYTES = 8192
MAX_WS_CONNECTIONS = 100
MAX_WS_CONNECTIONS_PER_IP = 20
MAX_WS_CONNECTIONS_PER_DEVICE = 3
MAX_WS_MESSAGES_PER_SECOND = 10
WS_SUBSCRIBE_TIMEOUT_SECONDS = 5


class SocketAdmissions:
    """Track pending and accepted sockets in the guest process's event loop."""

    def __init__(self) -> None:
        self._total = 0
        self._by_ip: Counter[str | None] = Counter()
        self._by_device: Counter[str] = Counter()

    def reserve(self, ip: str | None) -> bool:
        if self._total >= MAX_WS_CONNECTIONS or self._by_ip[ip] >= MAX_WS_CONNECTIONS_PER_IP:
            return False
        self._total += 1
        self._by_ip[ip] += 1
        return True

    def reserve_device(self, device_id: str) -> bool:
        if self._by_device[device_id] >= MAX_WS_CONNECTIONS_PER_DEVICE:
            return False
        self._by_device[device_id] += 1
        return True

    def release(self, ip: str | None, device_id: str | None) -> None:
        self._total -= 1
        self._by_ip[ip] -= 1
        if not self._by_ip[ip]:
            del self._by_ip[ip]
        if device_id is not None:
            self._by_device[device_id] -= 1
            if not self._by_device[device_id]:
                del self._by_device[device_id]


socket_admissions = SocketAdmissions()


class SocketSession:
    """The device behind one WebSocket.

    Token checks query SQLite, so they run in a worker thread and never block the event loop.
    The result is cached: Music Assistant fan-out reads it without touching the database, and it
    is refreshed on every client message and every two seconds by the send loop."""

    def __init__(self, websocket: WebSocket) -> None:
        self.token = websocket.cookies.get(COOKIE_NAME)
        self.device: dict[str, Any] | None = None

    async def refresh(self) -> bool:
        self.device = await asyncio.to_thread(identify, self.token)
        return self.device is not None


async def _handle_ws_action(websocket: WebSocket, session: SocketSession,
                            message: dict[str, Any]) -> None:
    request_id = message.get("id")
    action, params = message.get("action"), message.get("params", {})
    if (not isinstance(action, str) or action not in PLAYER_ACTIONS or not isinstance(params, dict)
            or not isinstance(request_id, str | int | type(None))):
        result = {"applied": False, "status": "error", "message": "malformed action"}
    else:
        try:
            outcome = await ma_proxy.perform(session.device, action, params)
            result = outcome.as_dict()
        except InvalidParams as exc:
            result = {"applied": False, "status": "error", "message": str(exc)}
        except RateLimited:
            result = {"applied": False, "status": "rate_limited", "message": "too many requests"}
    await hub.enqueue(websocket, {"type": "result", "id": request_id, **result})


@app.websocket("/api/v1/playback/ws")
async def playback_socket(websocket: WebSocket) -> None:
    if not is_same_site(websocket):
        await websocket.close(code=4403)
        return
    client = websocket.client
    ip = client.host if client else None
    if not socket_admissions.reserve(ip):
        await websocket.close(code=1013)
        return
    device_id = None
    try:
        session = SocketSession(websocket)
        if not await session.refresh() or session.device is None:
            await websocket.close(code=4401)
            return
        authenticated_id = session.device["device_id"]
        if not socket_admissions.reserve_device(authenticated_id):
            await websocket.close(code=1013)
            return
        device_id = authenticated_id
        await websocket.accept()
        await _serve_playback_socket(websocket, session, device_id)
    except WebSocketDisconnect:
        pass
    finally:
        socket_admissions.release(ip, device_id)


async def _serve_playback_socket(websocket: WebSocket, session: SocketSession, device_id: str) -> None:
    limiter = SlidingWindowLimiter(MAX_WS_MESSAGES_PER_SECOND, 1)

    async def receive() -> dict[str, Any] | None:
        event = await websocket.receive()
        if event["type"] == "websocket.disconnect":
            raise WebSocketDisconnect(event["code"])
        limiter.check(device_id)
        raw = event.get("text")
        if raw is None or len(raw.encode("utf-8")) > MAX_WS_MESSAGE_BYTES:
            return None
        try:
            message = json.loads(raw)
        except ValueError:
            return None
        return message if isinstance(message, dict) else None

    try:
        try:
            async with asyncio.timeout(WS_SUBSCRIBE_TIMEOUT_SECONDS):
                message = await receive()
        except TimeoutError:
            await websocket.close(code=1008, reason="subscription timeout")
            return
        if message is None or message.get("type") != "subscribe":
            await websocket.close(code=4000)
            return
        if not await session.refresh():
            await websocket.close(code=4401)
            return

        queue = await hub.register(websocket)
        try:
            subscriber = ma_proxy.subscribe(lambda payload: hub.push_latest(websocket, payload),
                                            lambda: session.device)
            sender_task = asyncio.create_task(hub.send_loop(websocket, queue, session.refresh))
            try:
                ma_proxy.snapshot_for(subscriber)
                while True:
                    message = await receive()
                    if not await session.refresh():
                        await websocket.close(code=4401)
                        return
                    if message is None:
                        await websocket.close(code=4000)
                        return
                    if message.get("type") == "subscribe":
                        ma_proxy.snapshot_for(subscriber)
                    elif message.get("type") == "action":
                        await _handle_ws_action(websocket, session, message)
            finally:
                ma_proxy.unsubscribe(subscriber)
                sender_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await sender_task
        finally:
            hub.unregister(websocket)
    except RateLimited:
        await websocket.close(code=1008, reason="too many messages")


project_root = Path(__file__).resolve().parents[2]
player_dist = Path(os.getenv("GUESTPLAYER_PLAYER_DIST", str(project_root / "apps" / "player" / "dist")))
if not player_dist.exists():
    player_dist = Path("/app/frontend/player")

app.include_router(invitation_router)
app.include_router(player_router)
app.include_router(dashboard_router)


@app.get("/{asset_path:path}", include_in_schema=False)
def player_site(asset_path: str, request: Request) -> Response:
    if identify(request.cookies.get(COOKIE_NAME)) is None or not player_dist.exists():
        return not_found_page()
    root = player_dist.resolve()
    target = (root / asset_path).resolve()
    if target.is_dir():
        target = target / "index.html"
    if not target.is_relative_to(root) or not target.is_file():
        return not_found_page()
    return FileResponse(target, headers={"Cache-Control": "no-store"})
