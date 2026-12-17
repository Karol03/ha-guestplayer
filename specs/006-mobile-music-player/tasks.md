# Tasks: Mobile Music Player App

**Input**: `specs/006-mobile-music-player/` (plan.md, spec.md, research.md, data-model.md, contracts/ui-contract.md, quickstart.md)

**Tests**: Component tests (Vitest) and Playwright viewport tests are required by plan.md (Constitution II), so they are included.

**Note**: Existing code lives in `apps/player/src/{pages/PlayerPage.tsx, styles/*.css, components/*}`. Tasks adapt those files; plan.md's `styles.css` is replaced by the existing `styles/` files.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup

- [X] T001 Review existing `apps/player/src/App.tsx`, `pages/PlayerPage.tsx`, `components/*`, `services/playerApi.ts` and `App.test.tsx`; note current section order and privilege handling in PR description
- [X] T002 [P] Update `apps/player/index.html`: `viewport-fit=cover`, `color-scheme` meta (light dark), `width=device-width, initial-scale=1`
- [X] T003 [P] Check `backend/app/**/ma_proxy*` actions list for `seek`; record the result (supported or read-only progress) in `specs/006-mobile-music-player/research.md` under "Seekable progress"

## Phase 2: Foundational

- [X] T004 Add a single `can(privileges, privilege)` helper and `Privilege` usage in `apps/player/src/pages/PlayerPage.tsx` (privileges from `GET /session`, per data-model.md Guest Session)
- [X] T005 [P] Add `isOnline` derivation (`connection.status === 'connected'` and socket up) per data-model.md `MaState.connection.status` in `apps/player/src/pages/PlayerPage.tsx`
- [X] T006 [P] Add base mobile layout CSS in `apps/player/src/styles/responsive.css`: `min-width: 320px`, `100vh` fallback then `100dvh`, `env(safe-area-inset-*)` padding, no horizontal overflow
- [X] T007 [P] Add light/dark theme tokens via `prefers-color-scheme` in `apps/player/src/styles/tokens.css`

**Checkpoint**: Shared privilege, connectivity, and layout foundation ready.

## Phase 3: User Story 1 - See and control what is playing (P1) ðŸŽ¯ MVP

**Goal**: Fixed-order main block: artist/title â†’ progress â†’ prev/play-stop/next â†’ volume.

**Independent Test**: Full-privilege session with a playing track shows artist, title, elapsed/total, and each control works without scrolling.

### Tests

- [X] T008 [P] [US1] Component test in `apps/player/src/App.test.tsx`: section order (`Now playing`, `Track progress`, `Playback controls`, `Player volume`), play/stop toggle sends `stop` when playing else `play`, empty state when `track` is null
- [X] T009 [P] [US1] Component test in `apps/player/src/App.test.tsx`: `forward`/`stop`/`volume` privileges gate previous+next, play/stop, and volume bar individually

### Implementation

- [X] T010 [P] [US1] Rework `apps/player/src/components/NowPlaying.tsx`: artist and title, elapsed/total, progress bar (accessible name `Track progress`), empty state; ellipsize long text; optional cover placeholder (`track.title`, `track.artist`, `track.duration`, `track.position_seconds` per data-model.md Playback State)
- [X] T011 [US1] Rework `apps/player/src/components/PlaybackControls.tsx`: Previous / single Play-Stop toggle / Next (accessible name `Playback controls`), drop pause/mute/clear buttons from the main row; gated by `can()`; `player.state` drives toggle
- [X] T012 [US1] Add volume range bar (`Player volume`) with level display in `apps/player/src/components/PlaybackControls.tsx`, sending `set_volume`; value bound to `player.volume` per data-model.md Playback State (0â€“100), gated by `volume`
- [X] T013 [US1] If T003 found `seek` supported, wire progress input to a `seek` action in `apps/player/src/services/playerApi.ts` and `NowPlaying.tsx`; otherwise keep read-only (FR-003)
- [X] T014 [US1] Compose the main block order in `apps/player/src/pages/PlayerPage.tsx` per contracts/ui-contract.md

**Checkpoint**: US1 works independently.

## Phase 4: User Story 2 - Fit every phone screen (P1)

**Goal**: No overflow or clipping 320 px+, portrait and landscape, safe areas, 44 px targets.

**Independent Test**: Playwright at 320Ã—568, 390Ã—844, and landscape shows no horizontal overflow and visible controls.

- [X] T015 [P] [US2] Playwright viewport tests in `e2e/player/player.spec.ts`: 320Ã—568, 390Ã—844, 844Ã—390; assert `scrollWidth <= clientWidth` and controls in viewport
- [X] T016 [US2] Style main block in `apps/player/src/styles/player.css`: `min-height: 44px` touch targets, readable font sizes, ellipsis on title/artist, main block fits `100dvh`
- [X] T017 [US2] Landscape/short-height adaptations (compact spacing, no page scroll for main block) in `apps/player/src/styles/responsive.css`
- [X] T018 [US2] Verify contrast in light and dark themes in `apps/player/src/styles/tokens.css` (FR-016)

**Checkpoint**: Layout fits all phone sizes.

## Phase 5: User Story 3 - Search, add, and browse queue (P2)

