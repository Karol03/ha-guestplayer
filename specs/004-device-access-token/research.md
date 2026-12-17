# Research: Device Access Token

## Token generation
- **Decision**: `secrets.token_urlsafe(64)` → 64 random bytes, URL/cookie-safe base64 (~86 chars).
- **Rationale**: CSPRNG; cookie-safe without escaping. **Alternatives**: hex (longer for same entropy), UUID4 (122 bits only).

## Token storage
- **Decision**: store SHA-256 hex digest in `devices.token_hash` (unique index); plaintext exists only in the Set-Cookie header.
- **Rationale**: input has 512 bits of entropy, so a fast unsalted hash is safe; enables indexed lookup. **Alternatives**: bcrypt/argon2 (needless cost per request, no lookup by hash).

## Cookie
- **Decision**: name `gp_access`, `HttpOnly; Secure; SameSite=Strict; Path=/`, `Max-Age` = seconds until invitation end, `Expires` accordingly.
- **Rationale**: matches request; lifetime inherited from the invitation. Server still re-checks end date, so cookie expiry is a convenience. **Caveat**: SameSite=Strict omits the cookie on cross-site navigations (e.g. QR scan opening from another app), so the redirect after redemption is same-site and works; first top-level hit of `/invitation` needs no cookie.

## Redemption endpoint
- **Decision**: `GET /invitation?token=...` (browser navigation from QR URL) → on success 303 redirect to `/` with Set-Cookie; on any failure the 404 page.
- **Rationale**: matches the invitation URL from spec 003. GET with side effects is accepted by the request; mitigated by rate limiting and one-device-per-redemption. Link prefetchers are a known risk (documented). **Alternative**: POST confirm page — rejected, contradicts the stated flow.
- **Re-redemption**: a request already carrying a valid cookie for the same invitation is redirected without consuming a use (prevents refresh double-count); a different invitation registers a new device and replaces the cookie.

## Atomic usage
- **Decision**: reuse the guarded `UPDATE invitations SET usage_count=usage_count+1 WHERE id=? AND active=1 AND usage_count<usage_limit AND start/end window` plus device insert in one transaction (`BEGIN IMMEDIATE`).
- **Rationale**: guarantees SC-003 under concurrency.

## Device name
- **Decision**: `User-Agent` header, control chars stripped, trimmed, truncated to 64; empty → `Unknown device`.
- **Rationale**: request says UA is the name; satisfies FR-011 bounds.

## Verification and privileges
- **Decision**: a FastAPI dependency / helper `require_player(request, privilege=None)` hashes the cookie, joins `devices` + `invitations`, checks `devices.active`, `invitations.active`, `now < end_at` (and start), loads privileges. Applied to player HTML, `/api/v1/*` player routes, commands (privilege per command) and the WebSocket handshake (cookie is sent on same-origin WS upgrade). Revocation is immediate (no cache).
- **Command → privilege map**: stop→`stop`, forward→`forward`, volume→`volume`, enqueue→`queuing`, queue read→`queue_visibility`, queue edit→`queue_operations`; play/pause of own playback follows existing command set (see data-model).

## Gating the player site
- **Decision**: replace `StaticFiles` mount at `/` with a handler that serves `index.html` (and assets) only when a valid token exists, else the 404 page (status 404, generic body). `/invitation` and `/api/v1/health` stay public. `/admin` unchanged (ingress).
- **Rationale**: "player unavailable for anyone without token". Assets are also gated to avoid leaking the app.

## Rate limiting
- **Decision**: in-memory per-client-IP sliding window (e.g. 10 failures / 5 min → 429-styled 404/Retry-After) in `access_tokens.py`.
- **Rationale**: FR-010 without new deps; state loss on restart acceptable. IP from the socket peer (add-on has no trusted proxy config).

## Logging
- Never log invitation or access tokens; log only device id and generic rejection reasons.

## Legacy path
- `POST /api/v1/devices/authorize`, `X-Device-Key`, and `X-HA-User` player auth are removed from player routes; `authorize_device`/`require_device_access` replaced. Existing tests migrated.
