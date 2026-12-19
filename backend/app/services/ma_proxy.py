"""Authorized actions, state cache and per-client fan-out between player apps and Music Assistant."""

from __future__ import annotations

import asyncio
import logging
import math
import re
import secrets
import sqlite3
import time
from collections import Counter, OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.auth.session import has_privilege
from app.services.access_tokens import retained_device_markers
from app.services.music_assistant import (
    MA_COMMANDS,
    STATUS_CONNECTED,
    STATUS_UNCONFIGURED,
    MusicAssistantClient,
    MusicAssistantCommandRejected,
    MusicAssistantError,
    MusicAssistantOptions,
    MusicAssistantPartialResult,
    MusicAssistantUnavailable,
)
from app.services.rate_limit import RateLimited, SlidingWindowLimiter
from app.services.search_artwork import ArtworkOffers, thumbnail_id

logger = logging.getLogger("guestplayer.ma_proxy")

ACTION_PRIVILEGES = {
    "play": "playback_control", "pause": "playback_control", "stop": "playback_control",
    "mute": "playback_control",
    "next": "track_navigation", "previous": "track_navigation",
    "seek": "seek", "set_volume": "volume",
    "add_to_queue": "queue_add",
    "move_item": "queue_edit", "remove_item": "queue_clear", "clear_queue": "queue_clear",
}
PLAYER_ACTIONS = tuple(ACTION_PRIVILEGES)
MAX_SEEK_SECONDS = 12 * 60 * 60
MAX_QUEUE_INDEX = 10_000
QUEUE_LIMIT = 200
MAX_PENDING_QUEUE_ITEMS = 100
MAX_ITEMS_PER_ADD = 20
MAX_PENDING_DEVICE_ITEMS = 40
SEARCH_LIMIT = 10
_ARTWORK_SOURCES = {
    "spotify": "spotify", "ytmusic": "youtube", "apple_music": "apple_music",
    "tidal": "tidal", "filesystem_local": "local_library",
}
# Per device: Music Assistant searches hit external providers, so they are limited harder.
SEARCHES_PER_MINUTE = 20
ACTIONS_PER_MINUTE = 60
# After an action a device's next actions are ignored for this long. The player app waits 1 s,
# so a little network jitter between two of its requests is never mistaken for a burst.
ACTION_COOLDOWN_SECONDS = 0.75
# add_to_queue accepts only result IDs recently offered to the same device.
OFFERED_TTL_SECONDS = 3600.0
OFFERED_PER_DEVICE = 300


class InvalidParams(ValueError):
    pass


# Guests may only queue media items from the library or a music provider (the URIs search returns),
# never raw stream URLs or local paths that Music Assistant would also happily play.
_MEDIA_URI = re.compile(
    r"^(?P<provider>[a-z0-9_]+(?:--[A-Za-z0-9_]+)?)://"
    r"(?P<media_type>track|album|playlist|artist|radio|audiobook|podcast|podcast_episode)/(?P<item_id>\S+)$")
# "builtin" and "url" items carry a raw URL or local path as their item id.
_BLOCKED_PROVIDERS = {"http", "https", "file", "ftp", "rtsp", "rtmp", "data", "builtin", "url"}


def is_library_uri(uri: str, *, media_type: str | None = None) -> bool:
    match = _MEDIA_URI.fullmatch(uri)
    return (match is not None
            and match["provider"].split("--")[0] not in _BLOCKED_PROVIDERS
            and (media_type is None or match["media_type"] == media_type))


@dataclass(frozen=True)
class ActionResult:
    applied: bool
    status: str = "ok"
    message: str | None = None

    def as_dict(self) -> dict[str, Any]:
        body: dict[str, Any] = {"applied": self.applied, "status": self.status}
        if self.message:
            body["message"] = self.message
        return body


NOOP = ActionResult(False, "ok")
COOLING_DOWN = ActionResult(False, "rate_limited", "wait a moment before the next action")
ADD_LIMIT = ActionResult(False, "queue_add_limit", "too many tracks in one add")
QUEUE_FULL = ActionResult(False, "queue_full", "the queue has no room for these tracks")
DEVICE_QUEUE_LIMIT = ActionResult(False, "device_queue_limit", "this device has too many tracks waiting")
MEDIA_UNAVAILABLE = ActionResult(False, "queue_media_unavailable", "could not verify the tracks to add")


@dataclass
class QueueAdmission:
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    owners: dict[str, str] = field(default_factory=dict)
    uncertain: dict[str, int] = field(default_factory=dict)
    completed: tuple[str, set[str]] | None = None

    def reconcile(self, pending: set[str], *, empty: bool) -> None:
        if empty:
            self.owners.clear()
        if self.completed is not None:
            device_id, before = self.completed
            # MA does not return the new IDs. Charge every new pending ID rather than
            # risk undercounting when another MA client also changes the queue.
            for item_id in pending - before:
                self.owners.setdefault(item_id, device_id)
            self.completed = None


