"""Invitation redemption.

Invitation links carry the token in the URL fragment (/invitation#token=...). Browsers never send
the fragment to the server, so the token cannot end up in access logs of this add-on or of a
reverse proxy in front of it. The page served for /invitation reads the fragment and posts the
token to POST /invitation. Links with ?token= created before this change keep working.
"""

from __future__ import annotations

import base64
import hashlib
import os

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from starlette.responses import HTMLResponse, RedirectResponse, Response

from app.api.errors import not_found_page
from app.api.origin import is_same_site
from app.auth.session import COOKIE_NAME, identify, public_player_enabled
from app.core import connect
from app.services.access_tokens import hash_token, redeem_invitation, redemption_limiter

router = APIRouter(tags=["invitation"])

_SCRIPT = """
const params = new URLSearchParams(location.hash.slice(1));
const token = params.get("token") || "";
history.replaceState(null, "", location.pathname);
const message = document.getElementById("message");
if (!token) {
  message.textContent = "This invitation link is incomplete.";
} else {
  fetch("/invitation", {
    method: "POST", credentials: "same-origin",
    headers: {"content-type": "application/json"}, body: JSON.stringify({token}),
  }).then(response => {
    if (response.ok) location.replace("/");
    else message.textContent = "This invitation is not valid.";
  }).catch(() => { message.textContent = "Could not reach the player. Try again."; });
}
""".strip()
_SCRIPT_HASH = base64.b64encode(hashlib.sha256(_SCRIPT.encode("utf-8")).digest()).decode("ascii")
_PAGE = (
    "<!doctype html><html><head><meta charset=\"utf-8\">"
    "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
    "<title>Joining…</title></head><body><p id=\"message\">Joining the player…</p>"
    f"<script>{_SCRIPT}</script></body></html>"
)
_PAGE_HEADERS = {
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        f"default-src 'none'; script-src 'sha256-{_SCRIPT_HASH}'; connect-src 'self'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    ),
}


class RedemptionRequest(BaseModel):
    token: str = Field(min_length=1, max_length=256)


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _same_invitation(db, invitation_token: str, device: dict | None) -> bool:
    if device is None:
        return False
    row = db.execute("SELECT id FROM invitations WHERE token=?", (hash_token(invitation_token),)).fetchone()
    return bool(row) and row["id"] == device["invitation_id"]


def _redeem(request: Request, invitation_token: str, success: Response) -> Response:
    """Shared by both link formats: rate limit, redeem, and set the access cookie on success."""
    client = _client(request)
    retry_after = redemption_limiter.retry_after(client)
    if retry_after is not None:
        return not_found_page(retry_after)

    db = connect()
    try:
        if not public_player_enabled(db):
            return not_found_page()
        device = identify(request.cookies.get(COOKIE_NAME))
        if invitation_token and _same_invitation(db, invitation_token, device):
            return success
        result = redeem_invitation(db, invitation_token, request.headers.get("user-agent")) \
            if invitation_token else None
    finally:
        db.close()

    if result is None:
        redemption_limiter.record_failure(client)
        return not_found_page()
    access_token, max_age = result
    # Lax, not Strict: guests open the link from chat apps and QR scanners (cross-site), and the
    # cookie must survive the way home. Secure whenever the browser reached us over HTTPS
    # or the configured public address is HTTPS, so the token never travels in clear text.
    public_url = os.getenv("GUESTPLAYER_PUBLIC_URL", "").strip().lower()
    secure = request.url.scheme == "https" or public_url.startswith("https://")
    success.set_cookie(COOKIE_NAME, access_token, max_age=max_age, path="/",
                       httponly=True, secure=secure, samesite="lax")
    return success


@router.get("/invitation", include_in_schema=False)
def invitation_page(request: Request, token: str = "") -> Response:
    if not token:
        return HTMLResponse(_PAGE, headers=_PAGE_HEADERS)
    # Legacy ?token= link. A "+" in an unencoded query string arrives as a space.
    return _redeem(request, token.replace(" ", "+"), _redirect_home())


@router.post("/invitation", include_in_schema=False)
def redeem_from_fragment(request: Request, body: RedemptionRequest) -> Response:
    if not is_same_site(request.headers.get("origin"), request.headers.get("host")):
        return not_found_page()
    return _redeem(request, body.token, Response(status_code=204, headers={"Cache-Control": "no-store"}))


def _redirect_home() -> RedirectResponse:
    return RedirectResponse("/", status_code=303,
                            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
