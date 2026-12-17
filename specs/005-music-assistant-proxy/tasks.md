# Tasks: Music Assistant Proxy Backend

**Input**: `specs/005-music-assistant-proxy/` (plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md)

**Prerequisites**: plan.md, spec.md. Denial semantics follow plan.md (no-op / empty, `applied:false`), superseding spec FR-006/FR-007/SC-007 for authorization failures only.

**Tests**: Required by plan.md (Constitution II): unit, contract, integration with a fake MA WebSocket server; Vitest for the player app.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: parallelizable (different files, no incomplete dependencies)
- **[Story]**: US1 playback control, US2 live state, US3 search/queue, US4 resilience

## Phase 1: Setup

- [X] T001 Add explicit `websockets` dependency to `backend/pyproject.toml`
- [X] T002 [P] Add `ma_url` (`url?`) and `ma_token` (`password?`) options and schema to `config.yaml` per `contracts/addon-options.md`
- [X] T003 [P] Export `GUESTPLAYER_MA_URL` / `GUESTPLAYER_MA_TOKEN` via `bashio::config` in `rootfs/etc/services.d/guestplayer/run` (skip empty values; never echo the token)
- [X] T004 [P] Document the new options in `README.md`

## Phase 2: Foundational (blocks all stories)

- [X] T005 Add migration `backend/migrations/versions/0005_queue_privileges.py` widening `invitation_privileges.privilege` to include `queuing`, `queue_visibility`, `queue_operations` (rebuild table only if a CHECK constraint exists; existing rows unchanged) per `data-model.md` (`invitation_privileges.privilege`)
- [X] T006 [P] Accept the three new privilege names in the allowed list in `backend/app/services/invitations.py` per `data-model.md` (`invitation_privileges.privilege`)
- [X] T007 [P] Add the three privileges as checkboxes in `apps/admin/src/components/InvitationGenerator.tsx`
- [X] T008 [P] Unit test migration 0005 and new privilege validation in `backend/tests/unit/test_invitations.py`
- [X] T009 Implement MA options loading (URL normalized to `/ws`, secret never serialized/logged, `unconfigured` when empty) per `data-model.md` (`MusicAssistantOptions`) in `backend/app/services/music_assistant.py`
- [X] T010 Implement MA WS client core in `backend/app/services/music_assistant.py`: connect, `auth` with token, `message_id` request/response matching with timeout, event dispatch, status per `data-model.md` (`MusicAssistantConnection.status`); command names isolated in one mapping table (research R2)
- [X] T011 [P] Create fake MA WebSocket server fixture (auth, commands, push events, controllable drop/restart) in `backend/tests/conftest.py`
- [X] T012 Add soft-deny helper next to `require_player` in `backend/app/auth/session.py` returning device or None, and `has_privilege(device, privilege)` (token re-verified every call)
- [X] T013 Create `backend/app/services/ma_proxy.py` skeleton: privilege map per `data-model.md` (Privilege map), `ActionResult` per `data-model.md` (`ActionResult.status`, `ActionResult.applied`), state cache, default target player (first available, research R6)
- [X] T014 Wire MA connection startup/shutdown in `backend/app/main.py` lifespan; ensure token never appears in logs (FR-013)
- [X] T015 [P] Unit test options parsing, secret non-leakage and auth handshake in `backend/tests/unit/test_music_assistant_client.py`

**Checkpoint**: connection foundation and privileges ready.

## Phase 3: User Story 1 - Control playback (P1) 🎯 MVP

**Goal**: authorized play/pause/stop/next/previous/seek/volume reach MA; unauthorized are no-ops that never reach MA.
**Independent test**: with fake MA and a device token holding `stop`, POST `play` → MA receives command; without privilege → `applied:false`, MA receives nothing.

