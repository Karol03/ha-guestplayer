---

description: "Executable task list for the Home Assistant Music Player Add-on"
---

# Tasks: Home Assistant Music Player Add-on

**Input**: Design documents from `specs/001-home-assistant-addon/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`, and
`quickstart.md`

**Organization**: Tasks are grouped by user story so each story can be implemented and validated
as an independent increment after the shared foundation is complete.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Create the empty monorepo structure and reproducible development tooling.

- [X] T001 Create the root npm workspace manifest and scripts in `package.json` for install, typecheck, test, build, and end-to-end validation
- [X] T002 [P] Create the backend package metadata and dependency configuration in `backend/pyproject.toml` for Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic, pytest, and HTTPX
- [X] T003 [P] Create the shared TypeScript contract package in `packages/shared/package.json`, `packages/shared/tsconfig.json`, and `packages/shared/src/index.ts`
- [X] T004 [P] Scaffold the empty mobile player application in `apps/player/package.json`, `apps/player/tsconfig.json`, `apps/player/vite.config.ts`, and `apps/player/src/main.tsx`
- [X] T005 [P] Scaffold the empty administrator application in `apps/admin/package.json`, `apps/admin/tsconfig.json`, `apps/admin/vite.config.ts`, and `apps/admin/src/main.tsx`
- [X] T006 [P] Configure repository-wide TypeScript, Vitest, Playwright, and vanilla CSS tooling in `tsconfig.json`, `vitest.config.ts`, `playwright.config.ts`, and `apps/*/src/styles/tokens.css`
- [X] T007 [P] Create the Home Assistant add-on packaging skeleton in `config.yaml`, `Dockerfile`, `repository.yaml`, and `rootfs/`
- [X] T008 [P] Add initial backend, frontend, end-to-end, and generated-file ignore rules in `.gitignore`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Implement shared persistence, authorization boundaries, API plumbing, event recording,
and test fixtures. No user story work can begin until this phase is complete.

- [ ] T009 Configure the FastAPI application factory, listener modes, health probe, and dependency injection in `backend/app/main.py` and `backend/app/api/router.py`
- [ ] T010 Configure SQLite under `/data` with WAL, foreign keys, busy timeout, session lifecycle, and Alembic migration bootstrap in `backend/app/db/engine.py`, `backend/app/db/session.py`, `backend/alembic.ini`, and `backend/migrations/env.py`
- [ ] T011 Define SQLAlchemy models, Pydantic schemas, enum constraints, singleton constraints, and protected-field handling in `backend/app/models/entities.py` and the initial migration `backend/migrations/versions/0001_initial_schema.py`, citing `data-model.md` fields `MusicSource.id`, `MusicSource.location`, `MusicSource.credentials_reference`, `MusicSource.enabled`, `MusicSource.last_validated_at`, `MusicSource.validation_status`, `MusicCollectionItem.id`, `MusicCollectionItem.kind`, `MusicCollectionItem.parent_id`, `MusicCollectionItem.title`, `MusicCollectionItem.searchable_text`, `MusicCollectionItem.duration_seconds`, `MusicCollectionItem.source_reference`, `MusicCollectionItem.availability`, `MusicCollectionItem.updated_at`, `PlaybackSession.id`, `PlaybackSession.track_id`, `PlaybackSession.status`, `PlaybackSession.position_seconds`, `PlaybackSession.position_at`, `PlaybackSession.volume`, `PlaybackSession.queue`, `PlaybackSession.revision`, `PlaybackSession.error_code`, `PlaybackSession.updated_at`, `AdministratorConfiguration.id`, `AdministratorConfiguration.allowed_admin_ids`, `AdministratorConfiguration.public_player_enabled`, `AdministratorConfiguration.guestplayer_hostname`, `AdministratorConfiguration.collection_refresh_interval`, `AdministratorConfiguration.updated_at`, `OperationalEvent.id`, `OperationalEvent.category`, `OperationalEvent.severity`, `OperationalEvent.message`, `OperationalEvent.details`, and `OperationalEvent.created_at`
- [ ] T012 Implement sanitized operational-event recording, allowlisted details, and bounded retention in `backend/app/services/events.py`, citing `data-model.md` fields `OperationalEvent.category`, `OperationalEvent.severity`, `OperationalEvent.message`, `OperationalEvent.details`, and `OperationalEvent.created_at`
- [ ] T013 Implement Home Assistant player authentication, ingress identity extraction, administrator allowlist checks, CSRF protection for cookie sessions, and fail-closed listener authorization in `backend/app/auth/dependencies.py`, `backend/app/auth/ingress.py`, and `backend/app/auth/session.py`
- [ ] T014 Implement versioned API error envelopes, request correlation, secret-redacting logging, and route registration in `backend/app/api/errors.py`, `backend/app/api/dependencies.py`, and `backend/app/api/v1/__init__.py`
- [ ] T015 Implement the authenticated WebSocket connection registry, bounded outgoing queues, slow-client closure, and listener-specific authorization in `backend/app/services/realtime.py`
- [ ] T016 Create deterministic backend fixtures for SQLite, authenticated player users, allowed and denied administrators, ingress headers, and isolated `/data` paths in `backend/tests/conftest.py`
- [ ] T017 [P] Create shared API and WebSocket TypeScript types for sessions, collection items, playback snapshots, commands, errors, and admin responses in `packages/shared/src/contracts.ts`, matching `contracts/http-api.md` and `contracts/websocket.md`
- [ ] T018 [P] Create the player and admin HTTP/WebSocket client transport helpers with relative `/api` routing and explicit `401`, `403`, `409`, `422`, and `503` handling in `apps/player/src/services/apiClient.ts` and `apps/admin/src/services/apiClient.ts`

