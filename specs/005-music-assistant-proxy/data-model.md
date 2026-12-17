# Data Model

## Persisted (SQLite)
**invitation_privileges** (existing: `invitation_id`, `privilege`): allowed `privilege` values extended from
`stop|forward|volume` to also include `queuing|queue_visibility|queue_operations`. Migration `0005` only
widens validation (no schema change if no CHECK constraint exists; otherwise rebuild the table). Existing rows unchanged.

## Configuration (not persisted by the app)
**MusicAssistantOptions**: `ma_url` (http/https/ws/wss URL, normalized to `/ws`), `ma_token` (secret, never serialized or logged).

## In-memory
- **MusicAssistantConnection**: `status` (`unconfigured|connecting|connected|unavailable|auth_failed`), `last_synced_at`, `retry_delay`.
- **Player**: `player_id`, `name`, `available`, `state` (`playing|paused|idle`), `volume` (0–100), `muted`, `current_track`.
- **QueueItem**: `queue_item_id`, `position`, `title`, `artist`, `album`, `duration`, `image_ref`, `added_by` (nullable).
- **Action**: `{name, params}` mapped to a required privilege (see below).
- **ActionResult**: `{applied: bool, status: ok|unavailable|denied_silent|error, error?}`; `denied_silent` is never distinguished from `ok` to the guest beyond `applied:false`.

## Privilege map
| Action | Privilege |
|--------|-----------|
| play, pause, stop | `stop` |
| next, previous, seek | `forward` |
| set_volume, mute | `volume` |
| search, add_to_queue | `queuing` |
| get_queue (and queue in state) | `queue_visibility` |
| remove_item, clear_queue, move_item | `queue_operations` |

## State transitions
Connection: `connecting → connected ⇄ unavailable` (backoff), `connecting → auth_failed` (stop retrying fast; retry slow 60 s), `unconfigured` terminal until restart.
