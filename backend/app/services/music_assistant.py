"""Music Assistant WebSocket client: auth, request/response matching, events and reconnect."""

from __future__ import annotations

import asyncio
import contextlib
import itertools
import json
import logging
import os
import random
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit, urlunsplit

logger = logging.getLogger("guestplayer.music_assistant")

# Every MA command name lives here so a server version change is a one-place fix.
MA_COMMANDS = {
    "auth": "auth",
    "players": "players/all",
    "queue": "player_queues/get",
    "queue_items": "player_queues/items",
    "play": "player_queues/play",
    "pause": "player_queues/pause",
    "stop": "player_queues/stop",
    "next": "player_queues/next",
    "previous": "player_queues/previous",
    "seek": "player_queues/seek",
    "play_media": "player_queues/play_media",
    "delete_item": "player_queues/delete_item",
    "clear": "player_queues/clear",
    "move_item": "player_queues/move_item",
    "set_volume": "players/cmd/volume_set",
    "mute": "players/cmd/volume_mute",
    "group_volume": "players/cmd/group_volume",
    "group_mute": "players/cmd/group_volume_mute",
    "search": "music/search",
    "album_tracks": "music/albums/album_tracks",
    "playlist_tracks": "music/playlists/playlist_tracks",
}

STATUS_UNCONFIGURED = "unconfigured"
STATUS_CONNECTING = "connecting"
STATUS_CONNECTED = "connected"
STATUS_UNAVAILABLE = "unavailable"
STATUS_AUTH_FAILED = "auth_failed"

AUTH_SCHEMA_VERSION = 28
INITIAL_DELAY = 1.0
MAX_DELAY = 30.0
AUTH_FAILED_DELAY = 60.0
EVENT_BUFFER_SIZE = 256
QUEUE_STATE_EVENTS = frozenset({"queue_updated", "queue_time_updated", "queue_items_updated"})


class MusicAssistantError(Exception):
    """MA rejected a command or did not answer."""


class MusicAssistantUnavailable(MusicAssistantError):
    """There is no live, authenticated connection."""


class MusicAssistantCommandRejected(MusicAssistantError):
    """MA returned a terminal error response."""


class MusicAssistantPartialResult(MusicAssistantError):
    """The response is a stream, not a complete result."""


def normalize_ws_url(raw: str) -> str | None:
    parts = urlsplit(raw.strip())
    scheme = {"http": "ws", "ws": "ws", "https": "wss", "wss": "wss"}.get(parts.scheme)
    if scheme is None or not parts.netloc:
        return None
    path = parts.path.rstrip("/")
    if not path.endswith("/ws"):
        path = f"{path}/ws"
    return urlunsplit((scheme, parts.netloc, path, "", ""))


@dataclass(frozen=True)
class MusicAssistantOptions:
    url: str | None
    token: str = field(default="", repr=False)
    player_id: str | None = None

    @classmethod
    def from_env(cls) -> MusicAssistantOptions:
        raw_url = os.getenv("GUESTPLAYER_MA_URL", "").strip()
        token = os.getenv("GUESTPLAYER_MA_TOKEN", "").strip()
        player_id = os.getenv("GUESTPLAYER_MA_PLAYER_ID", "").strip() or None
        return cls(normalize_ws_url(raw_url) if raw_url else None, token, player_id)

    @property
    def configured(self) -> bool:
        return bool(self.url and self.token)

    def __repr__(self) -> str:
        return f"MusicAssistantOptions(url={self.url!r}, token=<hidden>, player_id={self.player_id!r})"


def _default_connector(url: str):
    import websockets

    # Frame-level debug logging would include the auth token, so keep this logger at WARNING.
    wire_logger = logging.getLogger("guestplayer.music_assistant.wire")
    wire_logger.setLevel(logging.WARNING)
    return websockets.connect(url, max_size=8 * 1024 * 1024, ping_interval=20, open_timeout=10,
                              logger=wire_logger)