**Checkpoint**: The repository has a runnable backend shell, migrated database, authorization
boundaries, shared contracts, and deterministic test fixtures.

---

## Phase 3: User Story 1 - Listen to music on mobile (Priority: P1) 🎯 MVP

**Goal**: An authorized household member can browse/search a collection, control playback, and
reconcile authoritative state after reconnecting.

**Independent Test**: With a seeded available collection, open the player as an authorized user,
find a track, start and control playback, observe state updates, disconnect, reconnect, and verify
the current server revision before issuing another command.

### Tests for User Story 1

- [ ] T019 [P] [US1] Add HTTP contract tests for player session, collection search/detail, playback snapshot, playback commands, and safe health routes in `backend/tests/contract/test_player_api.py`
- [ ] T020 [P] [US1] Add WebSocket contract tests for subscription snapshots, monotonic revisions, stale snapshots, reconnect reconciliation, and close codes in `backend/tests/contract/test_playback_websocket.py`
- [ ] T021 [P] [US1] Add integration tests for browse/search, play/pause/resume/stop/skip/seek/volume, unavailable tracks, and concurrent stale revisions in `backend/tests/integration/test_player_journey.py`
- [ ] T022 [P] [US1] Add player component tests for collection loading, touch controls, progress states, unavailable content, service errors, and reconnect rendering in `apps/player/src/**/*.test.tsx`

### Implementation for User Story 1