- [X] T016 [P] [US1] Unit test authorization matrix (each action × privilege allowed/denied/invalid token) in `backend/tests/unit/test_ma_proxy_authorization.py`
- [X] T017 [P] [US1] Contract test `POST /api/v1/player/actions` (200 no-op on denial, 422 malformed, `applied/status` shape) in `backend/tests/contract/test_player_actions.py`
- [X] T018 [US1] Implement playback actions (`play`, `pause`, `stop`, `next`, `previous`, `seek`, `set_volume`, `mute`) with privilege checks and `error` result on MA rejection/timeout in `backend/app/services/ma_proxy.py`
- [X] T019 [US1] Add `POST /api/v1/player/actions` with request validation (volume 0–100, seek ≥ 0) in `backend/app/api/v1/player.py` and route wiring in `backend/app/main.py`
- [X] T020 [P] [US1] Add actions client and hide controls lacking privilege in `apps/player/src/services/playerApi.ts` and `apps/player/src/components/PlaybackControls.tsx`
- [X] T021 [P] [US1] Vitest for privilege-based control visibility in `apps/player/src/App.test.tsx`

## Phase 4: User Story 2 - Live playback state (P1)

**Goal**: all player apps see MA state in real time, filtered by privileges.
**Independent test**: change state in fake MA → connected WS clients receive `state` within 2 s; new client gets snapshot on connect.

- [X] T022 [P] [US2] Contract test `GET /api/v1/player/state` (empty without token, `queue: []` without `queue_visibility`) in `backend/tests/contract/test_player_state.py`
- [X] T023 [P] [US2] Integration test fan-out to multiple clients and snapshot on connect, slow-client isolation in `backend/tests/integration/test_ma_state_fanout.py`
- [X] T024 [US2] Implement state cache updates from MA events (playback, track, progress, queue, volume, availability) per `data-model.md` (`Player.state`, `Player.volume`, `Player.available`, `QueueItem.position`) in `backend/app/services/ma_proxy.py`
- [X] T025 [US2] Implement per-client privilege-filtered state view and bounded per-client queue with overflow → drop backlog + fresh snapshot (FR-014, research R4) in `backend/app/services/ma_proxy.py`
- [X] T026 [US2] Add `GET /api/v1/player/state` in `backend/app/api/v1/player.py`
- [X] T027 [US2] Extend `/api/v1/playback/ws` in `backend/app/main.py`: send `state` and `connection` messages, handle client `action` messages with `result` replies, re-check token per message and close on revocation, reject malformed/oversized messages (FR-007)
- [X] T028 [P] [US2] Update `apps/player/src/services/playbackSocket.ts` and `apps/player/src/components/NowPlaying.tsx` to render live state and connection status
- [X] T029 [P] [US2] Update WS contract test in `backend/tests/contract/test_playback_websocket.py`

## Phase 5: User Story 3 - Search and queue (P2)

**Goal**: guests with privileges search, add, view, remove, clear and reorder queue.
**Independent test**: with `queuing`+`queue_visibility`+`queue_operations`, search → add → item visible → remove/move/clear reflected in fake MA.

- [X] T030 [P] [US3] Contract tests for `GET /player/queue`, `GET /player/search`, and queue actions in `backend/tests/contract/test_player_queue_search.py`
- [X] T031 [P] [US3] Integration test queue journey against fake MA in `backend/tests/integration/test_ma_queue_journey.py`
- [X] T032 [US3] Implement `search`, `add_to_queue` (`next`|`end`), `get_queue` in `backend/app/services/ma_proxy.py` (`queuing`, `queue_visibility`), mapping items to `QueueItem` per `data-model.md` (`QueueItem.queue_item_id`, `QueueItem.image_ref`, `QueueItem.added_by`)
- [X] T033 [US3] Implement `remove_item`, `clear_queue`, `move_item` (`queue_operations`) in `backend/app/services/ma_proxy.py`
- [X] T034 [US3] Add `GET /api/v1/player/queue` and `GET /api/v1/player/search` returning empty structures when denied in `backend/app/api/v1/player.py`
- [X] T035 [P] [US3] Add search UI and queue view (shown only with matching privileges) in `apps/player/src/components/QueueView.tsx`, `apps/player/src/pages/PlayerPage.tsx`, `apps/player/src/services/playerApi.ts`
- [X] T036 [P] [US3] Vitest for queue/search visibility in `apps/player/src/App.test.tsx`

