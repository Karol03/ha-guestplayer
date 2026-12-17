# Contract: Invitation Redemption and Access Token

## GET /invitation?token={invitation_token}

Public. Redeems an invitation for the calling browser.

| Outcome | Status | Headers / body |
|---------|--------|----------------|
| Success | 303 | `Location: /`; `Set-Cookie: gp_access=<token>; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=<seconds to invitation end_at>` |
| Valid cookie for same invitation already present | 303 | `Location: /`; no new device, no usage increment |
| Missing/unknown/inactive/not started/expired/exhausted token | 404 | generic 404 page; no Set-Cookie; identical for all causes |
| Rate limit exceeded | 404 | generic 404 page plus `Retry-After` |

On success (single transaction): `usage_count + 1`, new device row (`name` = sanitized `User-Agent`, `token_hash` = SHA-256 of token). The token never appears in a body; `Cache-Control: no-store` is set.

## Authenticated player access

Every route below requires cookie `gp_access`; otherwise 404 (pages/assets) or 401 `{"error":{"code":"unauthorized","message":"access denied"}}` (API).

| Route | Requirement |
|-------|-------------|
| `GET /`, player assets | valid token |
| `GET /api/v1/session` | valid token; returns device name and privileges |
| `GET /api/v1/collection`, `/collection/{id}`, `/playback` | valid token |
| `POST /api/v1/playback/commands` | valid token + privilege for the command, else 403 `{"error":{"code":"forbidden","message":"privilege not granted"}}` |
| `WS /api/v1/playback/ws` | valid token at handshake (close 4401 otherwise); re-verified on each inbound command |
| `GET /api/v1/health` | public |

Token valid iff: device active, invitation active, `start_at <= now < end_at`. Evaluated on every request, no caching.

## Reserved privileges

`queuing`, `queue_visibility` and `queue_operations` are stored on invitations and returned by `GET /api/v1/session`, but no player route or command uses them yet. They will be enforced when a queue feature ships; until then `COMMAND_PRIVILEGES` maps only `stop`, `forward` and `volume`.

## Removed

`POST /api/v1/devices/authorize`, and `X-Device-Key` / `X-HA-User` for player routes.
