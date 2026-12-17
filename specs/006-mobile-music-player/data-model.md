# Data Model

Client-side view models; all data comes from existing endpoints (`apps/player/src/services/playerApi.ts`).

## Guest Session
- `privileges: Privilege[]` — `stop`, `forward`, `volume`, `queuing`, `queue_visibility`, `queue_operations`.
- Gating: `queuing` → search-add box; `queue_visibility` → queue; `forward` → previous/next; `stop` → play/stop; `volume` → volume bar; `queue_operations` → per-item move/remove (existing).

## Playback State (`MaState`)
- `connection.status`: unconfigured | connecting | connected | unavailable | auth_failed. Controls enabled only when `connected`.
- `player`: `state` (playing | paused | idle), `volume` 0–100, `muted`.
- `track`: `title`, `artist`, `album`, `duration`, `position_seconds`; `null` → empty state.

## Queue Item
- `queue_item_id`, `position`, `title`, `artist`. Empty list when `queue_visibility` is missing (backend-enforced).

## Search Item
- `uri`, `title`, `artist`; added via `add_to_queue` (`mode`: `end` | `next`).

## State transitions
- Play/stop button: `playing` → action `stop`; otherwise → action `play`.
- Socket drop → offline banner, controls disabled → reconnect → refetch state → enabled.