- [ ] T023 [P] [US1] Implement collection repository and search/detail service with pagination, normalized searchable text, parent relationships, availability filtering, and protected source references in `backend/app/services/collection.py`, citing `data-model.md` fields `MusicCollectionItem.id`, `MusicCollectionItem.kind`, `MusicCollectionItem.parent_id`, `MusicCollectionItem.title`, `MusicCollectionItem.searchable_text`, `MusicCollectionItem.duration_seconds`, `MusicCollectionItem.source_reference`, `MusicCollectionItem.availability`, and `MusicCollectionItem.updated_at`
- [ ] T024 [US1] Implement authoritative playback state transitions, expected-revision conflict handling, queue validation, progress anchoring, and command validation in `backend/app/services/playback.py`, citing `data-model.md` fields `PlaybackSession.track_id`, `PlaybackSession.status`, `PlaybackSession.position_seconds`, `PlaybackSession.position_at`, `PlaybackSession.volume`, `PlaybackSession.queue`, `PlaybackSession.revision`, `PlaybackSession.error_code`, and `PlaybackSession.updated_at`
- [ ] T025 [US1] Implement player session, collection, playback snapshot, command, and safe health endpoints in `backend/app/api/v1/player.py` according to `contracts/http-api.md`
- [ ] T026 [US1] Implement authenticated playback WebSocket subscribe, snapshot broadcast, revision-gap handling, and reconnect semantics in `backend/app/api/v1/playback_ws.py` according to `contracts/websocket.md`
- [ ] T027 [US1] Implement player session and collection API hooks, playback command state, revision-aware WebSocket subscription, reconnect fetch, and explicit error states in `apps/player/src/services/playerApi.ts` and `apps/player/src/services/playbackSocket.ts`
- [ ] T028 [US1] Build mobile player pages and components for collection browse/search, artist/album/track detail, queue, current track, progress, playback controls, volume, loading, empty, unavailable, and failure states in `apps/player/src/pages/PlayerPage.tsx`, `apps/player/src/components/CollectionBrowser.tsx`, `apps/player/src/components/NowPlaying.tsx`, and `apps/player/src/components/PlaybackControls.tsx`
- [ ] T029 [US1] Add responsive touch-first player styling for viewport widths from 320 CSS pixels in `apps/player/src/styles/player.css` and `apps/player/src/styles/responsive.css`
- [ ] T030 [US1] Add player routing, authenticated-session bootstrap, and public-origin route isolation in `apps/player/src/App.tsx` and `apps/player/src/main.tsx`
- [ ] T031 [US1] Add Playwright coverage for mobile browse-to-play, playback controls, two-client revision consistency, disconnect/reconnect, and public-origin absence of admin routes in `e2e/player/player.spec.ts`

**Checkpoint**: User Story 1 is independently usable and demonstrates the MVP value.

---

## Phase 4: User Story 2 - Configure the music service (Priority: P1)

**Goal**: An authorized administrator can configure and validate one music source, preserve the
last valid settings on failure, and refresh the collection for the player.

**Independent Test**: Through Home Assistant ingress as an allowed administrator, save a valid
source, refresh successfully, verify new player collection data, then submit an invalid source and
verify that the previous valid configuration remains active.

### Tests for User Story 2

- [ ] T032 [P] [US2] Add admin HTTP contract tests for redacted configuration, validation/save, refresh start/status, and unauthorized listener access in `backend/tests/contract/test_admin_config_api.py`
- [ ] T033 [P] [US2] Add integration tests for valid source persistence, unreachable-source rejection, last-valid preservation, refresh progress, and player collection visibility in `backend/tests/integration/test_configuration_journey.py`
- [ ] T034 [P] [US2] Add administrator component tests for ingress access states, redacted settings, validation errors, save success, refresh progress, and forbidden responses in `apps/admin/src/**/*.test.tsx`

### Implementation for User Story 2

- [ ] T035 [P] [US2] Implement music-source adapter interfaces, normalized location validation, reachability checks, credential references, and safe source errors in `backend/app/services/music_source.py`, citing `data-model.md` fields `MusicSource.location`, `MusicSource.credentials_reference`, `MusicSource.enabled`, `MusicSource.last_validated_at`, and `MusicSource.validation_status`
- [ ] T036 [US2] Implement administrator configuration service with singleton loading, administrator allowlist, player exposure, hostname, bounded refresh interval, transactional validation, and last-valid preservation in `backend/app/services/configuration.py`, citing `data-model.md` fields `AdministratorConfiguration.id`, `AdministratorConfiguration.allowed_admin_ids`, `AdministratorConfiguration.public_player_enabled`, `AdministratorConfiguration.guestplayer_hostname`, `AdministratorConfiguration.collection_refresh_interval`, and `AdministratorConfiguration.updated_at`
- [ ] T037 [US2] Implement collection refresh orchestration, progress state, atomic replacement/upsert behavior, malformed metadata handling, and refresh event recording in `backend/app/services/refresh.py`, citing `data-model.md` fields `MusicCollectionItem.id`, `MusicCollectionItem.kind`, `MusicCollectionItem.parent_id`, `MusicCollectionItem.title`, `MusicCollectionItem.searchable_text`, `MusicCollectionItem.duration_seconds`, `MusicCollectionItem.source_reference`, `MusicCollectionItem.availability`, and `MusicCollectionItem.updated_at`
- [ ] T038 [US2] Implement ingress-only administrator configuration and refresh endpoints with redaction, authorization, validation responses, and `202` refresh semantics in `backend/app/api/v1/admin_config.py` according to `contracts/http-api.md`
- [ ] T039 [US2] Wire ingress listener startup, player listener exposure, static bundle routing, and admin-route exclusion from the public listener in `backend/app/main.py` and `rootfs/etc/services.d/guestplayer/run`
- [ ] T040 [US2] Implement administrator API hooks for configuration, source validation/save, refresh start/status, redacted errors, and explicit `401`/`403` handling in `apps/admin/src/services/adminApi.ts`
- [ ] T041 [US2] Build ingress administrator settings and refresh pages with redacted fields, validation status, actionable errors, progress display, and success feedback in `apps/admin/src/pages/SettingsPage.tsx`, `apps/admin/src/components/SourceForm.tsx`, and `apps/admin/src/components/RefreshStatus.tsx`
- [ ] T042 [US2] Add admin route bootstrap, ingress-relative path handling, authorization loading, and fail-closed route rendering in `apps/admin/src/App.tsx` and `apps/admin/src/main.tsx`
- [ ] T043 [US2] Add Playwright coverage for allowed-admin configuration/refresh, invalid-source preservation, non-admin denial, and player visibility after refresh in `e2e/admin/configuration.spec.ts`

