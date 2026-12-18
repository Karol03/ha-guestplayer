---
description: "Implementation tasks for Guestplayer Search Result Images"
---

# Tasks: Guestplayer Search Result Images

**Input**: Design documents in `specs/014-add-search-result-images/`

**Prerequisites**: [Plan](plan.md), [specification](spec.md), [research](research.md), [data model](data-model.md), [contract](contracts/search-artwork.md), and [quickstart](quickstart.md).

**Tests**: The specification's independent checks and the plan's constitution gate call for focused automated coverage. Write new behavior checks before the corresponding implementation and keep existing behavior checks as regressions.

## Format: `[ID] [P?] [Story?] Description`

`[P]` identifies tasks that can run concurrently with the other tasks named in the parallel examples, after their prerequisites. `[US1]` and `[US2]` map to the stories in the specification. File paths in task descriptions are relative to the repository root.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Promote HTTPX from test-only to runtime in `backend/pyproject.toml` and regenerate `backend/requirements.txt` and `backend/requirements-test.txt` using the workflow in `README.md`.

## Phase 2: Foundational (Blocking Prerequisites)

- [X] T002 [P] Add opt-in artwork fixtures to `backend/tests/fake_music_assistant.py`: duplicate-titled tracks with distinct raster images, an artist and playlist with images, a song with embedded-album art, and missing, unsupported, delayed, or failing image cases. Serve image responses locally at the planned upstream route; leave the fake's default search behavior unchanged.
- [X] T003 [P] Create the bounded, expiring, device-scoped artwork offer store in `backend/app/services/search_artwork.py`, implementing [data-model.md](data-model.md) fields `Artwork offer.device_id`, `Artwork offer.result_id`, `Artwork offer.proxy_id`, and `Artwork offer.monotonic expiration`. Use the monotonic clock for expiry, validate upstream IDs at the store boundary, and keep offers independent of queue eligibility.

**Checkpoint**: Runtime dependency, fake upstream, and artwork-offer primitives are available.

## Phase 3: User Story 1 - Recognize search results by artwork (Priority: P1, MVP)

**Goal**: Show the correct small left-aligned artwork for visible Songs, Artists, and Playlists without changing text, controls, or search and queue permissions.

**Independent Test**: Search the mixed fixture with duplicate titles, switch categories on phone and desktop layouts, and replace the query. Check that artwork follows result identity, thumbnails add no focus stops, and text and actions remain usable.

### Tests for User Story 1

- [X] T004 [P] [US1] Add search and artwork route contract coverage in `backend/tests/contract/test_player_queue_search.py`: eligible results receive only the fetch hint, including browse-only artists; verify album exclusion, authorized raster headers, no upstream metadata exposure, session and search privilege enforcement, device isolation, and rejection of expired or evicted offers. Check that redirects, invalid raster responses, and oversized payloads return generic failures rather than forwarding upstream content.
- [X] T005 [P] [US1] Add player tests in `apps/player/src/App.test.tsx` for result-specific, decorative artwork in all three categories, duplicate titles, and stale imagery after switching categories or replacing or clearing a query. Confirm inactive categories do not mount artwork.

### Implementation for User Story 1

- [X] T006 [P] [US1] Add safe asynchronous raster retrieval to `backend/app/services/search_artwork.py`: derive the fixed rendition URL from the configured Music Assistant origin and prefix, send no guest or upstream credentials, disable redirects and environment proxies, and enforce the plan's duration, response-size, and concurrency limits. Check response type and signature and distinguish local throttling from unavailable artwork for the route contract.
- [X] T007 [P] [US1] Project artwork offers in `backend/app/services/ma_proxy.py`. Select eligible result thumbnail metadata, then embedded-album thumbnail metadata for songs, without fetching image bytes or extra metadata during search; emit the hint only for stored offers. Preserve [data-model.md](data-model.md) fields `Search result.result_id`, `Search result.title`, `Search result.artist`, and `Search result.can_queue`, and implement `Search result.has_artwork` as defined in [data-model.md](data-model.md). Leave the album bucket and queue offers unchanged.
- [X] T008 [US1] Add the authenticated `GET /api/v1/player/search-artwork/{result_id}` route in `backend/app/api/v1/player.py`. Check current search privilege and device ownership before retrieval; return only approved raster bytes with the contract headers or generic status responses. Keep existing session, player CSP, and queue behavior.
- [X] T009 [P] [US1] Extend `apps/player/src/services/playerApi.ts` with the optional artwork hint from [data-model.md](data-model.md), `Search result.has_artwork`, and build the same-origin artwork URL from [data-model.md](data-model.md), `Search result.result_id`, without fetching image data with search JSON.
- [X] T010 [US1] Render a 40 CSS pixel leading artwork slot in `apps/player/src/components/SearchAdd.tsx` and `apps/player/src/styles/player.css`. Key it and its decorative image to [data-model.md](data-model.md) fields `Search thumbnail.result_id` and `Search thumbnail.same-origin image source`. Mount it only in visible search rows; add no focus stop, keep row text and controls usable at narrow widths, and leave shared queue and Now Playing renderers untouched. Keep unavailable images from displaying a broken-image indicator.

