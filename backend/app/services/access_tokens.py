from __future__ import annotations

import hashlib
import re
import secrets
import time
from collections import defaultdict, deque
from datetime import UTC, datetime
from uuid import uuid4

DEVICE_NAME_MAX = 64
UNKNOWN_DEVICE = "Unknown device"
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def generate_token() -> str:
    return secrets.token_urlsafe(64)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_device_key() -> str:
    return secrets.token_hex(4)


def sanitize_device_name(user_agent: str | None) -> str:
    cleaned = _CONTROL_CHARS.sub("", user_agent or "").strip()[:DEVICE_NAME_MAX].strip()
    return cleaned or UNKNOWN_DEVICE


class FailureLimiter:
    """Per-client sliding window; only failed attempts are recorded."""

    def __init__(self, max_failures: int = 10, window_seconds: float = 300.0,
                 max_clients: int = 10000) -> None:
        self.max_failures = max_failures
        self.max_clients = max_clients
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, client: str, now: float) -> deque[float]:
        failures = self._failures[client]
        while failures and now - failures[0] >= self.window_seconds:
            failures.popleft()
        if not failures:
            self._failures.pop(client, None)
        return failures

    def retry_after(self, client: str) -> int | None:
        """Seconds until the client may retry, or None when not limited."""
        now = time.monotonic()
        failures = self._prune(client, now)
        if len(failures) < self.max_failures:
            return None
        return max(1, int(self.window_seconds - (now - failures[0])) + 1)

    def record_failure(self, client: str) -> None:
        now = time.monotonic()
        self._prune(client, now)
        if client not in self._failures and len(self._failures) >= self.max_clients:
            # Bound memory: drop expired windows, then the clients whose last failure is oldest.
            for known in list(self._failures):
                self._prune(known, now)
            while len(self._failures) >= self.max_clients:
                oldest = min(self._failures, key=lambda key: self._failures[key][-1])
                self._failures.pop(oldest)
        self._failures[client].append(now)

    def reset(self, client: str | None = None) -> None:
        if client is None:
            self._failures.clear()
        else:
            self._failures.pop(client, None)


redemption_limiter = FailureLimiter()


def redeem_invitation(db, invitation_token: str, user_agent: str | None,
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
        db.execute(
            "INSERT INTO devices(id, name, key, invitation_id, active, created_at, "
            "token_hash, token_issued_at) VALUES(?,?,?,?,1,?,?,?)",
            (str(uuid4()), sanitize_device_name(user_agent), generate_device_key(),
             invitation["id"], stamp, hash_token(token), stamp),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    end_at = datetime.fromisoformat(invitation["end_at"])
    if end_at.tzinfo is None:
        end_at = end_at.replace(tzinfo=UTC)
    return token, max(1, int((end_at - current).total_seconds()))