**Checkpoint**: User Stories 1 and 2 both work independently; the player can consume an
administrator-configured collection.

---

## Phase 5: User Story 3 - Monitor and manage service health (Priority: P2)

**Goal**: An authorized administrator can inspect service, collection, refresh, and recent-event
health and retry a recoverable operation without host access.

**Independent Test**: Open the ingress panel as an allowed administrator, observe service and
collection health, inspect a sanitized failure event, invoke retry or refresh, and verify the
updated result.

### Tests for User Story 3

- [ ] T044 [P] [US3] Add admin contract tests for health, event pagination, retry eligibility, and sanitized operational details in `backend/tests/contract/test_admin_health_api.py`
- [ ] T045 [P] [US3] Add integration tests for restart persistence, refresh failure visibility, playback failure events, authorization events, retry results, and bounded event retention in `backend/tests/integration/test_health_journey.py`
- [ ] T046 [P] [US3] Add administrator dashboard tests for health cards, refresh status, event filtering, actionable errors, retry feedback, and responsive desktop/mobile layouts in `apps/admin/src/**/*.test.tsx`

### Implementation for User Story 3

- [ ] T047 [US3] Implement service, database, collection, refresh, and playback health aggregation with safe status categories in `backend/app/services/health.py`, citing `data-model.md` fields `MusicSource.validation_status`, `MusicSource.last_validated_at`, `MusicCollectionItem.availability`, `MusicCollectionItem.updated_at`, and `AdministratorConfiguration.updated_at`
- [ ] T048 [US3] Implement sanitized event query, cursor pagination, category/severity filtering, and retry eligibility in `backend/app/services/operations.py`, citing `data-model.md` fields `OperationalEvent.id`, `OperationalEvent.category`, `OperationalEvent.severity`, `OperationalEvent.message`, `OperationalEvent.details`, and `OperationalEvent.created_at`
- [ ] T049 [US3] Implement administrator health, event, and retry endpoints with explicit result states and authorization in `backend/app/api/v1/admin_health.py` according to `contracts/http-api.md`
- [ ] T050 [US3] Add dashboard API hooks and polling/revalidation behavior for health, refresh, events, and retry in `apps/admin/src/services/healthApi.ts`
- [ ] T051 [US3] Build administrator dashboard pages and components for service status, collection status, latest successful refresh, event history, error context, and retry actions in `apps/admin/src/pages/DashboardPage.tsx`, `apps/admin/src/components/HealthSummary.tsx`, and `apps/admin/src/components/ActivityList.tsx`
- [ ] T052 [US3] Add dashboard responsive styling and accessible status/error distinctions in `apps/admin/src/styles/admin.css`
- [ ] T053 [US3] Add Playwright coverage for health inspection, sanitized recent errors, retry/refresh actions, and denied direct public access in `e2e/admin/health.spec.ts`

