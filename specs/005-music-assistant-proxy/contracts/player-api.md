# Contract: Player API (guest-facing)

All endpoints require the device access-token cookie (feature 004). Invalid token or missing privilege ⇒
HTTP 200 with a no-op/empty body (never touches MA). Malformed bodies ⇒ 422.

## Actions — `POST /api/v1/player/actions`
Request: `{"action": "<name>", "params": {...}}`

| action | params | privilege |
|--------|--------|-----------|
| `play`, `pause`, `stop` | – | `stop` |
| `next`, `previous` | – | `forward` |
| `shuffle` | `enabled` boolean | `stop` |
| `repeat` | `mode` = `off`\|`one`\|`all` | `stop` |
| `seek` | `position_seconds` | `forward` |
| `set_volume` | `volume` 0–100 | `volume` |
| `add_to_queue` | `uri`, `mode` = `next`\|`end` | `queuing` |
| `remove_item` | `queue_item_id` | `queue_operations` |
| `clear_queue` | – | `queue_operations` |
| `move_item` | `queue_item_id`, `new_position` | `queue_operations` |

Response: `{"applied": true|false, "status": "ok"|"unavailable"|"error", "message"?: "..."}`
`applied:false, status:"ok"` is returned for denial (indistinguishable from other no-ops).

## Information
- `GET /api/v1/player/state` → `{connection, player, track, queue}`; `queue` is `[]` without `queue_visibility`; everything null/empty without a valid token.
- `GET /api/v1/player/queue` (`queue_visibility`) → `{"items": [QueueItem]}`, empty when denied.
- `GET /api/v1/player/search?q=` (`queuing`) → `{"tracks": [], "albums": [], "playlists": []}`, empty when denied.

## WebSocket — `/api/v1/playback/ws` (existing)
- Server → client on connect and on change: `{"type":"state", ...}` (same shape as `GET state`, filtered by privileges) and `{"type":"connection","status":"..."}`.
- Client → server: `{"type":"action","id":"<client id>","action":"...","params":{...}}`; reply `{"type":"result","id":"...", ...ActionResult}`.
- Privileges are re-checked per message; revoked token ⇒ socket closed.
