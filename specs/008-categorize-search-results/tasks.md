---
description: "Implementation tasks for categorized Guestplayer search results"
---

# Tasks: Categorized Guestplayer Search Results

**Input**: Design documents in `specs/008-categorize-search-results/`.

**Prerequisites**: [Plan](plan.md), [spec](spec.md), [research](research.md), [data model](data-model.md), [API contract](contracts/player-search-api.md), [UI contract](contracts/search-categories-ui.md), and [quickstart](quickstart.md).

**Tests**: The specification defines independent acceptance tests for each story, and Constitution II requires focused automated coverage. Write the new behavior assertions before the corresponding implementation and verify that they fail for the intended reason.

**Organization**: Tasks are grouped by user story after shared setup and foundations.

## Format: `[ID] [P?] [Story] Description`

- `[P]` identifies tasks that can run concurrently in different files once their listed prerequisites are complete.
- `[US1]`, `[US2]`, and `[US3]` are used only in the relevant story phases.
- File paths are repository-relative unless a link explicitly points into this feature directory.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify the existing search baseline; no new dependencies or scaffolding.

- [X] T001 Run the existing targeted player and backend search tests in `apps/player/src/App.test.tsx`, `backend/tests/contract/test_player_queue_search.py`, and `backend/tests/unit/test_ma_proxy_authorization.py` using the [quickstart](quickstart.md); record any unrelated baseline failures before editing.

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Provide deterministic Music Assistant responses without changing unrelated tests.

- [X] T002 Extend `backend/tests/fake_music_assistant.py` with identifiable fixtures for a mixed query (track, artist, playlist, standalone album, and a shared title across types), artist-only, album-only, no match, and upstream rejection; keep existing fixture queries and default responses compatible.

**Checkpoint**: Existing tests retain their fixtures, and the story tests can exercise explicit search outcomes without a live catalog.

## Phase 3: User Story 1 - Find results by type (Priority: P1, MVP)

**Goal**: Show exactly Songs, Artists, and Playlists for one query, with Songs selected by default and only the active type visible.

**Independent Test**: Search for mixed results and use the keyboard to visit Artists, Playlists, and Songs. Check selected state, correct result membership, album omission, and one search request.

### Tests for User Story 1

- [X] T003 [P] [US1] In `backend/tests/contract/test_player_queue_search.py`, verify the [API contract](contracts/player-search-api.md): one upstream call requests all four media types, the artist uses the existing mapped fields, and the legacy album bucket remains available; update the denied-response assertion to include empty `artists`.
- [X] T004 [P] [US1] In `apps/player/src/App.test.tsx`, extend search fixtures for the additive response and test the [UI contract](contracts/search-categories-ui.md): Songs starts selected, the tabs expose order and selection, keyboard and pointer switches show only their own bucket, standalone albums stay hidden, and switching does not request another search.

### Implementation for User Story 1

- [X] T005 [P] [US1] In `backend/app/services/ma_proxy.py`, extend the existing search command and mapper with artists, keep legacy arrays, and exclude artists from same-device offers. Apply [data-model.md](data-model.md) to `Search Result Set and Match.tracks`, `Search Result Set and Match.artists`, `Search Result Set and Match.playlists`, `Search Result Set and Match.albums`, `Search Result Set and Match.uri`, `Search Result Set and Match.title`, `Search Result Set and Match.artist`, `Search Result Set and Match.image_ref`, and `Search Result Set and Match.queue offers`; keep existing dispatch and length rules for `Search Query.text`.
- [X] T006 [P] [US1] In `apps/player/src/services/playerApi.ts`, type the additive `artists` array while retaining existing result fields, response buckets, and query encoding per the [API contract](contracts/player-search-api.md).
- [X] T007 [P] [US1] In `apps/player/src/localization/messages.ts`, add English and Polish tab labels and the tablist accessible name for the [UI contract](contracts/search-categories-ui.md).
- [X] T008 [P] [US1] In `apps/player/src/components/SearchAdd.tsx`, store the bucketed search response and render the active category, reusing the existing result and queue row behavior for songs and playlists and showing artists without actions. Implement the `.search-tabs` tablist, accessible tab/panel associations, and keyboard/pointer navigation per the [UI contract](contracts/search-categories-ui.md). Use [data-model.md](data-model.md) for `Search Query.results`, `Search Category Selection.Category key`, `Search Category Selection.English label`, `Search Category Selection.Bucket`, and `Search Category Selection.Guest action`, including the Songs default, locale-independent selection, and album omission.
- [X] T009 [P] [US1] In `apps/player/src/styles/player.css`, style the `.search-tabs` tablist using its tab roles and selected state; keep all three labels usable at a narrow viewport and make keyboard focus distinct from selection.

**Checkpoint**: Mixed results are usable through the three tabs, and the existing queue permissions are not expanded.

## Phase 4: User Story 2 - Understand missing or unavailable results (Priority: P2)

**Goal**: Keep the chosen category when querying again and show distinct feedback for an empty category, an empty search, and a failed search.

**Independent Test**: In a fresh view, run artist-only, album-only, no-match, delayed, and failed searches. Verify empty and error states in English and Polish, and confirm the latest query alone controls the visible results.

### Tests for User Story 2

