---
description: "Implementation tasks for Polish and English Guest Player"
---

# Tasks: Polish and English Guest Player

**Input**: Design documents in `specs/007-localize-guest-player/`.

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [interface contract](./contracts/player-localization.md), and [quickstart.md](./quickstart.md).

**Tests**: Implement the spec's independent scenarios and exact UTF-8 round trips with Vitest, Playwright, and pytest. Write behavior tests before implementation; transport characterization tests may already pass and should then require no production transport changes.

**Organization**: Tasks are grouped by user story and use repository-relative paths. `[P]` marks work that can run concurrently once its listed prerequisites are complete.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Confirm the existing player test and build baseline from `package.json`, check that `apps/player/index.html` declares UTF-8, and keep the existing dependencies and build setup described in `apps/player/package.json`.

## Phase 2: Foundational (Blocking Prerequisites)

- [X] T002 Create the UTF-8 English and Polish catalogs and shared reactive translation interface in `apps/player/src/localization/messages.ts` and `apps/player/src/localization/LocaleProvider.tsx`; implement `PlayerMessage.key`, `PlayerMessage.values`, and `ActiveLocale.locale` as defined in [data-model.md](./data-model.md), without tying translation updates to session or playback lifecycle.

## Phase 3: User Story 1 - Open the player in my language (Priority: P1)

**Goal**: Start with the correct language before any player text is shown, and translate the basic playback, search, and queue interface.

**Independent test**: Open fresh browser profiles with ranked Polish, English, and unsupported preferences; confirm the first player message, document language, and basic controls.

### Tests

- [X] T003 [P] [US1] Cover ranked regional tags, the single-browser-language fallback, absent or unsupported preferences, a valid saved override, invalid saved choice, and blocked reads in `apps/player/src/localization/locale.test.ts`.
- [X] T004 [P] [US1] Exercise Polish and English startup plus unsupported-locale fallback using seeded guest sessions in `e2e/player/player.spec.ts`; check the first loading message, document language, and basic controls using the existing request fixtures or intercepted session response.

### Implementation

- [X] T005 [US1] Resolve startup locale and safely read the explicit preference in `apps/player/src/localization/locale.ts` using `BrowserLanguagePreferences.rankedTags`, `BrowserLanguagePreferences.singleTag`, `ExplicitPlayerPreference.locale`, and `ActiveLocale.locale` from [data-model.md](./data-model.md).
- [X] T006 [US1] Initialize the provider and set the document language before the first React render in `apps/player/src/main.tsx`; add startup and basic control strings to `apps/player/src/localization/messages.ts` and localize the loading message and standalone clear-queue button in `apps/player/src/pages/PlayerPage.tsx`.
- [X] T007 [US1] Use the startup locale for the normal playback labels and search and queue headings and controls in `apps/player/src/components/NowPlaying.tsx`, `apps/player/src/components/PlaybackControls.tsx`, `apps/player/src/components/SearchAdd.tsx`, and `apps/player/src/components/QueueView.tsx`; retain existing permission gates.

## Phase 4: User Story 2 - Switch between Polish and English (Priority: P2)

**Goal**: Switch in place and remember an explicit choice without affecting search, playback, or permissions.

**Independent test**: Switch English to Polish using the keyboard while playback, search, and the queue are active. Reload to verify persistence; switch back and verify the selector on the access-ended screen.

### Tests

- [X] T008 [US2] Test switching without remounting the player, losing search input, or restarting network effects; cover same-browser reload, blocked writes, and access-ended switching in `apps/player/src/App.test.tsx`.

### Implementation

- [X] T009 [P] [US2] Implement explicit-choice persistence and document language updates in `apps/player/src/localization/locale.ts` and `apps/player/src/localization/LocaleProvider.tsx`, following `ExplicitPlayerPreference.locale` and `ActiveLocale.locale` in [data-model.md](./data-model.md).
- [X] T010 [P] [US2] Build the keyboard-accessible selector with native option names and a localized accessible label in `apps/player/src/components/LanguageSelector.tsx` and style it in `apps/player/src/styles/player.css`; consume the shared locale and change handler without coupling the selector to player state.
- [X] T011 [US2] Add the selector label to `apps/player/src/localization/messages.ts` and mount the selector once in `apps/player/src/pages/PlayerPage.tsx`, keeping it available on loading, no-session, and access-ended screens without remounting the active player.

## Phase 5: User Story 3 - Understand errors and accessibility labels (Priority: P3)

**Goal**: Translate all remaining feedback and accessible text while preserving guest input and media data across UTF-8 transports.

**Independent test**: In both languages, inspect keyboard/assistive labels and exercise no results, offline, and action-error states. Round-trip a Polish query and metadata through HTTP and send and receive Polish text on the authenticated playback WebSocket.