@dataclass(frozen=True)
class PendingQueue:
    state: dict[str, Any]
    items: dict[str, dict[str, Any]]
    confirmed: bool = True

    @property
    def empty(self) -> bool:
        return self.state["items"] == 0

    def matched_add(self, after: PendingQueue, media: list[str]) -> set[str]:
        # A backwards seek can bring old tracks into the pending window.
        if not self.confirmed or _queue_items_key(self.state)[0] > _queue_items_key(after.state)[0]:
            return set()
        requested = Counter(media)
        candidates = {}
        for item_id in after.items.keys() - self.items.keys():
            item = after.items[item_id]
            media_item = item.get("media_item")
            uri = media_item.get("uri") if isinstance(media_item, dict) else None
            if uri is None:
                uri = item.get("uri")
            if not isinstance(uri, str) or not is_library_uri(uri):
                return set()
            if uri in requested:
                candidates[item_id] = uri
        return set(candidates) if Counter(candidates.values()) == requested else set()


@dataclass
class QueueAttribution:
    queue_id: str | None = None
    devices: dict[str, str] = field(default_factory=dict)


def validate_params(action: str, params: dict[str, Any]) -> dict[str, Any]:
    """Return normalized params or raise InvalidParams."""
    if action not in ACTION_PRIVILEGES:
        raise InvalidParams("unknown action")

    def number(key: str, low: float, high: float | None = None) -> float:
        value = params.get(key)
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise InvalidParams(f"{key} must be a number")
        if value < low or (high is not None and value > high):
            raise InvalidParams(f"{key} is out of range")
        try:
            normalized = float(value)
        except OverflowError as exc:
            raise InvalidParams(f"{key} is out of range") from exc
        if not math.isfinite(normalized):
            raise InvalidParams(f"{key} must be finite")
        return normalized

    def text(key: str, limit: int = 512) -> str:
        value = params.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise InvalidParams(f"{key} must be a non-empty string")
        return value

    if action == "seek":
        return {"position_seconds": number("position_seconds", 0, MAX_SEEK_SECONDS)}
    if action == "set_volume":
        volume = number("volume", 1, 70)
        if not volume.is_integer():
            raise InvalidParams("volume must be a whole number")
        return {"volume": int(volume)}
    if action == "mute":
        muted = params.get("muted", True)
        if not isinstance(muted, bool):
            raise InvalidParams("muted must be a boolean")
        return {"muted": muted}
    if action == "add_to_queue":
        mode = params.get("mode", "end")
        if mode not in ("next", "end"):
            raise InvalidParams("mode must be next or end")
        result_id = text("result_id", 32)
        if not re.fullmatch(r"[A-Za-z0-9_-]{32}", result_id):
            raise InvalidParams("invalid search result identifier")
        return {"result_id": result_id, "mode": mode}
    if action == "remove_item":
        return {"queue_item_id": text("queue_item_id")}
    if action == "move_item":
        return {"queue_item_id": text("queue_item_id"), "new_position": int(number("new_position", 0, MAX_QUEUE_INDEX))}
    return {}


def _artwork_source(item: dict[str, Any]) -> str | None:
    provider = item.get("provider")
    if provider is not None and not isinstance(provider, str):
        return None
    if isinstance(provider, str) and provider in _ARTWORK_SOURCES:
        return _ARTWORK_SOURCES[provider]

    mappings = item.get("provider_mappings")
    if not isinstance(mappings, list):
        return None
    # A library record can refer to streaming media, not just local files.
    by_instance = bool(provider and provider != "library")
    domains = set()
    for mapping in mappings:
        if not isinstance(mapping, dict):
            continue
        domain, instance = mapping.get("provider_domain"), mapping.get("provider_instance")
        if (isinstance(domain, str) and domain and isinstance(instance, str) and instance
                and (not by_instance or instance == provider)):
            domains.add(domain)
    if len(domains) == 1:
        return _ARTWORK_SOURCES.get(domains.pop())
    return None


def _artist(item: dict[str, Any]) -> str | None:
    media = item.get("media_item") if isinstance(item.get("media_item"), dict) else item
    artists = media.get("artists")
    if isinstance(artists, list) and artists:
        names = [a.get("name") for a in artists if isinstance(a, dict) and a.get("name")]
        return ", ".join(names) or None
    return media.get("artist") if isinstance(media.get("artist"), str) else None


