"""Same-site checks for browser requests that carry an Origin header."""

from __future__ import annotations

import os
from urllib.parse import urlsplit


def allowed_origins() -> list[str]:
    return [origin for origin in os.getenv("GUESTPLAYER_ALLOWED_ORIGINS", "").split(",") if origin]


def public_origin() -> str | None:
    parts = urlsplit(os.getenv("GUESTPLAYER_PUBLIC_URL", "").strip())
    return f"{parts.scheme}://{parts.netloc}".lower() if parts.scheme and parts.netloc else None


def is_same_site(origin: str | None, host: str | None) -> bool:
    """True when there is no Origin (not a browser) or it is this site.

    The configured public address counts as this site, because a reverse proxy in front of the
    add-on may rewrite the Host header."""
    if origin is None:
        return True
    return (urlsplit(origin).netloc.lower() == (host or "").lower() or origin in allowed_origins()
            or origin.rstrip("/").lower() == public_origin())
