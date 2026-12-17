"""CSRF checks for the public player and the Home Assistant ingress panel."""

from __future__ import annotations

import os
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from starlette.requests import HTTPConnection

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def allowed_origins() -> list[str]:
    return [origin.strip() for origin in os.getenv("GUESTPLAYER_ALLOWED_ORIGINS", "").split(",")
            if origin.strip()]


def _origin(value: str, *, public_url: bool = False) -> tuple[str, str, int] | None:
    if any(ord(char) <= 32 or ord(char) >= 127 or char in "\\," for char in value):
        return None
    try:
        parts = urlsplit(value)
        if (parts.scheme not in ("http", "https") or not parts.hostname
                or "@" in parts.netloc or parts.netloc.endswith(":")):
            return None
        if (suffix := parts.netloc.partition("]")[2]) and not suffix.startswith(":"):
            return None
        if not public_url and (parts.path or "?" in value or "#" in value):
            return None
        port = parts.port
    except ValueError:
        return None
    return parts.scheme, parts.hostname, port if port is not None else (443 if parts.scheme == "https" else 80)


def is_same_site(connection: HTTPConnection) -> bool:
    origins = connection.headers.getlist("origin")
    if len(origins) != 1 or (origin := _origin(origins[0])) is None:
        return False

    # Uvicorn resolves the scheme from nginx's trusted proxy headers, also for WebSockets.
    scheme = connection.scope.get("scheme", "http")
    scheme = {"ws": "http", "wss": "https"}.get(scheme, scheme)
    hosts = connection.headers.getlist("host")
    return (
        (len(hosts) == 1 and origin == _origin(f"{scheme}://{hosts[0]}"))
        or origin == _origin(os.getenv("GUESTPLAYER_PUBLIC_URL", "").strip(), public_url=True)
        or any(origin == _origin(allowed) for allowed in allowed_origins())
    )


def require_csrf(request: Request, *, ingress: bool = False) -> None:
    if request.method in SAFE_METHODS:
        return
    if ingress:
        # HA may rewrite the external scheme and authority. The admin app has no CORS:
        # a cross-origin browser request cannot include this non-safelisted header.
        allowed = (request.headers.getlist("x-guestplayer-csrf") == ["1"]
                   and request.headers.getlist("sec-fetch-site") in ([], ["same-origin"]))
    else:
        allowed = is_same_site(request)
    if not allowed:
        raise HTTPException(403, {"code": "forbidden", "message": "CSRF check failed"})