## Phase 6: User Story 4 - Resilience (P2)

**Goal**: automatic recovery and visible connection health.
**Independent test**: drop fake MA → status `unavailable`; restart → resync within 30 s with no backend restart.

- [X] T037 [P] [US4] Unit test backoff (1 s → 30 s cap, jitter), `auth_failed` slow retry (60 s) in `backend/tests/unit/test_music_assistant_reconnect.py`
- [X] T038 [P] [US4] Integration test outage/recovery, commands during outage return `applied:false,status:"unavailable"` for authorized guests, `unconfigured` behavior in `backend/tests/integration/test_ma_resilience.py`
- [X] T039 [US4] Implement reconnect loop with exponential backoff + jitter, re-auth, re-subscribe, state refetch, `last_synced_at` per `data-model.md` (`MusicAssistantConnection.retry_delay`, `MusicAssistantConnection.last_synced_at`) in `backend/app/services/music_assistant.py`
- [X] T040 [US4] Broadcast `connection` status changes to clients and fail commands fast when disconnected (no queuing) in `backend/app/services/ma_proxy.py`
- [X] T041 [P] [US4] Expose MA connection status (no secrets) in `backend/app/services/health.py` and `backend/app/api/v1/admin_health.py`; show in `apps/admin/src/components/HealthSummary.tsx`
- [X] T042 [P] [US4] Show "playback unavailable" state in `apps/player/src/components/NowPlaying.tsx`

## Phase 7: Polish

- [ ] T043 [P] Verify against the real MA version and fix command-name mapping (research R2) in `backend/app/services/music_assistant.py`
- [X] T044 [P] Update `spec.md` assumptions/FR-006/FR-007/SC-007/FR-012 to match denial semantics and add-on options (plan.md note)
- [X] T045 Run quality gates from `quickstart.md`: `ruff check .`, `pytest tests -q`, `npx vitest run`, `npx tsc --noEmit`
- [ ] T046 Walk through `quickstart.md` manual scenarios 1–7

## Dependencies

- Setup → Foundational → stories. US1 and US2 (both P1) share `ma_proxy.py`; do US1 first (MVP), then US2. US3 depends on US2's state/queue cache. US4 depends only on Foundational but is best after US2.
- Within a story: tests → service → API → frontend.

## Parallel examples

- Setup: T002, T003, T004 together.
- Foundational: T006, T007, T008, T011, T015 together after T005/T010.
- US1: T016, T017 together; T020, T021 after T019.
- US3: T030, T031 together; T035, T036 together.

## Implementation strategy

MVP = Phases 1–3 (US1): config, connection, authorized playback control. Then US2 for live state, US3 for queue/search, US4 for resilience; finish with polish.

## Phase 8: Convergence

- [X] T047 Add `shuffle` and `repeat` actions (privilege `stop`, validated params, MA command mapping in `MA_COMMANDS`, `PLAYER_ACTIONS`, `contracts/player-api.md`) with unit/contract tests per FR-002 (missing)
- [X] T048 Log MA connection status transitions and successful/failed command outcomes (action name and result only, no secrets) in `backend/app/services/music_assistant.py` and `backend/app/services/ma_proxy.py`, with a test asserting no token in logs, per FR-013 (partial)
- [X] T049 Add a mute/unmute control to `apps/player/src/components/PlaybackControls.tsx` (gated by `volume` privilege) with Vitest coverage per FR-002 (partial)
- [ ] T050 Verify command-name mapping against the real Music Assistant version and record the result per T043 / research R2 (partial)
- [ ] T051 Walk through `quickstart.md` manual scenarios 1-7 and record results per T046 / SC-001..SC-007 (partial)