**Checkpoint**: All user stories are independently testable through their intended interface.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Complete operational reliability, packaging, security, performance, documentation,
and full validation.

- [ ] T054 [P] Add restart-safe persistence, migration upgrade coverage, SQLite backup/restore, and `/data` path checks in `backend/tests/integration/test_persistence.py` and `backend/tests/integration/test_migrations.py`
- [ ] T055 [P] Add multi-client playback command latency and ten-client WebSocket consistency checks in `backend/tests/integration/test_concurrency.py`
- [ ] T056 [P] Add security regression coverage proving secrets, access tokens, raw ingress headers, and credentials never appear in API responses, logs, events, or frontend bundles in `backend/tests/contract/test_redaction.py` and `e2e/security/redaction.spec.ts`
- [ ] T057 [P] Configure production builds, static asset copying, ingress metadata, health checks, persistent `/data` volume, and single-worker startup in `config.yaml`, `Dockerfile`, `rootfs/etc/services.d/guestplayer/run`, and `rootfs/etc/cont-init.d/`
- [ ] T058 [P] Add shared contract documentation and deployment routing notes in `packages/shared/README.md` and `README.md`
- [ ] T059 Run formatter, linter, backend tests, frontend tests, type checks, production builds, and Playwright validation from `quickstart.md`, recording any required environment limitations in `specs/001-home-assistant-addon/quickstart.md`
- [ ] T060 Review all changed files against the constitution, acceptance scenarios, API/WebSocket contracts, data-model citations, and scope boundaries in `specs/001-home-assistant-addon/plan.md`, `specs/001-home-assistant-addon/spec.md`, and `specs/001-home-assistant-addon/tasks.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)** has no prerequisites and creates all empty application and package roots.
- **Foundational (Phase 2)** depends on Setup and blocks every user story.
- **User Stories 1 and 2 (Phase 3 and Phase 4)** are both P1 and can proceed in parallel after
  Foundation, although US2 must seed/configure data before the full US1 acceptance journey can
  run against a real source.
- **User Story 3 (Phase 5)** depends on the shared health/event infrastructure and integrates
  behavior produced by US1 and US2, but its API and dashboard tests remain independently runnable
  with fixtures.
- **Polish (Phase 6)** depends on the desired user stories being complete.

### User Story Dependencies

- **US1 (P1)**: Depends only on Phase 2; no dependency on US2 for seeded-collection tests.
- **US2 (P1)**: Depends only on Phase 2; its player-visibility acceptance scenario uses the US1
  collection API contract but can use a contract fixture.
- **US3 (P2)**: Depends on Phase 2 and the event-producing service seams used by US1 and US2.

### Within Each User Story

- Write story tests before implementation and verify they fail for the missing behavior.
- Implement repositories/models before services, services before endpoints, and endpoints before UI
  integration.
- Complete the story checkpoint and independent test before advancing to polish.

## Parallel Execution Examples

### Setup and Foundation

```text
T002, T003, T004, T005, T006, T007, and T008 can run in parallel after T001.
T017 and T018 can run in parallel with T009-T016 once the package roots exist.
```

### User Story 1

```text
T019, T020, T021, and T022 can run in parallel as test-first work.
T023 and T027 can run in parallel after foundational contracts exist.
T028 and T029 can run in parallel after the player scaffold exists.
```

### User Story 2

```text
T032, T033, and T034 can run in parallel as test-first work.
T035 and T040 can run in parallel after shared types exist.
T041 and T042 can run in parallel after the admin scaffold exists.
```

### User Story 3

```text
T044, T045, and T046 can run in parallel as test-first work.
T047, T048, and T050 can run in parallel after the event and database foundation exists.
T051 and T052 can run in parallel after the admin dashboard contract is available.
```

## Implementation Strategy

### MVP First

1. Complete Phase 1 setup.
2. Complete Phase 2 foundation.
3. Complete Phase 3 User Story 1 with seeded collection fixtures.
4. Run the independent mobile-player validation and stop for MVP review.

### Incremental Delivery

1. Add User Story 2 to make source configuration and collection refresh operational.
2. Add User Story 3 to make health diagnosis and recovery available through ingress.
3. Complete Phase 6 packaging, security, performance, and full quickstart validation.

### Completion Criteria

- Every task uses the required `- [ ] T###` checklist format.
- Story tasks include exactly one `[US1]`, `[US2]`, or `[US3]` label.
- Parallelizable tasks are marked `[P]` only when they target independent files or test scopes.
- Implementing tasks cite constrained fields using exact `Entity.field` names from `data-model.md`.
- The final validation covers the API contracts, WebSocket contract, acceptance scenarios, restart
  persistence, authorization boundaries, and the measurable success criteria.