class MusicAssistantClient:
    def __init__(
        self,
        options: MusicAssistantOptions,
        connector: Callable[[str], Any] = _default_connector,
        initial_delay: float | None = None,
        max_delay: float | None = None,
        auth_failed_delay: float | None = None,
        request_timeout: float = 10.0,
    ) -> None:
        self.options = options
        self._connector = connector
        self._initial_delay = INITIAL_DELAY if initial_delay is None else initial_delay
        self._max_delay = MAX_DELAY if max_delay is None else max_delay
        self._auth_failed_delay = AUTH_FAILED_DELAY if auth_failed_delay is None else auth_failed_delay
        self._request_timeout = request_timeout
        self.status = STATUS_UNCONFIGURED if not options.configured else STATUS_CONNECTING
        self.last_synced_at: str | None = None
        self.retry_delay: float = 0.0
        self.on_event: Callable[[dict[str, Any]], Awaitable[None]] | None = None
        self.on_status: Callable[[str], Awaitable[None]] | None = None
        self.on_ready: Callable[[], Awaitable[None]] | None = None
        self.on_resync: Callable[[], Awaitable[None]] | None = None
        self._ws: Any = None
        self._pending: dict[str, asyncio.Future] = {}
        self._ids = itertools.count(1)
        self._task: asyncio.Task | None = None
        self._server_info = asyncio.Event()
        self._events: OrderedDict[tuple, dict[str, Any]] = OrderedDict()
        self._events_ready = asyncio.Event()
        self._event_epoch = 0
        self._resync_needed = False
        self._server_schema: int | None = None

    async def start(self) -> None:
        if not self.options.configured or self._task is not None:
            return
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task

    async def request(self, command: str, args: dict[str, Any] | None = None,
                      timeout: float | None = None) -> Any:
        ws = self._ws
        if ws is None or self.status != STATUS_CONNECTED and command != MA_COMMANDS["auth"]:
            raise MusicAssistantUnavailable("music assistant is not connected")
        return await self._request(ws, command, args, timeout)

    async def _request(self, ws: Any, command: str, args: dict[str, Any] | None,
                       timeout: float | None) -> Any:
        message_id = str(next(self._ids))
        future: asyncio.Future = asyncio.get_running_loop().create_future()
        self._pending[message_id] = future
        try:
            await ws.send(json.dumps({"message_id": message_id, "command": command, "args": args or {}}))
            return await asyncio.wait_for(future, timeout or self._request_timeout)
        except TimeoutError as exc:
            raise MusicAssistantError("music assistant did not answer in time") from exc
        except OSError as exc:
            raise MusicAssistantUnavailable("music assistant connection lost") from exc
        finally:
            self._pending.pop(message_id, None)

    async def _set_status(self, status: str) -> None:
        if status == self.status:
            return
        logger.info("music assistant status: %s -> %s", self.status, status)
        self.status = status
        if self.on_status:
            await self.on_status(status)

    async def _run(self) -> None:
        delay = self._initial_delay
        while True:
            await self._set_status(STATUS_CONNECTING)
            slow = False
            try:
                await self._session()
                delay = self._initial_delay
            except asyncio.CancelledError:
                raise
            except MusicAssistantError as exc:
                if isinstance(exc, _AuthFailed):
                    slow = True
                    await self._set_status(STATUS_AUTH_FAILED)
                    logger.warning("music assistant rejected the configured token")
                else:
                    logger.warning("music assistant session failed: %s", type(exc).__name__)
            except Exception as exc:  # noqa: BLE001 - any failure means reconnect
                logger.warning("music assistant connection error: %s", type(exc).__name__)
            finally:
                self._ws = None
                self._fail_pending()
            if not slow:
                await self._set_status(STATUS_UNAVAILABLE)
            wait = self._auth_failed_delay if slow else delay
            self.retry_delay = wait
            if not slow:
                delay = min(delay * 2, self._max_delay)
            await asyncio.sleep(wait + wait * random.uniform(0, 0.25))

    async def _session(self) -> None:
        self._server_info = asyncio.Event()
        self._events.clear()
        self._events_ready = asyncio.Event()
        self._event_epoch = 0
        self._resync_needed = False
        self._server_schema = None
        async with self._connector(self.options.url) as ws:
            reader = asyncio.create_task(self._read(ws))
            dispatcher = None
            try:
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._server_info.wait(), 5)
                if self._server_schema is None or self._server_schema >= AUTH_SCHEMA_VERSION:
                    try:
                        await self._request(ws, MA_COMMANDS["auth"], {"token": self.options.token}, None)
                    except MusicAssistantCommandRejected as exc:
                        raise _AuthFailed("authentication rejected") from exc
                self._ws = ws
                self.last_synced_at = datetime.now(UTC).isoformat()
                await self._set_status(STATUS_CONNECTED)
                if self.on_ready:
                    await self.on_ready()
                dispatcher = asyncio.create_task(self._dispatch_events())
                self.retry_delay = 0.0
                await reader
            finally:
                if dispatcher:
                    dispatcher.cancel()
                reader.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await reader
                if dispatcher:
                    with contextlib.suppress(asyncio.CancelledError, Exception):
                        await dispatcher

    async def _read(self, ws: Any) -> None:
        async for raw in ws:
            try:
                message = json.loads(raw)
            except (TypeError, ValueError):
                continue
            if not isinstance(message, dict):
                continue
            message_id = message.get("message_id")
            if message_id is not None:
                future = self._pending.get(str(message_id))
                if future and not future.done():
                    if "error_code" in message:
                        future.set_exception(
                            MusicAssistantCommandRejected(str(message.get("details", "command failed"))))
                    elif message.get("partial") is True:
                        future.set_exception(MusicAssistantPartialResult("incomplete music assistant result"))
                    else:
                        future.set_result(message.get("result"))
            elif "event" in message:
                self._buffer_event(message)
            elif "server_version" in message:
                schema = message.get("schema_version")
                self._server_schema = schema if isinstance(schema, int) else None
                self._server_info.set()

    def _buffer_event(self, message: dict[str, Any]) -> None:
        if self._resync_needed:
            return
        event, object_id, data = message.get("event"), message.get("object_id"), message.get("data")
        if event == "queue_updated":
            object_id = data.get("queue_id") if isinstance(data, dict) else None
        elif event == "queue_time_updated" and not isinstance(data, int | float):
            object_id = None

        # Queue snapshots can supersede each other, but not across player lifecycle events.
        if isinstance(event, str) and event in QUEUE_STATE_EVENTS and isinstance(object_id, str):
            key = (self._event_epoch, event, object_id)
        elif event == "player_updated" and isinstance(data, dict) and isinstance(data.get("player_id"), str):
            player_key = (event, data["player_id"], bool(data.get("available", True)))
            key = (self._event_epoch, *player_key)
            if self._events and next(reversed(self._events)) == key:
                self._events[key] = message
                return
            self._event_epoch += 1
            key = (self._event_epoch, *player_key)
        else:
            self._event_epoch += 1
            key = (self._event_epoch,)

        self._events.pop(key, None)
        if len(self._events) == EVENT_BUFFER_SIZE:
            self._events.clear()
            self._resync_needed = True
        else:
            self._events[key] = message
        self._events_ready.set()

    async def _dispatch_events(self) -> None:
        # Handlers may issue requests, so they must not run on the reader task that resolves replies.
        while True:
            if self._resync_needed:
                # Buffer new events during the snapshot; another overflow schedules a new snapshot.
                self._resync_needed = False
                resync = self.on_resync or self.on_ready
                if resync:
                    try:
                        await resync()
                    except Exception as exc:  # noqa: BLE001 - retry without blocking the reader
                        logger.warning("music assistant event resync failed: %s", type(exc).__name__)
                        self._events.clear()
                        self._resync_needed = True
                        await asyncio.sleep(self._initial_delay)
                continue
            if not self._events:
                self._events_ready.clear()
                await self._events_ready.wait()
                continue
            _, message = self._events.popitem(last=False)
            if self.on_event:
                try:
                    await self.on_event(message)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:  # noqa: BLE001 - a failing handler must not stop the stream
                    logger.warning("music assistant event handling failed: %s", type(exc).__name__)

    def _fail_pending(self) -> None:
        for future in self._pending.values():
            if not future.done():
                future.set_exception(MusicAssistantUnavailable("music assistant connection lost"))
        self._pending.clear()


class _AuthFailed(MusicAssistantError):
    pass