- [X] T010 [P] [US2] In `backend/tests/contract/test_player_queue_search.py`, verify a dispatched upstream error returns sanitized HTTP `502`, distinct from a successful empty response, per the [API contract](contracts/player-search-api.md).
- [X] T011 [P] [US2] In `apps/player/src/App.test.tsx`, test the Songs default for an artist-only query, album-only/search-wide empty feedback, loading and failure feedback, stale completion after clear or replacement, and retention of selection when changing query or language; verify the English and Polish feedback specified by the [UI contract](contracts/search-categories-ui.md).

### Implementation for User Story 2

- [X] T012 [P] [US2] In `backend/app/services/ma_proxy.py` and `backend/app/api/v1/player.py`, propagate Music Assistant errors from dispatched searches to the route and return the sanitized `search_failed` response defined in the [API contract](contracts/player-search-api.md), preserving existing non-dispatched and rate-limit behavior.
- [X] T013 [P] [US2] In `apps/player/src/localization/messages.ts`, add category-specific empty feedback in English and Polish, keeping existing loading, search-wide empty, and error messages distinct.
- [X] T014 [US2] In `apps/player/src/components/SearchAdd.tsx`, apply [data-model.md](data-model.md) to `Search Query.text`, `Search Query.status`, and `Search Query.results`: preserve debounce and explicit submit, retire stale completions, and derive both empty states from the supported buckets. Preserve selection and catalog text through query and locale changes and render feedback per the [UI contract](contracts/search-categories-ui.md).

**Checkpoint**: A guest can distinguish when to switch categories, change the query, or retry.

## Phase 5: User Story 3 - Keep using familiar queue actions (Priority: P3)

**Goal**: Verify that the shared queue integration from US1 preserves existing permission, availability, and append behavior and treats artist results as browse-only.

**Independent Test**: With mixed results, compare a queue-enabled guest, a search-only guest, and a guest without search permission; verify both queueable categories, disabled actions when unavailable, and no artist queue offer.

### Tests and Integration for User Story 3

- [X] T015 [P] [US3] In `backend/tests/contract/test_player_queue_search.py`, verify a track and playlist from one mixed search are eligible for add-to-end by the searching device, but an artist from that response is not offered; retain the existing same-device and denied-search coverage.
- [X] T016 [P] [US3] In `apps/player/src/App.test.tsx`, exercise the existing queue integration across Songs and Playlists, including the selected URI, append mode, read-only search, and disabled queue controls; verify that Artists never exposes an Add action.
- [X] T017 [P] [US3] In `e2e/player/player.spec.ts`, integrate the mixed fake result through real guest HTTP and browser rendering: verify Songs starts selected, switch categories without another search, queue a playlist, and confirm the artist remains browse-only.

**Checkpoint**: Verify each story independently without changing the existing queue API or player privilege model.

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T018

The automated acceptance checks passed. The first-use measure (SC-003) was not run with participants. Run the targeted lint, type-check, tests, and build in `specs/008-categorize-search-results/quickstart.md`; verify the acceptance matrix, and record the first-use measure separately if participant validation is available.

## Dependencies & Execution Order

### Phase Dependencies

`Setup (T001) -> Foundation (T002) -> US1 (T003-T009) -> {US2 (T010-T014), US3 (T015-T017)} -> Polish (T018)`

### User Story Dependencies

- **US1** depends on the shared fixtures only. It also provides browse-only rendering and safe queue offer registration; those protections ship with the MVP, not after it.
- **US2** builds on US1's categorized results and can be verified without queue permissions.
- **US3** builds on US1's categorized results and queue integration; it does not depend on US2's feedback changes. Run US2 and US3 edits to `backend/tests/contract/test_player_queue_search.py` and `apps/player/src/App.test.tsx` in separate batches.

### Within Each User Story

- US1: T003-T004 precede T005-T008. T008 and T009 may proceed together using the agreed `.search-tabs` class; T008 integrates T006 and T007.
- US2: T010-T011 precede T012-T014. T014 consumes T013; verify the combined end state after T012 and T014.
- US3: T015-T017 run once US1 is complete and the shared test files are free. The end-to-end test is independent of the two test-file edits.

### Parallel Opportunities

- **US1**: T003 and T004 in separate test suites; then T005, T006, and T007 in separate source files. T008 and T009 can follow in parallel.
- **US2**: T010 and T011 in separate test suites; then T012 and T013 in the backend and localization files respectively.
- **US3**: T015, T016, and T017 in separate contract, component, and browser test files.

## Implementation Strategy

### MVP First (User Story 1 Only)

Complete T001-T009, then independently verify Songs as the default, one-query tab navigation, album omission, and no artist queue expansion.

### Incremental Delivery

Add US2's search lifecycle and feedback, then complete US3's permission and queue integration checks before running the full quickstart. US3 browser work can start once US1 is stable.

## Phase 7: Convergence

- [X] T019 CRITICAL: In `backend/app/services/ma_proxy.py`, reject a non-object Music Assistant search reply or a present non-array result bucket via the existing sanitized `502 search_failed` path. Preserve successful empty objects and absent buckets. Add regression tests in `backend/tests/contract/test_player_queue_search.py` and update the search stub in `backend/tests/unit/test_ma_proxy_authorization.py` to return a valid result object, per Constitution Quality Standards, FR-004, and US2/AC4 (contradicts).