**Goal**: Search-and-add box (only with `queuing`) and queue list (only with `queue_visibility`) below the controls.

**Independent Test**: Search, Add, and see the track appear in the queue within 3 s; sections are absent from the DOM without the privilege.

- [X] T019 [P] [US3] Component tests in `apps/player/src/App.test.tsx`: no `queuing` â†’ no `Add to queue` section; no `queue_visibility` â†’ no `Queue` section (absent from DOM)
- [X] T020 [P] [US3] Create `apps/player/src/components/SearchAdd.tsx`: search input and results with Add button (`add_to_queue`, `mode` `end`|`next` per data-model.md Search Item), accessible name `Add to queue`; results list scrolls
- [X] T021 [US3] Strip search from `apps/player/src/components/QueueView.tsx`: queue list only (`queue_item_id`, `position`, `title`, `artist` per data-model.md Queue Item), accessible name `Queue`, keep existing `queue_operations` per-item actions, scrolls internally
- [X] T022 [US3] Render `SearchAdd` (gated `queuing`) then `QueueView` (gated `queue_visibility`) after the volume bar in `apps/player/src/pages/PlayerPage.tsx`; remove or hide `CollectionBrowser` if redundant with `SearchAdd`
- [X] T023 [P] [US3] Style search and queue sections with internal scrolling in `apps/player/src/styles/player.css`
- [X] T024 [US3] Playwright privilege scenarios in `e2e/player/player.spec.ts` (full, no `queuing`, no `queue_visibility`)

**Checkpoint**: US3 works independently.

## Phase 6: User Story 4 - Sync and error handling (P2)

**Goal**: Live state, offline banner, disabled controls, friendly errors.

**Independent Test**: Disconnect the socket â†’ offline banner and disabled controls; reconnect â†’ state refetched and controls enabled.

- [X] T025 [P] [US4] Component tests in `apps/player/src/App.test.tsx`: offline disables controls and shows banner; failed action shows friendly error; reconnect refetches state
- [X] T026 [US4] Add reconnect with backoff and refetch of `/player/state` in `apps/player/src/services/playbackSocket.ts`
- [X] T027 [US4] Offline banner, disabled controls (via T005 `isOnline`), and friendly error toast in `apps/player/src/pages/PlayerPage.tsx` and `apps/player/src/components/PlaybackControls.tsx`
- [X] T028 [US4] No-session state: hide controls and explain access is needed in `apps/player/src/pages/PlayerPage.tsx`

**Checkpoint**: All stories functional.

## Phase 7: Polish

- [X] T029 [P] Debounce rapid next/previous taps in `apps/player/src/components/PlaybackControls.tsx`
- [X] T030 Run quickstart.md checks: `npx vitest run apps/player`, `npx playwright test e2e/player`, backend contract pytest files, `npx tsc --noEmit`, `npx prettier --check apps/player`
- [ ] T031 Manual quickstart scenarios 1â€“5 on a phone or emulator

## Dependencies & Order

- Setup â†’ Foundational â†’ stories. US1 and US2 (both P1) can run in parallel after Phase 2 but share `PlaybackControls`/CSS, so US2 styling (T016) follows T010â€“T014.
- US3 depends on T014 (page composition). US4 depends on T005 and T011.
- Polish last.

## Parallel Examples

- Phase 2: T005, T006, T007 together.
- US1: T008, T009, T010 together.
- US3: T019, T020, T023 together.

## Strategy

MVP = Phases 1â€“3 (US1); then US2 (P1), US3, US4 incrementally, validating each checkpoint.

## Phase 8: Convergence

- [X] T032 CRITICAL Surface search and state-refresh failures instead of silently swallowing them: replace `.catch(() => setResults([]))` in `apps/player/src/components/SearchAdd.tsx` and the non-401 swallow in `refresh` in `apps/player/src/pages/PlayerPage.tsx` with a friendly error message, per Constitution Quality Standards / FR-014 (contradicts)
- [X] T033 Let guests start any listed queue track: add a per-item play action in `apps/player/src/components/QueueView.tsx` using a backend-supported action (verify in `ma_proxy`), update the now playing state, per FR-006 / US3/AC2 (missing)
- [X] T034 [P] Add Vitest tests in `apps/player/src/App.test.tsx` for `SearchAdd` (search results, Add/Play next send `add_to_queue`, search failure shows an error) and queue track start (T033), per Constitution II (partial)
- [X] T035 [P] Complete Playwright privilege scenarios in `e2e/player/player.spec.ts`: full privileges show `Add to queue` and `Queue`; no `queuing` hides search; no `queue_visibility` hides queue, per T024 / US3 (partial)
- [X] T036 [P] Extend the empty state in `apps/player/src/components/NowPlaying.tsx` to explain how to start music (e.g. add a track using search, or ask the host), per US1/AC5 / FR-005 (partial)

## Phase 9: Convergence

- [X] T037 Add a cover-art placeholder thumbnail to the now playing block in `apps/player/src/components/NowPlaying.tsx` (and optionally queue rows in `QueueView.tsx`), shown whenever cover art is unavailable (no cover field exists in `MaState.track`), with a component test, per FR-001 / FR-011 / plan: cover-art note (partial)