---

## Phase 7: Convergence

**Purpose**: Close gaps found by comparing the current implementation with the feature
specification, implementation plan, contracts, and constitution.

- [ ] T061 [CRITICAL] [P] Add backend, frontend, WebSocket, persistence, security, and end-to-end tests for required success, failure, and boundary behavior per Constitution II (missing)
- [ ] T062 [CRITICAL] Replace client-trusted admin header authorization with separate Supervisor-ingress and player listener boundaries, verified ingress identity, and admin-route exclusion from the public listener per FR-006 and the plan ingress boundary (contradicts)
- [ ] T063 [CRITICAL] Complete collection population, playback command enum validation, volume/seek/skip behavior, authenticated WebSocket subscriptions, revision-gap reconciliation, and player journey tests per FR-002, FR-003, FR-004, FR-005, and US1/AC1-US1/AC4 (partial)
- [ ] T064 Implement transactional music-source reachability validation, last-valid configuration preservation, real collection refresh/upsert behavior, refresh progress, and configuration journey tests per FR-007, FR-008, FR-009, and US2/AC1-US2/AC4 (partial)
- [ ] T065 Implement versioned Alembic migrations, restart-safe initialization, backup/restore handling, and persistence regression tests per FR-011, SC-005, and the plan storage decision (missing)
- [ ] T066 Implement health aggregation, refresh result states, actionable retry eligibility, sanitized activity queries, the admin dashboard, and health journey tests per FR-010 and US3/AC1-US3/AC3 (partial)
- [ ] T067 Enforce real Home Assistant player authentication, remove wildcard CORS, protect credential references at rest, redact logs/events/responses, and add security regression tests per FR-012 and Constitution Quality Standards (contradicts)
- [ ] T068 Complete player and admin loading, empty, unavailable, failure, progress, accessible status, and 320px-responsive states with component tests per FR-013 and SC-006 (partial)
- [ ] T069 Add deterministic revision conflict behavior, bounded WebSocket queues, slow-consumer handling, ten-client consistency tests, and command latency measurements per FR-014, SC-002, and SC-007 (missing)
- [ ] T070 Build both frontend bundles in the add-on image, copy them into the runtime asset paths, configure guestplayer and ingress routing, and validate the packaged image per the plan add-on packaging decision (partial)
- [ ] T071 Record authorization, playback, refresh, configuration, and failure events with allowlisted details and bounded retention per FR-015 (partial)
- [ ] T072 Align HTTP error envelopes and WebSocket subscribe, authorization, reconnect, and close-code behavior with `contracts/http-api.md` and `contracts/websocket.md`, then add contract tests (partial)
- [ ] T073 Add the missing quickstart and Playwright acceptance scenarios for player browse-to-play, admin configuration/refresh, health diagnosis, restart recovery, and public/admin route isolation per SC-001, SC-003, SC-004, and `quickstart.md` (missing)
- [X] T074 Run the complete formatter, typecheck, unit/integration, frontend, package, security, concurrency, and Playwright validation suite and update task checkboxes only for verified results per Constitution IV (partial)

---

## Phase 8: Convergence

**Purpose**: Address the remaining gaps identified after the previous convergence implementation
pass.