def _album(item: dict[str, Any]) -> str | None:
    media = item.get("media_item") if isinstance(item.get("media_item"), dict) else item
    album = media.get("album")
    return album.get("name") if isinstance(album, dict) else None


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def _is_group(player: dict[str, Any]) -> bool:
    """A group player or a sync leader: its audible volume is the group volume."""
    return player.get("type") == "group" or len(player.get("group_members") or []) > 1


def player_volume(player: dict[str, Any]) -> tuple[int | None, bool]:
    """Volume (None when Music Assistant reports none) and mute state the guest should see."""
    volume = _number(player.get("volume_level"))
    muted = player.get("volume_muted")
    if _is_group(player):
        group_volume = _number(player.get("group_volume"))
        # Music Assistant reports a missing group volume as 0, so 0 never hides the player's own level.
        if group_volume is not None and (volume is None or group_volume > 0):
            volume = group_volume
        if muted is None:
            muted = player.get("group_volume_muted")
    return (None if volume is None else round(volume)), bool(muted)


def map_queue_item(item: dict[str, Any], position: int) -> dict[str, Any]:
    return {
        "queue_item_id": str(item.get("queue_item_id", "")),
        "position": position,
        "title": item.get("name") or (item.get("media_item") or {}).get("name"),
        "artist": _artist(item),
        "album": _album(item),
        "duration": item.get("duration"),
    }


def _queue_items_key(state: dict[str, Any]) -> tuple[int, Any]:
    index = state.get("current_index")
    offset = max(index + 1, 0) if type(index) is int else 0
    return offset, state.get("items_last_updated")


class Subscriber:
    def __init__(self, sink: Callable[[dict[str, Any]], None],
                 get_device: Callable[[], dict[str, Any] | None]) -> None:
        self.sink = sink
        self.get_device = get_device


