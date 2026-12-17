# Tasks: Device Access Token

**Input**: Design documents from `/specs/004-device-access-token/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/access-token.md, quickstart.md

**Tests**: Included — the constitution (Principle II) requires focused automated tests for every behavior change.

**Reconciliation note**: plan.md supersedes parts of spec.md (GET `/invitation?token=` redemption, device name from `User-Agent`, 64-byte token delivered via `gp_access` cookie). Tasks follow plan.md, research.md and contracts/access-token.md.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1 = redeem invitation, US2 = use player with token and privileges, US3 = revocation and expiry

## Path Conventions

Web app: `backend/app/`, `backend/tests/`, `apps/player/src/`, `e2e/player/` (per plan.md).

---

## Phase 1: Setup

- [X] T001 Review existing player auth in `backend/app/auth/session.py`, `backend/app/auth/dependencies.py`, `backend/app/services/invitations.py` (`authorize_device`, `require_device_access`) and `backend/app/main.py` to list every call site to migrate, noting them at the top of the PR description
- [X] T002 [P] Review existing test fixtures in `backend/tests/` (contract/integration `X-Device-Key`/`X-HA-User` usage) to plan migration to cookie-based auth

---

## Phase 2: Foundational (Blocking Prerequisites)

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T003 Create migration `backend/migrations/versions/0004_device_access_tokens.py` adding `devices.token_hash` (TEXT UNIQUE NULL), `devices.token_issued_at`, `devices.last_seen_at` (NULL) and unique index `idx_devices_token_hash`, per `data-model.md` Device.token_hash, Device.token_issued_at, Device.last_seen_at
- [X] T004 [P] Update the `Device` model in `backend/app/models/entities.py` with `token_hash`, `token_issued_at`, `last_seen_at` per `data-model.md` Device fields
- [X] T005 [P] Extend `backend/tests/integration/test_migration_lifecycle.py` to assert migration 0004 upgrades cleanly, keeps legacy rows (NULL `token_hash`) and creates `idx_devices_token_hash`
- [X] T006 Create `backend/app/services/access_tokens.py` with token primitives: `generate_token()` (`secrets.token_urlsafe(64)`), `hash_token()` (SHA-256 hex), `sanitize_device_name()` (strip control chars, trim, truncate to 64, empty → `Unknown device`, per `data-model.md` Device.name), `generate_device_key()` (short server-side id per `data-model.md` Device.key)
- [X] T007 [P] Unit tests for token generation/hash/name sanitization/key generation in `backend/tests/unit/test_access_tokens.py`
- [X] T008 Add in-memory per-IP sliding-window failure limiter (e.g. 10 failures / 5 min, exposes `Retry-After`) to `backend/app/services/access_tokens.py`
- [X] T009 [P] Unit tests for the rate limiter (window expiry, per-IP isolation, reset) in `backend/tests/unit/test_access_tokens.py`
- [X] T010 Add shared token verification in `backend/app/auth/session.py`: `COOKIE_NAME = "gp_access"`, `verify_access_token(conn, raw_token)` that hashes and joins `devices` + `invitations` checking `devices.active=1`, `invitations.active=1`, `start_at <= now < end_at`, returning device id, name and privileges (no caching); never logs tokens

**Checkpoint**: Schema, token primitives, limiter and verifier ready

---

## Phase 3: User Story 1 - Redeem an invitation for an access token (Priority: P1) 🎯 MVP

**Goal**: `GET /invitation?token=...` registers a device and issues the access token cookie.

**Independent Test**: Create a valid invitation, call `/invitation?token=`, get 303 + `gp_access` cookie, device listed under the invitation and usage_count +1; every invalid case yields identical 404.

### Tests for User Story 1

- [X] T011 [P] [US1] Contract tests for `GET /invitation` in `backend/tests/contract/test_invitation_redemption.py`: success 303 with `Location: /`, cookie flags `HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age`, `Cache-Control: no-store`, no token in body; identical 404 for missing/unknown/inactive/not-started/expired/exhausted; rate-limited 404 with `Retry-After`; valid cookie for same invitation → 303 without new device/usage; different invitation → new device and replaced cookie
- [X] T012 [P] [US1] Concurrency test in `backend/tests/integration/test_concurrency.py`: concurrent redemptions with one use left → exactly one 303 and usage never exceeds limit (SC-003)
- [X] T013 [P] [US1] Integration test in `backend/tests/integration/test_invitation_redemption_journey.py`: only `token_hash` persisted, device name from sanitized `User-Agent`, device visible in admin devices list with name and key linked to its invitation (FR-012), and no plaintext tokens in captured logs

### Implementation for User Story 1

- [X] T014 [US1] Implement atomic `redeem_invitation(conn, invitation_token, user_agent)` in `backend/app/services/access_tokens.py`: `BEGIN IMMEDIATE`, guarded `UPDATE invitations SET usage_count=usage_count+1 WHERE ... active=1 AND usage_count<usage_limit AND start/end window`, insert device (`name`, `key`, `token_hash`, `token_issued_at`) in the same transaction; returns raw token and seconds until `end_at`, or a single generic failure
- [X] T015 [US1] Create `backend/app/api/v1/invitation.py` with public `GET /invitation`: apply rate limiter (record failures only), skip redemption if the request's cookie is valid for the same invitation, call `redeem_invitation`, respond 303 `Location: /` with `gp_access` cookie and `Cache-Control: no-store`; all failures return the generic 404 page
- [X] T016 [US1] Register the invitation router (outside `/api/v1` prefix) in `backend/app/api/router.py` / `backend/app/main.py`
- [X] T017 [US1] Add a generic 404 page response helper (status 404, generic body, optional `Retry-After`) used by `/invitation` and player gating, in `backend/app/api/errors.py`
- [X] T018 [US1] Ensure the admin devices list in `backend/app/api/v1/admin_invitations.py` returns device name and key (never `token_hash`) per FR-012, and that logging in redemption paths records only device id and generic reasons

**Checkpoint**: Redemption works end-to-end and is independently testable (MVP)

---

## Phase 4: User Story 2 - Use the player with an access token (Priority: P1)

**Goal**: Player pages, API and WebSocket require a valid token and enforce invitation privileges.

**Independent Test**: With tokens from invitations of differing privileges, permitted commands succeed, others get 403, and no/invalid token is refused (404 pages, 401 API, WS close 4401).

### Tests for User Story 2

- [X] T019 [P] [US2] Update `backend/tests/contract/test_player_api.py` to cookie auth: 401 `{"error":{"code":"unauthorized","message":"access denied"}}` without/with malformed/unknown cookie; `GET /api/v1/session` returns device name and privileges; collection/playback routes require token; `X-Device-Key`/`X-HA-User` no longer authenticate
- [X] T020 [P] [US2] Contract tests in `backend/tests/contract/test_playback_commands_privileges.py`: each command maps to its privilege (stop→`stop`, forward→`forward`, volume→`volume`, enqueue→`queuing`, queue read→`queue_visibility`, queue edit→`queue_operations`); missing privilege → 403 `{"error":{"code":"forbidden","message":"privilege not granted"}}`; permitted → 200 (SC-005)
- [X] T021 [P] [US2] Update `backend/tests/contract/test_playback_websocket.py`: handshake without valid cookie closes 4401; valid cookie connects; inbound commands are privilege-checked and re-verified
- [X] T022 [P] [US2] Test in `backend/tests/integration/test_player_journey.py` that `GET /` and player assets return 404 without a token and serve `index.html` with one; `/api/v1/health` stays public

### Implementation for User Story 2

- [X] T023 [US2] Implement `require_player(request, privilege=None)` dependency in `backend/app/auth/session.py` (reads `gp_access`, uses `verify_access_token`, 401/403 error shapes per contract, updates `last_seen_at` at most once per minute)
- [X] T024 [US2] Add the command→privilege map and enforcement in `backend/app/api/v1/player.py` for `POST /api/v1/playback/commands`; apply `require_player` to `/session`, `/collection`, `/collection/{id}`, `/playback`; add `GET /api/v1/session`
- [X] T025 [US2] Verify the cookie at WebSocket handshake (close 4401) and re-verify and privilege-check each inbound command in `backend/app/api/v1/playback_ws.py`
- [X] T026 [US2] Replace the `StaticFiles` mount at `/` in `backend/app/main.py` with a gated handler serving `index.html` and assets only for a valid token, otherwise the generic 404 page; keep `/invitation` and `/api/v1/health` public and `/admin` unchanged
- [X] T027 [US2] Remove legacy `POST /api/v1/devices/authorize`, `authorize_device`, `require_device_access` and `X-Device-Key`/`X-HA-User` player auth from `backend/app/services/invitations.py`, `backend/app/auth/dependencies.py` and `backend/app/api/dependencies.py`; update affected tests in `backend/tests/unit/test_invitations.py`, `backend/tests/contract/test_admin_invitations_api.py`, `backend/tests/integration/test_admin_invitations_journey.py`, `backend/tests/integration/test_ten_clients.py`, `backend/tests/integration/test_websocket_realtime.py`
- [X] T028 [P] [US2] Update `apps/player/src/services/apiClient.ts`, `apps/player/src/services/playerApi.ts` and `apps/player/src/services/playbackSocket.ts` to drop the device-key header and use same-origin cookies (`credentials: "same-origin"`); update `apps/player/src/App.test.tsx`
- [X] T029 [P] [US2] Update shared contract types in `packages/shared/src/contracts.ts` for the `session` response and removed authorize endpoint; adjust usages in `apps/admin/src/services/adminApi.ts` if affected

**Checkpoint**: Player usable only with a valid token; privileges enforced

---

## Phase 5: User Story 3 - Revocation and expiry take effect (Priority: P2)

**Goal**: Deactivated devices/invitations and ended invitations are refused immediately, and the guest is told access ended.

**Independent Test**: Issue a token, deactivate device (separately invitation / pass end date) and verify the next request is refused.

### Tests for User Story 3

- [X] T030 [P] [US3] Integration tests in `backend/tests/integration/test_access_revocation.py`: device deactivated, invitation deactivated, invitation `end_at` passed, and invitation not yet started each cause 401/404/WS 4401 on the very next request with no caching (SC-004)
- [X] T031 [P] [US3] Playwright journeys in `e2e/player/player.spec.ts`: no-token 404, redeem via `/invitation?token=` then player loads, admin revokes → player shows access-ended message and can redeem a new invitation
- [X] T032 [P] [US3] Vitest in `apps/player/src/App.test.tsx` for the access-ended state shown on 401 responses

### Implementation for User Story 3

- [X] T033 [US3] Confirm `verify_access_token` in `backend/app/auth/session.py` evaluates device, invitation active and window on every call (no cache) and make existing admin deactivate paths in `backend/app/api/v1/admin_invitations.py` require no additional invalidation step
- [X] T034 [US3] Close open WebSockets/refuse next command for revoked devices via per-command re-verification in `backend/app/api/v1/playback_ws.py`
- [X] T035 [US3] Add an "access ended" state in `apps/player/src/App.tsx` / `apps/player/src/pages/PlayerPage.tsx` shown on 401 from API/WebSocket, explaining the guest may redeem a new invitation

**Checkpoint**: All stories independently functional

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T036 [P] Update `README.md` and project docs for the new invitation/cookie flow, HTTPS requirement for `Secure` cookies, and the link-prefetcher GET caveat from `research.md`
- [X] T037 [P] Update `e2e/security/redaction.spec.ts` to assert invitation and access tokens never appear in logs or admin lists in full
- [X] T038 Check `rootfs/etc/nginx/nginx.conf` forwards `Cookie`/`Set-Cookie` and `/invitation` to the backend for the player port
- [X] T039 Run `ruff check backend`, `cd backend; python -m pytest tests -q`, `npx vitest run`, `npx tsc --noEmit`, `npx playwright test e2e/player` and fix failures caused by this change
- [X] T040 Run the manual scenarios in `quickstart.md`

---

## Dependencies & Execution Order

- Setup → Foundational (blocks all stories) → US1 → US2 → US3 → Polish.
- US1 needs T003–T010. US2 needs the verifier (T010) and a way to obtain tokens (US1 redemption, or direct DB-inserted device in tests, so US2 tests can run independently). US3 builds on US2 verification and player UI.
- Within a story: tests first (must fail), then services, endpoints, integration.
- T027 (legacy removal) must follow T023–T026.

## Parallel Opportunities

- Foundational: T004, T005, T007, T009 in parallel after their targets exist.
- US1 tests T011–T013 in parallel; US2 tests T019–T022 in parallel; US2 frontend T028–T029 parallel with backend work.
- US3 tests T030–T032 in parallel.

```text
Task: "Contract tests for GET /invitation in backend/tests/contract/test_invitation_redemption.py"
Task: "Concurrency test in backend/tests/integration/test_concurrency.py"
Task: "Redemption journey test in backend/tests/integration/test_invitation_redemption_journey.py"
```

## Implementation Strategy

1. MVP: Phases 1–3 (redemption issues a working token cookie).
2. Add US2 (gating and privileges) — required before release since the player is otherwise open.
3. Add US3 (revocation UX and tests), then polish.

---

## Phase 7: Convergence

- [X] T041 Enforce and test the `queuing`, `queue_visibility` and `queue_operations` privileges: no player route or command currently maps to them (`COMMAND_PRIVILEGES` in `backend/app/main.py` covers only stop/forward/volume), so add the mapping where queue behavior exists, or document in `contracts/access-token.md` that these privileges are reserved until a queue feature ships, and extend `backend/tests/contract/test_playback_commands_privileges.py` accordingly per US2/AC2, SC-005, T020 (partial)

---

## Phase 8: Convergence

- [X] T042 Create `backend/tests/integration/test_invitation_redemption_journey.py` covering device name from sanitized `User-Agent`, device listed with name and key linked to its invitation, and a `caplog` assertion that neither the invitation token nor the raw access token appears in logs per T013, FR-012, Edge Cases (missing)
- [X] T043 Extend `e2e/security/redaction.spec.ts` to redeem an invitation and assert the invitation token and full access token never appear in admin invitation/device lists per T037, Edge Cases (partial)

---

## Phase 9: Convergence

- [X] T044 Close or stop broadcasting to open player WebSockets whose device was deactivated, whose invitation was deactivated, or whose invitation ended: `playback_socket` in `backend/app/main.py` re-verifies only on inbound messages, so a revoked idle client keeps receiving `playback.snapshot` broadcasts; re-verify before each send (or periodically within 5 s) and close with 4401, with a test in `backend/tests/integration/test_access_revocation.py` per US3/AC1-AC2, FR-008, SC-004, T034 (partial)
- [X] T045 Remove the legacy `x-ha-user` from the CORS `allow_headers` list in `backend/app/main.py` since player auth by that header was retired per T027, plan: legacy auth replaced (unrequested)
