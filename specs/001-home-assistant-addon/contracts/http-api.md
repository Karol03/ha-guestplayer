# HTTP API Contract

The backend exposes a versioned `/api/v1` contract. All responses use JSON except media streams
and static frontend assets. The backend returns explicit error responses and never returns secrets.

## Public/player routes

These routes are available only through the player listener and require a valid Home Assistant
user session or other configured player authorization. They never expose administrator operations.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/session` | Return the authenticated user's capabilities and current player access |
| GET | `/api/v1/collection?query=&kind=&cursor=` | Search or page collection items |
| GET | `/api/v1/collection/{item_id}` | Return sanitized artist, album, or track details |
| GET | `/api/v1/playback` | Return the current revisioned playback snapshot |
| POST | `/api/v1/playback/commands` | Apply a playback command with expected revision |
| GET | `/api/v1/health` | Return a minimal availability status safe for the player |

### Playback command request

```json
{
  "expected_revision": 12,
  "command": "play",
  "track_id": "track-123",
  "position_seconds": 0,
  "volume": 0.8
}
```

`command` is one of `play`, `pause`, `resume`, `stop`, `skip`, `seek`, or `set_volume`. Only
fields relevant to the command are accepted. The response is the resulting playback snapshot and
new revision. A stale `expected_revision` returns `409` with the current snapshot.

## Admin routes

These routes are accepted only on the Home Assistant ingress listener, require a verified
ingress identity that is present in the configured administrator allowlist, and return `403`
otherwise.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/admin/config` | Return redacted configuration and validation status |
| PUT | `/api/v1/admin/config` | Validate and persist a complete configuration |
| POST | `/api/v1/admin/refresh` | Start or request a collection refresh |
| GET | `/api/v1/admin/refresh` | Return refresh progress and last result |
| GET | `/api/v1/admin/health` | Return service, database, and collection health |
| GET | `/api/v1/admin/events?cursor=` | Return sanitized operational events |
| POST | `/api/v1/admin/retry` | Retry an eligible failed operation |

Invalid configuration returns `422` and leaves the last valid configuration unchanged. An
authorized operation that conflicts with current state returns `409`; missing or invalid identity
returns `401` or `403` without revealing whether an administrator exists.

## Common response rules

- `200`/`201`/`202`: successful operation.
- `400`: malformed command or unsupported request.
- `401`: no valid player or ingress identity.
- `403`: identity is authenticated but lacks the required capability.
- `404`: requested item does not exist or is not visible to the caller.
- `409`: stale playback revision or state conflict.
- `422`: semantically invalid configuration or command fields.
- `503`: dependency or collection source is unavailable.

## Security rules

- Admin routes are not mounted on the public player listener.
- Browser clients never receive supervisor tokens, source credentials, or raw ingress headers.
- Backend authorization is mandatory even when the frontend hides a route.
- Cookie-based sessions require CSRF protection; CORS configuration is not authorization.