class MusicAssistantProxy:
    def __init__(self) -> None:
        self.client = MusicAssistantClient(MusicAssistantOptions(None, ""))
        self.player: dict[str, Any] | None = None
        self.queue_state: dict[str, Any] = {}
        self.queue_items: list[dict[str, Any]] = []
        self._cached_items_key = _queue_items_key(self.queue_state)
        self._queue_admissions: dict[str, QueueAdmission] = {}
        self._queue_attribution = QueueAttribution()
        self.position_at: float = 0.0
        self.subscribers: list[Subscriber] = []
        # device id -> {uri: monotonic time search returned it}
        self._offered: dict[str, OrderedDict[str, tuple[float, str]]] = {}
        self._artwork_offers = ArtworkOffers()
        self.search_limiter = SlidingWindowLimiter(SEARCHES_PER_MINUTE, 60.0)
        self.action_limiter = SlidingWindowLimiter(ACTIONS_PER_MINUTE, 60.0)
        # device id -> monotonic time of its last accepted action
        self._last_action: dict[str, float] = {}
        # Called with health() whenever the connection status changes, so another process
        # (the admin app) can show it without connecting to Music Assistant itself.
        self.on_health: Callable[[dict[str, Any]], None] | None = None

    # lifecycle
    async def start(self, options: MusicAssistantOptions | None = None,
                    client: MusicAssistantClient | None = None) -> None:
        await self.stop()
        self._queue_admissions.clear()
        self.client = client or MusicAssistantClient(options or MusicAssistantOptions.from_env())
        self.client.on_event = self._on_event
        self.client.on_status = self._on_status
        self.client.on_ready = self._resync
        self.client.on_resync = self._resync_after_overflow
        self._reset_state()
        self._report_health()
        await self.client.start()

    async def stop(self) -> None:
        await self.client.stop()
        self._artwork_offers.clear()
        self._reset_state()

    def _reset_state(self) -> None:
        self.player = None
        self._queue_attribution = QueueAttribution()
        self._set_queue({}, [])

    @property
    def status(self) -> str:
        return self.client.status

    def health(self) -> dict[str, Any]:
        return {"status": self.status, "last_synced_at": self.client.last_synced_at}

    def _report_health(self) -> None:
        if self.on_health is None:
            return
        try:
            self.on_health(self.health())
        except Exception as exc:  # noqa: BLE001 - status reporting must never break playback
            logger.warning("failed to report music assistant status: %s", type(exc).__name__)

    def _preferred_player_id(self) -> str | None:
        options = getattr(self.client, "options", None)
        return getattr(options, "player_id", None)

    def _accepts_player(self, data: dict[str, Any]) -> bool:
        preferred = self._preferred_player_id()
        return not preferred or data.get("player_id") == preferred

    def _select_player(self, player: dict[str, Any] | None) -> None:
        queue_id = player["player_id"] if player else None
        if queue_id != self._queue_attribution.queue_id:
            self._queue_attribution = QueueAttribution(queue_id)
        self.player = player

    # state sync
    async def _resync_after_overflow(self) -> None:
        await self._resync(require_full_queue=True)

    async def _resync(self, *, require_full_queue: bool = False) -> None:
        players = await self.client.request(MA_COMMANDS["players"])
        available = [p for p in players or [] if isinstance(p, dict) and p.get("available", True)]
        preferred = self._preferred_player_id()
        matching = [p for p in available if p.get("player_id") == preferred] if preferred else available
        if not preferred or not matching:
            # Shown in the add-on log, so the administrator can copy an id into ma_player_id.
            listing = ", ".join(f"{p.get('display_name') or p.get('name')!r} = {p.get('player_id')}"
                                for p in available) or "none"
            reason = "ma_player_id is not set" if not preferred else "ma_player_id matches no available player"
            logger.warning("%s; available Music Assistant players: %s", reason, listing)
        player = matching[0] if matching else None
        if player is not None:
            # Shown in the add-on log: explains a volume or mute control the guest cannot use.
            logger.info(
                "using player %s (type=%s, volume_control=%s, mute_control=%s, volume_level=%s, "
                "volume_muted=%s, group_volume=%s, group_members=%d)",
                player.get("player_id"), player.get("type"), player.get("volume_control"),
                player.get("mute_control"), player.get("volume_level"), player.get("volume_muted"),
                player.get("group_volume"), len(player.get("group_members") or []))
        if require_full_queue:
            queue_state, queue_items = await self._read_queue(player)
            self._select_player(player)
            self._set_queue(queue_state, queue_items)
            self.position_at = time.time()
        else:
            self._select_player(player)
            await self._refresh_queue()
        await self._publish()
        self._report_health()

    async def _read_queue(self, player: dict[str, Any] | None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        if player is None:
            return {}, []
        queue_id = player["player_id"]
        state = await self.client.request(MA_COMMANDS["queue"], {"queue_id": queue_id}) or {}
        return state, await self._read_queue_items(queue_id, state)

    async def _read_queue_items(self, queue_id: str, state: dict[str, Any]) -> list[dict[str, Any]]:
        offset, _ = _queue_items_key(state)
        items = await self.client.request(
            MA_COMMANDS["queue_items"], {"queue_id": queue_id, "limit": QUEUE_LIMIT, "offset": offset})
        return [i for i in items or [] if isinstance(i, dict)]

    def _set_queue(self, state: dict[str, Any], items: list[dict[str, Any]]) -> None:
        self.queue_state, self.queue_items = state, items
        self._cached_items_key = _queue_items_key(state)
        queue_id = state.get("queue_id")
        if queue_id != self._queue_attribution.queue_id:
            self._queue_attribution = QueueAttribution(queue_id)
        elif self._queue_attribution.devices:
            visible_ids = {item_id for item in items if isinstance(item_id := item.get("queue_item_id"), str)}
            self._queue_attribution.devices = {
                item_id: device_id for item_id, device_id in self._queue_attribution.devices.items()
                if item_id in visible_ids
            }

    async def _refresh_queue(self) -> None:
        try:
            state, items = await self._read_queue(self.player)
        except MusicAssistantError:
            return
        self._set_queue(state, items)
        if self.player:
            self.position_at = time.time()

    async def _update_queue(self, state: dict[str, Any], *, items_changed: bool = False) -> None:
        key = _queue_items_key(state)
        if items_changed or key != self._cached_items_key:
            try:
                items = await self._read_queue_items(state["queue_id"], state)
            except MusicAssistantError:
                pass
            else:
                self._set_queue(state, items)
        self.queue_state = state
        self.position_at = time.time()

    async def _on_event(self, message: dict[str, Any]) -> None:
        event, data, object_id = message.get("event"), message.get("data"), message.get("object_id")
        if event in ("player_updated", "player_added") and isinstance(data, dict):
            if self.player is None:
                if data.get("available", True) and self._accepts_player(data):
                    self._select_player(data)
                    await self._refresh_queue()
            elif data.get("player_id") == self.player.get("player_id"):
                if data.get("available", True):
                    self.player = data
                else:
                    self._reset_state()
            await self._publish()
        elif event == "player_removed" and self.player and object_id == self.player.get("player_id"):
            self._reset_state()
            await self._publish()
        elif event == "queue_updated" and isinstance(data, dict):
            if self.player and data.get("queue_id") == self.player.get("player_id"):
                await self._update_queue(data)
                await self._publish()
        elif event in ("queue_items_updated", "queue_added") and self.player \
                and object_id == self.player.get("player_id"):
            if isinstance(data, dict) and data.get("queue_id") == object_id:
                await self._update_queue(data, items_changed=True)
            else:
                await self._refresh_queue()
            await self._publish()
        elif event == "queue_time_updated" and self.player and object_id == self.player.get("player_id") \
                and isinstance(data, int | float):
            self.position_at = time.time()
            self.queue_state["elapsed_time"] = data
            self.queue_state["elapsed_time_last_updated"] = self.position_at
            await self._publish()

    async def _on_status(self, status: str) -> None:
        self._report_health()
        if status != STATUS_CONNECTED:
            self._reset_state()
        for subscriber in list(self.subscribers):
            subscriber.sink({"type": "connection", "status": status})
        await self._publish()

    # views
    def _elapsed(self, duration: Any) -> float:
        """Playback position now: Music Assistant only reports it on track changes and seeks."""
        state = self.queue_state
        elapsed = _number(state.get("elapsed_time")) or 0.0
        player = self.player or {}
        playback = state.get("state") or player.get("playback_state") or player.get("state")
        if playback == "playing":
            now = time.time()
            stamp = _number(state.get("elapsed_time_last_updated"))
            if stamp is None or stamp > now:
                stamp = self.position_at or now
            speed = _number(state.get("playback_speed")) or 1.0
            elapsed += max(0.0, now - stamp) * max(speed, 0.0)
        limit = _number(duration)
        if limit is not None and limit > 0:
            elapsed = min(elapsed, limit)
        return round(max(elapsed, 0.0), 1)

    def _track(self) -> dict[str, Any] | None:
        current = self.queue_state.get("current_item")
        if not isinstance(current, dict):
            return None
        return {
            "title": current.get("name") or (current.get("media_item") or {}).get("name"),
            "artist": _artist(current), "album": _album(current),
            "duration": current.get("duration"),
            "position_seconds": self._elapsed(current.get("duration")),
            "position_at": time.time(),
        }

    def _player_view(self) -> dict[str, Any] | None:
        if not self.player:
            return None
        volume, muted = player_volume(self.player)
        return {
            "name": self.player.get("display_name") or self.player.get("name"),
            "available": self.player.get("available", True),
            "state": self.player.get("playback_state") or self.player.get("state") or "idle",
            "volume": volume,
            "muted": muted,
        }

    def _upcoming_items(self) -> list[dict[str, Any]]:
        return self.queue_items if self._cached_items_key == _queue_items_key(self.queue_state) else []

    def _queue_view(self, *, prune_removed: bool = False) -> list[dict[str, Any]]:
        rows = [map_queue_item(item, index) for index, item in enumerate(self._upcoming_items())]
        attribution = self._queue_attribution
        if not (self.player and self.player["player_id"] == self.queue_state.get("queue_id")
                == attribution.queue_id and attribution.devices):
            return rows
        devices = {row["queue_item_id"]: device_id for row in rows
                   if (device_id := attribution.devices.get(row["queue_item_id"])) is not None}
        try:
            markers = retained_device_markers(set(devices.values()))
        except sqlite3.Error:
            logger.warning("could not load queue device markers")
            return rows
        for row in rows:
            item_id = row["queue_item_id"]
            if (device_id := devices.get(item_id)) is not None:
                if (marker := markers.get(device_id)) is not None:
                    row["marker"] = marker
                elif prune_removed:
                    attribution.devices.pop(item_id, None)
        return rows

    def state_view(self, device: dict[str, Any] | None) -> dict[str, Any]:
        return self._state_view(device, self._queue_view)

    def _state_view(self, device: dict[str, Any] | None,
                    queue_view: Callable[[], list[dict[str, Any]]]) -> dict[str, Any]:
        connection = {"status": self.status, "last_synced_at": self.client.last_synced_at}
        if device is None or self.status == STATUS_UNCONFIGURED:
            return {"connection": connection, "player": None, "track": None, "queue": []}
        return {
            "connection": connection,
            "player": self._player_view(),
            "track": self._track(),
            "queue": queue_view() if has_privilege(device, "queue_visibility") else [],
        }

    # fan-out
    def subscribe(self, sink: Callable[[dict[str, Any]], None],
                  get_device: Callable[[], dict[str, Any] | None]) -> Subscriber:
        subscriber = Subscriber(sink, get_device)
        self.subscribers.append(subscriber)
        return subscriber

    def unsubscribe(self, subscriber: Subscriber) -> None:
        if subscriber in self.subscribers:
            self.subscribers.remove(subscriber)

    def snapshot_for(self, subscriber: Subscriber) -> None:
        subscriber.sink({"type": "state", **self.state_view(subscriber.get_device())})

    async def refresh_queue_markers(self) -> None:
        devices = self._queue_attribution.devices
        if not devices or not any(has_privilege(s.get_device(), "queue_visibility") for s in self.subscribers):
            return
        # Ordinary reads omit removed markers without consuming the change before fan-out.
        previous_count = len(devices)
        queue = self._queue_view(prune_removed=True)
        if len(devices) != previous_count:
            await self._publish(queue=queue)

    async def _publish(self, *, queue: list[dict[str, Any]] | None = None) -> None:
        def queue_view() -> list[dict[str, Any]]:
            nonlocal queue
            if queue is None:
                queue = self._queue_view()
            return queue

        for subscriber in list(self.subscribers):
            try:
                subscriber.sink({"type": "state", **self._state_view(subscriber.get_device(), queue_view)})
            except Exception as exc:  # noqa: BLE001 - one bad client must not affect the others
                logger.warning("failed to publish state to a client: %s", type(exc).__name__)

    # information
    def get_queue(self, device: dict[str, Any] | None) -> dict[str, Any]:
        if self.status == STATUS_UNCONFIGURED or not has_privilege(device, "queue_visibility"):
            return {"items": []}
        return {"items": self._queue_view()}

    async def search(self, device: dict[str, Any] | None, query: str) -> dict[str, list]:
        empty: dict[str, list] = {"tracks": [], "albums": [], "playlists": [], "artists": []}
        if self.status != STATUS_CONNECTED or not has_privilege(device, "search") or not query.strip():
            return empty
        self.search_limiter.check(device["device_id"])  # raises RateLimited
        result = await self.client.request(
            MA_COMMANDS["search"],
            {"search_query": query, "media_types": ["track", "album", "playlist", "artist"],
             "limit": SEARCH_LIMIT})
        if not isinstance(result, dict):
            raise MusicAssistantError("invalid music search result")
        found: dict[str, list] = {}
        offers: dict[str, str] = {}
        for key in empty:
            items = result.get(key, [])
            if not isinstance(items, list):
                raise MusicAssistantError("invalid music search result bucket")
            found[key] = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                result_id = secrets.token_urlsafe(24)
                uri = item.get("uri")
                can_queue = (key != "artists" and isinstance(uri, str) and len(uri) <= 512
                             and is_library_uri(uri, media_type=key[:-1]))
                if can_queue:
                    offers[result_id] = uri
                projected = {
                    "result_id": result_id, "can_queue": can_queue,
                    "title": item.get("name"), "artist": _artist(item),
                }
                if key != "albums":
                    artwork = thumbnail_id(item)
                    if artwork is None and key == "tracks":
                        artwork = thumbnail_id(item.get("album"))
                    if artwork and self._artwork_offers.remember(device["device_id"], result_id, artwork):
                        projected["has_artwork"] = True
                        if source := _artwork_source(item):
                            projected["artwork_source"] = source
                found[key].append(projected)
        self._remember_offers(device["device_id"], offers)
        return found

    async def search_artwork(self, device_id: str, result_id: str) -> tuple[str, bytes] | None:
        return await self._artwork_offers.fetch(device_id, result_id, self.client.options.url)

    def _remember_offers(self, device_id: str, offers: dict[str, str]) -> None:
        stamp = time.monotonic()
        self._prune_offered(stamp)
        if offers:
            offered = self._offered.setdefault(device_id, OrderedDict())
            offered.update((result_id, (stamp, uri)) for result_id, uri in offers.items())
            while len(offered) > OFFERED_PER_DEVICE:
                offered.popitem(last=False)

    def _prune_offered(self, stamp: float) -> None:
        for device_id in list(self._offered):
            offered = self._offered[device_id]
            while offered and stamp - next(iter(offered.values()))[0] >= OFFERED_TTL_SECONDS:
                offered.popitem(last=False)
            if not offered:
                del self._offered[device_id]

    def _offered_uri(self, device_id: str, result_id: str) -> str:
        self._prune_offered(time.monotonic())
        offer = self._offered.get(device_id, {}).get(result_id)
        if offer is None or not is_library_uri(offer[1]):
            raise InvalidParams("search result is no longer available; search again")
        return offer[1]

    async def _resolve_queue_media(self, uri: str) -> list[str] | ActionResult:
        match = _MEDIA_URI.fullmatch(uri)
        if match is None:
            return MEDIA_UNAVAILABLE
        media_type = match["media_type"]
        if media_type == "track":
            return [uri]
        if media_type not in ("album", "playlist"):
            return MEDIA_UNAVAILABLE
        try:
            tracks = await self.client.request(MA_COMMANDS[f"{media_type}_tracks"], {
                "provider_instance_id_or_domain": match["provider"], "item_id": match["item_id"],
            })
        except MusicAssistantPartialResult:
            return ADD_LIMIT
        except MusicAssistantCommandRejected:
            return MEDIA_UNAVAILABLE
        if not isinstance(tracks, list) or not tracks:
            return MEDIA_UNAVAILABLE
        if len(tracks) > MAX_ITEMS_PER_ADD:
            return ADD_LIMIT
        uris = []
        for track in tracks:
            track_uri = track.get("uri") if isinstance(track, dict) else None
            candidate = _MEDIA_URI.fullmatch(track_uri) if isinstance(track_uri, str) else None
            if candidate is None or candidate["media_type"] != "track" or not is_library_uri(track_uri):
                return MEDIA_UNAVAILABLE
            uris.append(track_uri)
        return uris

    async def _pending_queue_snapshot(
        self, queue_id: str, *, allow_unconfirmed_empty: bool = False,
    ) -> PendingQueue | None:
        args = {"queue_id": queue_id}
        state = await self.client.request(MA_COMMANDS["queue"], args)
        if not isinstance(state, dict) or state.get("queue_id") != queue_id:
            raise MusicAssistantError("missing queue state")
        offset, revision = _queue_items_key(state)
        total = state.get("items")
        index = state.get("current_index")
        if (type(total) is not int or total < 0
                or index is not None and (type(index) is not int or index < 0 or index >= total)):
            raise MusicAssistantError("missing queue size")
        count = total - offset
        if count > MAX_PENDING_QUEUE_ITEMS:
            return None
        items = [] if not count else await self.client.request(MA_COMMANDS["queue_items"], {
            **args, "limit": MAX_PENDING_QUEUE_ITEMS + 1, "offset": offset,
        })
        try:
            latest = await self.client.request(MA_COMMANDS["queue"], args)
        except MusicAssistantError:
            # The first read suffices for empty-window admission, but not for attribution.
            if allow_unconfirmed_empty and count == 0:
                return PendingQueue(state, {}, confirmed=False)
            raise
        if (not isinstance(latest, dict) or latest.get("queue_id") != queue_id
                or latest.get("items") != total or latest.get("current_index") != index
                or _queue_items_key(latest) != (offset, revision)
                or not isinstance(items, list) or len(items) != count):
            raise MusicAssistantError("queue changed during admission check")
        by_id = {item["queue_item_id"]: item for item in items if isinstance(item, dict)
                 and isinstance(item.get("queue_item_id"), str) and item["queue_item_id"]}
        if len(by_id) != count:
            raise MusicAssistantError("missing or duplicate queue item IDs")
        return PendingQueue(latest, by_id)

    async def _add_to_queue(self, device_id: str, uri: str, mode: str) -> ActionResult:
        queue_id = self.player["player_id"]
        media = await self._resolve_queue_media(uri)
        if isinstance(media, ActionResult):
            return media
        admission = self._queue_admissions.setdefault(queue_id, QueueAdmission())
        async with admission.lock:
            attribution = self._queue_attribution
            snapshot = await self._pending_queue_snapshot(queue_id, allow_unconfirmed_empty=True)
            if snapshot is None:
                return QUEUE_FULL
            pending = set(snapshot.items)
            admission.reconcile(pending, empty=snapshot.empty)
            count = len(media)
            if len(pending) + sum(admission.uncertain.values()) + count > MAX_PENDING_QUEUE_ITEMS:
                return QUEUE_FULL
            owned = sum(admission.owners.get(item_id) == device_id for item_id in pending)
            reserved = admission.uncertain.get(device_id, 0)
            if owned + reserved + count > MAX_PENDING_DEVICE_ITEMS:
                return DEVICE_QUEUE_LIMIT
            if self.player is None or self.player["player_id"] != queue_id:
                raise MusicAssistantUnavailable("selected player changed")
            # A timeout/disconnect does not prove the write was cancelled upstream.
            admission.uncertain[device_id] = reserved + count
            try:
                await self.client.request(MA_COMMANDS["play_media"], {
                    "queue_id": queue_id,
                    "media": media[0] if media == [uri] else media,
                    "option": "next" if mode == "next" else "add",
                })
            except MusicAssistantCommandRejected:
                self._settle_add(admission, device_id, reserved, pending)
                raise
            self._settle_add(admission, device_id, reserved, pending)
            cached = self.queue_state
            try:
                updated = await self._pending_queue_snapshot(queue_id)
            except MusicAssistantError:
                logger.info("queue add acknowledged; deferring queue reconciliation")
            else:
                if updated is not None:
                    admission.reconcile(set(updated.items), empty=updated.empty)
                    if (attribution.queue_id == queue_id
                            and self._record_add_markers(attribution, cached, device_id, snapshot, updated, media)):
                        await self._publish()
        return ActionResult(True)

    def _record_add_markers(self, attribution: QueueAttribution, cached: dict[str, Any],
                            device_id: str, before: PendingQueue, after: PendingQueue, media: list[str]) -> bool:
        if attribution is not self._queue_attribution or attribution.queue_id != after.state["queue_id"]:
            return False
        matched = before.matched_add(after, media)
        if not matched:
            return False
        visible_ids = {item_id for item in self._upcoming_items()
                       if isinstance(item_id := item.get("queue_item_id"), str)}
        if not matched <= visible_ids:
            if self.queue_state is not cached:
                # Another update observed a different queue page while we were awaiting the read.
                return False
            self._set_queue(after.state, list(after.items.values()))
            self.position_at = time.time()
        attribution.devices.update(dict.fromkeys(matched, device_id))
        return True

    @staticmethod
    def _settle_add(admission: QueueAdmission, device_id: str, reserved: int, pending: set[str]) -> None:
        if reserved:
            admission.uncertain[device_id] = reserved
        else:
            del admission.uncertain[device_id]
        admission.completed = device_id, pending

    # actions
    async def perform(self, device: dict[str, Any] | None, action: str,
                      params: dict[str, Any]) -> ActionResult:
        params = validate_params(action, params)
        privilege = ACTION_PRIVILEGES[action]
        if self.status == STATUS_UNCONFIGURED or not has_privilege(device, privilege):
            return NOOP
        if not self._start_action(device["device_id"]):
            return COOLING_DOWN
        self.action_limiter.check(device["device_id"])  # raises RateLimited
        uri = self._offered_uri(device["device_id"], params["result_id"]) if action == "add_to_queue" else None
        if self.status != STATUS_CONNECTED or self.player is None:
            return ActionResult(False, "unavailable", "playback is unavailable")
        try:
            if uri is not None:
                result = await self._add_to_queue(device["device_id"], uri, params["mode"])
                logger.info("action %s: %s", action, result.status)
                return result
            command, args = self._build(action, params)
            # Music Assistant interprets a zero shift as "move next", not a no-op.
            if action == "move_item" and args["pos_shift"] == 0:
                return NOOP
            await self.client.request(command, args)
        except MusicAssistantUnavailable:
            logger.info("action %s not applied: unavailable", action)
            return ActionResult(False, "unavailable", "playback is unavailable")
        except MusicAssistantError as exc:
            logger.warning("music assistant rejected %s: %s", action, type(exc).__name__)
            return ActionResult(False, "error", "music assistant could not perform the action")
        logger.info("action %s applied", action)
        return ActionResult(True)

    def _start_action(self, device_id: str) -> bool:
        """Accept an action unless the device sent one moments ago; ignored ones do not extend the pause."""
        now = time.monotonic()
        last = self._last_action.get(device_id)
        if last is not None and now - last < ACTION_COOLDOWN_SECONDS:
            return False
        self._last_action[device_id] = now
        if len(self._last_action) > 1000:
            self._last_action = {d: t for d, t in self._last_action.items()
                                 if now - t < ACTION_COOLDOWN_SECONDS}
        return True

    def _build(self, action: str, params: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        player_id = self.player["player_id"]
        queue = {"queue_id": player_id}
        if action in ("play", "pause", "stop", "next", "previous", "clear_queue"):
            return MA_COMMANDS["clear" if action == "clear_queue" else action], queue
        if action == "seek":
            return MA_COMMANDS["seek"], {**queue, "position": int(params["position_seconds"])}
        grouped = _is_group(self.player)
        if action == "set_volume":
            return (MA_COMMANDS["group_volume" if grouped else "set_volume"],
                    {"player_id": player_id, "volume_level": params["volume"]})
        if action == "mute":
            return (MA_COMMANDS["group_mute" if grouped else "mute"],
                    {"player_id": player_id, "muted": params["muted"]})
        if action == "remove_item":
            return MA_COMMANDS["delete_item"], {**queue, "item_id_or_index": params["queue_item_id"]}
        items = self._upcoming_items()
        current = next((i for i, item in enumerate(items)
                        if str(item.get("queue_item_id")) == params["queue_item_id"]), None)
        if current is None:
            raise MusicAssistantError("queue item not found")
        target = min(params["new_position"], len(items) - 1)
        return MA_COMMANDS["move_item"], {**queue, "queue_item_id": params["queue_item_id"],
                                          "pos_shift": target - current}


ma_proxy = MusicAssistantProxy()

__all__ = ["ActionResult", "InvalidParams", "RateLimited", "ma_proxy"]