### Tests

- [X] T012 [P] [US3] Test relocalizing an existing error, translated status and accessible labels, unchanged Polish media metadata, and exact browser-side encoding of the quickstart query in `apps/player/src/App.test.tsx`.
- [X] T013 [P] [US3] Assert the exact decoded Polish search query reaches the fake Music Assistant and returned metadata survives HTTP JSON in `backend/tests/contract/test_player_queue_search.py`; verify a non-ASCII opaque queue item ID in an HTTP action reaches the fake unchanged in `backend/tests/contract/test_player_actions.py`.
- [X] T014 [P] [US3] Exercise guest WebSocket UTF-8 text in both directions by round-tripping a Polish opaque action request ID and checking Polish Music Assistant track/queue metadata in a guest state update in `backend/tests/integration/test_ma_state_fanout.py`.

### Implementation

- [X] T015 [US3] Complete both catalogs in `apps/player/src/localization/messages.ts` for loading, unavailable, offline, access-ended, empty, missing metadata, action failures, and dynamic accessible text; use `PlayerMessage.key` and `PlayerMessage.values` from [data-model.md](./data-model.md).
- [X] T016 [P] [US3] Replace rendered/raw transport errors with semantic UI feedback in `apps/player/src/pages/PlayerPage.tsx`; map known outcomes to local copy, use the generic fallback for unknown ones, and translate access and connection messages when rendered.
- [X] T017 [P] [US3] Localize remaining statuses, hints, placeholders, and accessible names in `apps/player/src/components/NowPlaying.tsx`, `apps/player/src/components/PlaybackControls.tsx`, `apps/player/src/components/SearchAdd.tsx`, and `apps/player/src/components/QueueView.tsx`; preserve `SearchAndMediaText.query`, `SearchAndMediaText.title`, `SearchAndMediaText.artist`, `SearchAndMediaText.album`, and `SearchAndMediaText.identifier` as defined in [data-model.md](./data-model.md).

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T018 Verify the UTF-8 boundary contract against `apps/player/index.html`, `apps/player/src/services/playerApi.ts`, `apps/player/src/services/playbackSocket.ts`, `backend/app/api/v1/player.py`, `backend/app/guest_app.py`, `backend/app/services/ma_proxy.py`, and `backend/app/services/music_assistant.py`; if T012–T014 expose data loss, fix only the failing boundary without changing message shapes, authorization, or byte limits.
- [X] T019 Run the focused commands and browser checks in `specs/007-localize-guest-player/quickstart.md`, including the small-viewport Polish layout, and record any outstanding first-use evaluation rather than claiming its target was measured.

The automated checks passed. The ten-guest first-use evaluation (SC-004) was not run.

## Dependencies & Execution Order

| Phase | Prerequisites and completion |
| --- | --- |
| Setup and foundation | T001 → T002. |
| US1 | T002 → T003 and T004 in parallel → T005 → T006 → T007. Validate automatic locale selection and the basic interface. |
| US2 | US1 complete → T008 → T009 and T010 in parallel → T011. Validate switching and storage independently of US3 feedback work. |
| US3 | US2 complete → T012–T014 in parallel → T015 → T016 and T017 in parallel. Backend UTF-8 tests T013 and T014 can also start after foundation; they do not depend on UI changes. |
| Final checks | T012–T017 → T018 → T019. |

### Parallel execution examples

- **US1**: One contributor writes locale-resolution tests (T003) while another adds the browser startup scenarios (T004).
- **US2**: After writing the switch tests, implement storage and locale updates (T009) separately from the selector and its styling (T010).
- **US3**: Split browser rendering, HTTP, and WebSocket tests (T012–T014). Once the catalogs are complete, split page feedback (T016) from component copy and labels (T017).

## Implementation Strategy

**MVP**: Complete setup, foundation, and US1 to demonstrate automatic Polish/English selection with English fallback. This is a demo checkpoint, not completion of the full bilingual feature.

**Incremental delivery**: Add US2 for manual switching and persistence, then US3 for full feedback/accessibility coverage and Unicode fidelity. Run the final quickstart checks before shipping.

## Phase 7: Convergence

- [X] T020 Add a Playwright UTF-8 round-trip scenario in `e2e/player/player.spec.ts` with a local fake Music Assistant configured through `playwright.config.ts`: submit the Polish search fixture from the real player, assert the fake receives the exact query and the browser renders the returned title and artist, then publish Polish queue metadata from the fake and verify it renders via the real guest WebSocket. Keep the existing backend assertions for inbound WebSocket action text. Run the scenario and document how to reproduce it per SC-005 and T019 (partial).
