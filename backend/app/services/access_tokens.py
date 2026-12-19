from __future__ import annotations

import hashlib
import json
import secrets
import time
from collections import deque
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from threading import Lock
from uuid import uuid4

from app.core import connect
from app.services.device_summary import DeviceSummary
from app.services.invitation_limits import available_marker_slot, marker_coordinates


def generate_token() -> str:
    return secrets.token_urlsafe(64)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_device_key() -> str:
    return secrets.token_hex(4)


@dataclass
class _ClientAttempts:
    failures: deque[float] = field(default_factory=deque)
    pending: int = 0


@dataclass
class _Attempt:
    failed: bool = False


class FailureLimiter:
    """Per-client sliding window with reservations for attempts in progress."""

    def __init__(self, max_failures: int = 10, window_seconds: float = 300.0,
                 max_clients: int = 10000) -> None:
        self.max_failures = max_failures
        self.max_clients = max_clients
        self.window_seconds = window_seconds
        self._clients: dict[str, _ClientAttempts] = {}
        self._lock = Lock()

    def _prune(self, client: str, now: float) -> _ClientAttempts | None:
        state = self._clients.get(client)
        if state is None:
            return None
        while state.failures and now - state.failures[0] >= self.window_seconds:
            state.failures.popleft()
        if not state.failures and not state.pending:
            del self._clients[client]
            return None
        return state

    def _reserve(self, client: str) -> _ClientAttempts | int:
        with self._lock:
            now = time.monotonic()
            state = self._prune(client, now)
            if state is None:
                if len(self._clients) >= self.max_clients:
                    for known in list(self._clients):
                        self._prune(known, now)
                    if len(self._clients) >= self.max_clients:
                        oldest = min(
                            (key for key, entry in self._clients.items() if not entry.pending),
                            key=lambda key: self._clients[key].failures[-1],
                            default=None,
                        )
                        if oldest is None:
                            return 1
                        del self._clients[oldest]
                state = self._clients[client] = _ClientAttempts()
            if len(state.failures) + state.pending >= self.max_failures:
                if state.pending:
                    return 1
                return max(1, int(self.window_seconds - (now - state.failures[0])) + 1)
            state.pending += 1
            return state

    @contextmanager
    def reserve(self, client: str) -> Iterator[_Attempt | int]:
        """Yield an attempt to settle on exit, or a Retry-After value if blocked."""
        state = self._reserve(client)
        if isinstance(state, int):
            yield state
            return
        attempt = _Attempt()
        try:
            yield attempt
        finally:
            with self._lock:
                now = time.monotonic()
                state.pending -= 1
                if attempt.failed:
                    state.failures.append(now)
                self._prune(client, now)

    def reset(self, client: str | None = None) -> None:
        with self._lock:
            clients = list(self._clients) if client is None else [client]
            for key in clients:
                state = self._clients.get(key)
                if state is not None and state.pending:
                    state.failures.clear()
                else:
                    self._clients.pop(key, None)


redemption_limiter = FailureLimiter()


def redeem_invitation(db, invitation_token: str, summary: DeviceSummary,
                      current: datetime | None = None) -> tuple[str, int] | None:
    """Atomically consume one use and register a device.

    Returns the raw access token and seconds until the invitation ends,
    or None for any failure so callers cannot distinguish causes.
    """
    current = current or datetime.now(UTC)
    stamp = current.isoformat()
    token = generate_token()
    db.execute("BEGIN IMMEDIATE")
    try:
        invitation = db.execute(
            "SELECT id, end_at FROM invitations WHERE token=?", (hash_token(invitation_token),)
        ).fetchone()
        if not invitation:
            db.rollback()
            return None
        # ISO strings are stored in UTC, so lexical comparison matches chronological order.
        updated = db.execute(
            "UPDATE invitations SET usage_count=usage_count+1 "
            "WHERE id=? AND active=1 AND usage_count < usage_limit "
            "AND start_at <= ? AND ? < end_at",
            (invitation["id"], stamp, stamp),
        )
        if updated.rowcount != 1:
            db.rollback()
            return None
        slot = available_marker_slot(db)
        if slot is None:
            db.rollback()
            return None
        db.execute(
            "INSERT INTO devices(id, name, key, invitation_id, active, created_at, "
            "token_hash, token_issued_at, device_summary, marker_slot) VALUES(?,?,?,?,1,?,?,?,?,?)",
            (str(uuid4()), summary.model or "Unknown", generate_device_key(),
             invitation["id"], stamp, hash_token(token), stamp, json.dumps(asdict(summary)), slot),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    end_at = datetime.fromisoformat(invitation["end_at"])
    if end_at.tzinfo is None:
        end_at = end_at.replace(tzinfo=UTC)
    return token, max(1, int((end_at - current).total_seconds()))


def retained_device_markers(device_ids: set[str]) -> dict[str, dict[str, int]]:
    if not device_ids:
        return {}
    # The caller supplies only IDs in the bounded, visible queue page.
    parameters = ",".join("?" for _ in device_ids)
    with closing(connect()) as db:
        rows = db.execute(
            f"SELECT id, marker_slot FROM devices WHERE id IN ({parameters}) AND marker_slot IS NOT NULL",
            tuple(device_ids),
        )
        return {row["id"]: marker for row in rows
                if (marker := marker_coordinates(row["marker_slot"])) is not None}