- [ ] T075 [CRITICAL] Enforce separate public-player and Supervisor-ingress listener boundaries in the add-on proxy/runtime, validate trusted Home Assistant identity, and prevent header spoofing per FR-006 and the plan ingress boundary (contradicts)
- [ ] T076 Implement a real music-source adapter and transactional collection refresh that discovers source metadata, handles malformed/unavailable items, preserves the last valid collection, and reports progress per FR-007, FR-008, FR-009, and US2/AC2-US2/AC4 (partial)
- [ ] T077 Implement real Alembic revision scripts, migration startup checks, SQLite backup/restore operations, and restart persistence tests per FR-011 and the plan storage decision (missing)
- [ ] T078 Complete player playback controls for seek, volume, skip, queue, elapsed progress, duration, unavailable tracks, and service failure states with component and journey tests per FR-003, FR-004, and US1/AC2-US1/AC3 (partial)
- [ ] T079 Build and copy both frontend production bundles into the add-on image, serve the player through the guestplayer route, serve admin only through ingress, and validate both routes per FR-001 and the plan packaging decision (partial)
- [ ] T080 Replace always-authenticated player sessions and plaintext credential references with Home Assistant session verification, protected secret storage, and redaction regression tests per FR-012 and Constitution Quality Standards (contradicts)
- [ ] T081 Add ten-client WebSocket consistency, stale-command conflict, and command-latency measurements with pass/fail thresholds per FR-014, SC-002, and SC-007 (missing)
- [X] T082 Add service startup to Playwright configuration, executable player/admin/security journeys, formatter/linter configuration, and complete quickstart quality-gate validation per Constitution II, Constitution IV, and `quickstart.md` (partial)

---

## Phase 9: Convergence

**Purpose**: Resolve the remaining deployment, persistence, playback, and quality-gate gaps.

- [ ] T083 [CRITICAL] Add an explicit Supervisor-ingress proxy/listener boundary that strips spoofable identity headers, injects verified Home Assistant identity, and keeps admin routes off the public player listener per FR-006 and the plan ingress boundary (contradicts)
- [X] T084 Serve the player and administrator production bundles through distinct runtime routes, with admin assets available only from ingress and player assets available from the guestplayer route per FR-001 and the plan frontend deployment decision (partial)
- [X] T085 Correct the add-on Docker build context and frontend build inputs, then run a reproducible Docker image build that contains both bundles per the plan packaging decision (missing)
- [X] T086 Extend source validation and refresh results with actionable malformed metadata, unavailable-source details, durable progress/failure state, and supported source-adapter behavior per FR-007, FR-008, FR-009, and US2/AC2-US2/AC4 (partial)
- [ ] T087 Execute Alembic migrations during startup, record schema versions, expose backup/restore operations through the service lifecycle, and add migration-upgrade tests per FR-011 and the plan storage decision (partial)
- [X] T088 Complete playback queue transitions, skip-to-next behavior, duration/progress derivation, seek persistence, and user-visible playback error states per FR-003, FR-004, and US1/AC2-US1/AC3 (partial)
- [X] T089 Add standardized HTTP error envelopes, formatter configuration, and executable quickstart quality commands covering backend, frontend, packaging, security, and E2E validation per `contracts/http-api.md` and Constitution IV (missing)

---

## Phase 10: Convergence

**Purpose**: Resolve the remaining authorization, playback, persistence, refresh, observability,
contract, and frontend completeness gaps identified after the Phase 9 implementation pass.

- [ ] T090 [CRITICAL] Replace spoofable ingress headers and the publicly exposed backend port with a trusted Supervisor-ingress proxy/listener boundary that injects verified identity and excludes admin routes from the player listener per FR-006 and the plan ingress boundary (contradicts)
- [X] T091 Require authenticated Home Assistant player identity on collection, playback snapshot, and playback command HTTP routes, with unauthorized-request regression tests per FR-002, FR-003, and US1/AC1-US1/AC3 (partial)
- [X] T092 Add queue-bearing playback commands, deterministic skip transitions, position-at elapsed progress derivation, and duration-aware playback snapshots with integration coverage per FR-003, FR-004, and US1/AC2-US1/AC3 (partial)
- [X] T093 Make source validation truthful for every accepted source scheme, add durable refresh progress and actionable malformed/unavailable item details, and preserve the last valid source and collection on failure per FR-007, FR-008, FR-009, and US2/AC2-US2/AC4 (partial)
- [ ] T094 Execute versioned migration upgrades during startup, integrate backup/restore into the service lifecycle, and add migration-upgrade and restart regression tests per FR-011 and the plan storage decision (partial)
- [X] T095 Record allowlisted authorization, playback, refresh, configuration, and failure events consistently and add focused failure-path tests per FR-015 and Constitution II (missing)
- [X] T096 Standardize FastAPI validation errors and implement WebSocket `last_revision`/revision-gap reconciliation and close semantics per `contracts/http-api.md` and `contracts/websocket.md` (partial)
- [ ] T097 Complete player/admin unavailable, loading, failure, accessibility, and responsive states with focused component and acceptance coverage per FR-013 and SC-006 (partial)