**Checkpoint**: Validate that songs, artists, and playlists display their own artwork and that non-search views remain unchanged. This is the MVP demo, not completion of the vinyl fallback.

## Phase 4: User Story 2 - Use search when artwork is unavailable (Priority: P2)

**Goal**: Keep search and authorized queue actions usable while artwork loads or fails, using a theme-matched vinyl-record placeholder in the same slot.

**Independent Test**: Search with missing, delayed, failed, and non-shareable art using search-only and queue-add invitations. Check that the fallback stays in place until successful load, search feedback is unchanged, and the same song shows no artwork or placeholder in the queue or Now Playing.

### Tests for User Story 2

- [X] T011 [P] [US2] Add fallback tests in `apps/player/src/App.test.tsx` for absent hints, pending requests, load success, image failure, and subsequent queries. Assert that bare search loading, empty, and error states have no artwork slot and that existing queue actions are usable before artwork loads.
- [X] T012 [P] [US2] Add a guest-browser journey in `e2e/player/player.spec.ts` covering a delayed thumbnail and vinyl fallback, row geometry before and after load at phone and desktop widths, a permitted queue add while artwork is pending, and no thumbnails or placeholders in the queue or Now Playing. Reuse the fake catalog and cover search-only browsing without queue controls.

### Implementation for User Story 2

- [X] T013 [US2] Add the theme-matched decorative vinyl glyph and implement [data-model.md](data-model.md) `Search thumbnail.presentation state` in `apps/player/src/components/SearchAdd.tsx` and `apps/player/src/styles/player.css`. Show the vinyl before a successful load and for missing, denied, failed, or undecodable artwork; replace it in place only after success, suppress broken-image indicators, and reset presentation on result changes without touching the result text, notices, or queue controls.

**Checkpoint**: Verify the vinyl fallback independently of the happy path, including a search-only invitation and an authorized queue add with an unresolved image.

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T014 Run the automated checks in `specs/014-add-search-result-images/quickstart.md` and complete the phone and desktop acceptance runs from `specs/014-add-search-result-images/contracts/search-artwork.md`; fix only regressions introduced by this feature.
- [ ] T015 Run the first-use check defined in `specs/014-add-search-result-images/quickstart.md` for SC-003 when participants are available; report observed results or record the measure as pending, not passed, if no participant session is available.

SC-003 remains pending: no first-use participant session was available. Automated acceptance passed at 320px and 1024px.

## Dependencies & Execution Order

| Work | Prerequisites |
|---|---|
| T001 | None |
| T002, T003 | T001 |
| T004, T005 | Foundation complete (T002 and T003) |
| T006, T007, T009 | US1 checks written (T004 and T005) |
| T008 | T006 and T007 |
| T010 | T009; run the integrated US1 checkpoint after T008 and T010 |
| T011, T012 | US1 checkpoint |
| T013 | T011 and T012 written |
| T014 | T013 |
| T015 | T014 |

US1 depends only on the foundation. US2 extends the US1 slot and can be verified separately with fallback fixtures; do not touch the files shared with US1 until its checkpoint passes.

## Parallel Examples

- **Foundation:** T002 (local fake upstream) and T003 (artwork offer store) touch separate files.
- **US1:** Write the backend contract checks (T004) and player component checks (T005) in parallel. Then run the frontend API typing task (T009) while the backend retrieval and projection work (T006 and T007) proceeds; integrate the route after both backend tasks.
- **US2:** Write component fallback checks (T011) and browser coverage (T012) in parallel, then implement the presentation changes (T013).

## Implementation Strategy

### MVP First (User Story 1 Only)

Complete setup, foundation, and US1, then demonstrate correctly associated left thumbnails in all three search tabs. Keep the queue and Now Playing unchanged.

### Incremental Delivery

Add US2 to complete the requested theme-matched vinyl fallback, then run all cross-cutting validation. The feature is not complete at the MVP checkpoint.

### Parallel Team Strategy

Split backend contract and backend retrieval work from browser component work at the checkpoints above. Sequence all edits to shared files, including the two rounds of `App.test.tsx` and the search renderer.

## Phase 6: Convergence

- [X] T016 CRITICAL: Add deterministic coverage in `backend/tests/contract/test_player_queue_search.py` and, if needed, `backend/tests/fake_music_assistant.py` for artwork fetch deadline expiry (generic 404), saturation (429 without starting extra upstream work), and availability of a new fetch after the timed-out request releases its slot, per Constitution II, plan: transport limits, and T004/T006 (partial).
- [X] T017 CRITICAL: In `e2e/player/player.spec.ts`, use the dedicated artwork queue device from `e2e/admin/seed_admin.py` for the artwork queue journey, restore the locale scenario's original full-privilege fixture, and run the complete player browser suite without relying on elapsed cooldown between cases, per Constitution Quality Standards, US2/AC4, and T012 (contradicts).
