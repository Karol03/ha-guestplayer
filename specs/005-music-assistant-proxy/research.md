# Research: Music Assistant Proxy Backend

## R1. Where MA credentials live
- **Decision**: add-on options `ma_url` (str) and `ma_token` (password) in `config.yaml`; the `run` script exports them as `GUESTPLAYER_MA_URL` / `GUESTPLAYER_MA_TOKEN`.
- **Rationale**: user requirement; Supervisor stores options securely and never exposes them to guests.
- **Alternatives**: admin-panel form + DB (rejected: secret storage in SQLite, contradicts requirement).
- **Missing/invalid options**: backend starts, MA status = `unconfigured`; all actions no-op, info empty.

## R2. MA client protocol
- **Decision**: MA native WebSocket API (`ws(s)://<host>:8095/ws`): JSON commands `{message_id, command, args}`, replies matched by `message_id`, server pushes events. Authenticate with the long-lived token via the `auth` command (MA schema ≥ 28), falling back to none if the server reports auth is not required.
- **Rationale**: spec says MA exposes its real-time interface; this is it.
- **Alternatives**: MA REST/HA integration (no events), HA media_player entities (no queue ops).
- **To verify at implementation**: exact command names against the MA version in use (expected: `player_queues/play_pause`, `next`, `previous`, `seek`, `items`, `play_media`, `delete_item`, `clear`, `move_item`; `players/cmd/volume_set`; `music/search`). Isolate them in one mapping table so version drift is a one-file fix.

## R3. Authorization model
- **Decision**: reuse invitation privileges from feature 004; add `queuing`, `queue_visibility`, `queue_operations`. Map: play/pause/stop→`stop`; next/previous/seek→`forward`; volume/mute→`volume`; add + search→`queuing`; read queue→`queue_visibility`; remove/clear/move→`queue_operations`. Token re-verified on every request and WS message (no caching), per 004.
- **Denial**: verified-token failure or missing privilege ⇒ action returns success-shaped no-op *without calling MA* and the response carries `applied: false`; info endpoints return empty structures (`{"items": []}`, null track). Rationale: user requirement; avoids revealing capability to unprivileged guests. Constitution's "no success-shaped responses for invalid input" is respected because this is an authorization policy, not invalid input; `applied:false` keeps it observable and testable.
- **Alternatives**: 403 (rejected by requirement).

## R4. State fan-out
- **Decision**: backend caches latest MA player + queue state; each WS client gets a state view filtered by its privileges (queue omitted without `queue_visibility`). Per-client bounded `asyncio.Queue`; overflow drops the client's backlog and sends a fresh snapshot.
- **Rationale**: isolation (FR-014), cheap snapshot on connect (FR-004).

## R5. Reconnect
- **Decision**: exponential backoff 1 s → 30 s cap with jitter; on reconnect re-auth, re-subscribe, refetch state, broadcast status. Commands while disconnected: `applied:false` with `status:"unavailable"` for authorized guests (spec User Story 4), no queuing.

## R6. Target player
- **Decision**: single default target = first available MA player unless pinned later; per-player guest restriction (FR-012) deferred, noted in spec as out of the requested scope.