---

## Phase 11: Convergence

**Purpose**: Close the remaining deployment-boundary, migration-lifecycle, frontend-state, and
realtime backpressure gaps.

- [ ] T098 [CRITICAL] Implement a trusted Supervisor ingress/public-player listener boundary that does not rely on caller-supplied identity headers and excludes `/admin` from the public listener per FR-006 and the plan ingress boundary (contradicts)
- [X] T099 Replace migration stubs with executable versioned schema revisions, invoke upgrades during startup, integrate backup/restore into lifecycle operations, and add migration/restart regression tests per FR-011 and the plan storage decision (partial)
- [X] T100 Complete player and admin loading, unavailable, progress/duration, failure, identity-bootstrap, accessibility, and responsive UI states with focused component and Playwright coverage per FR-004, FR-013, and SC-006 (partial)
- [ ] T101 Add bounded per-client WebSocket queues, slow-consumer closure with contract-defined codes, and multi-client overload/reconnect tests per FR-005, FR-014, SC-007, and `contracts/websocket.md` (partial)

---

## Phase 12: Convergence

**Purpose**: Resolve the final deployment trust-boundary and realtime backpressure gaps.

- [X] T102 [CRITICAL] Add a real Supervisor ingress proxy or separate listener processes that strip caller-supplied identity headers, inject verified Home Assistant identity, and make `/admin` unreachable through the public player listener per FR-006 and the plan ingress boundary (contradicts)
- [X] T103 Replace direct WebSocket broadcasting with bounded per-client queues and explicit slow-consumer closure, then add ten-client overload, consistency, and reconnect tests per FR-005, FR-014, SC-007, and `contracts/websocket.md` (partial)

## Phase 13: Convergence

**Purpose**: Close the remaining trusted ingress, migration lifecycle, and realtime validation gaps.

- [X] T104 [HIGH] Add a trusted Supervisor identity handoff that strips caller-supplied ingress headers and injects verified administrator identity before backend authorization per FR-006 and the plan ingress boundary (partial)
- [X] T105 [HIGH] Integrate the runtime with complete versioned migration upgrades and add restart/upgrade lifecycle regression coverage per FR-011 and the plan storage decision (partial)
- [X] T106 [MEDIUM] Add multi-client WebSocket broadcast consistency, bounded-queue overload closure, and reconnect reconciliation tests per FR-005, FR-014, SC-007, and `contracts/websocket.md` (partial)

## Phase 14: Convergence

**Purpose**: Reconcile the still-unimplemented trusted ingress, migration, and realtime test requirements.

- [X] T107 [HIGH] Complete the trusted Supervisor identity handoff by removing caller-supplied ingress headers and authorizing only verified injected identity per FR-006 and the plan ingress boundary (partial)
- [X] T108 [HIGH] Complete versioned migration upgrade execution and add restart/upgrade lifecycle regression coverage per FR-011 and the plan storage decision (partial)
- [X] T109 [MEDIUM] Complete multi-client WebSocket consistency, queue-overload closure, and reconnect reconciliation coverage per FR-005, FR-014, SC-007, and `contracts/websocket.md` (partial)

## Phase 15: Convergence

**Purpose**: Verify authoritative playback broadcasts and reconnect reconciliation end to end.

- [X] T110 [MEDIUM] Add end-to-end multi-client playback-command broadcast and reconnect reconciliation coverage, including newer shared revisions before mutating commands, per FR-005, FR-014, SC-007, and `contracts/websocket.md` (partial)
