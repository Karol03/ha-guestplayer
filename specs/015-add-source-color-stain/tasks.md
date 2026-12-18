---
description: "Task list for source-colored search artwork stains"
---

# Tasks: Source-Colored Search Artwork Stains

**Input**: Design documents in `specs/015-add-source-color-stain/`

**Prerequisites**: [Plan](plan.md), [specification](spec.md), [research](research.md), [data model](data-model.md), [API and UI contract](contracts/search-artwork-stain.md), and [quickstart](quickstart.md).

**Tests**: Cover the specification's acceptance scenarios using the contract, component, and browser checks in the plan. Write focused assertions before production changes and confirm they fail for the expected missing behavior.

**Organization**: All feature changes deliver User Story 1 (P1).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run alongside other tasks in the same execution wave after listed prerequisites; files do not overlap.
- **[US1]**: Task belongs to User Story 1. All file paths are relative to the repository root.

## Phase 1: Setup

**Purpose**: Verify the existing isolated development and test environment.

- [X] T001 Confirm the backend, npm, and Playwright prerequisites in `specs/015-add-source-color-stain/quickstart.md` and the local test-server configuration in `playwright.config.ts`; use existing tooling and fixtures without adding dependencies or using a live Music Assistant instance.

## Phase 2: Foundational

**Blocking prerequisite**: Setup is complete. Feature 014 already provides the search projection, opaque artwork offers, and thumbnail lifecycle. No foundational code, configuration, or migration is needed; extend those seams in US1.

## Phase 3: User Story 1 - Recognize a search result's source at a glance (Priority: P1)

**Goal**: Show the correct provider-colored stain behind loaded search thumbnails, with Unknown as the fallback and no changes to queue or playback views.

**Independent Test**: Search deterministic mixed-provider Songs, Artists, and Playlists at phone and desktop widths. Verify all six fills on loaded artwork, unstained placeholders before load and on failure, and no stale or misplaced stains after changing tabs or queries.

### Tests for User Story 1

- [X] T002 [P] [US1] Extend `backend/tests/contract/test_player_queue_search.py` with fake Music Assistant results that cover all five known wire keys, explicit provider precedence, exact instance matching, saved streaming vs. local-file items, agreeing and conflicting mappings, malformed or unsupported metadata, and artwork from a different source. Assert omission for unresolved, artwork-free, and album rows and verify raw metadata, existing fields, queue eligibility, and artwork access stay unchanged.
- [X] T003 [P] [US1] Extend `apps/player/src/App.test.tsx` to assert that only loaded artwork renders the decorative stain; cover an absent or unrecognized key, pending/missing/failed artwork, duplicate titles with different sources, category and query replacement (including delayed old artwork), empty/error/cleared searches, and unchanged focus and permitted actions.
- [X] T004 [P] [US1] Extend `e2e/player/player.spec.ts` with deterministic player responses for known providers and Unknown. Verify all six computed fills, visible paint around opaque artwork, stable row bounds across load and failure, containment at 320 px and 1024 px including a scrollable list, and no stains in Queue or Now Playing. Keep the existing 40 px artwork and permission assertions; distinguish the vinyl SVG from the new stain SVG.

### Implementation for User Story 1

- [X] T005 [P] [US1] Extend the guest search projection in `backend/app/services/ma_proxy.py`. Use [data-model.md](data-model.md) for `Music Assistant source candidate.provider`, `Music Assistant source candidate.provider_mappings`, `Music Assistant source candidate.provider_domain`, and `Music Assistant source candidate.provider_instance`; resolve provenance only from the result's metadata. Use [data-model.md](data-model.md) for `Search result.artwork_source` and `Search result.has_artwork` when projecting the optional key; preserve the existing `result_id`, `can_queue`, artwork routing, and authorization without adding upstream requests.
- [X] T006 [P] [US1] Update `apps/player/src/services/playerApi.ts` to model [data-model.md](data-model.md)'s `Search result.artwork_source` as the optional known wire key defined by the contract, without changing how search or image URLs are requested.
- [X] T007 [P] [US1] Style the search-only `.search-artwork-slot` and `.search-artwork-stain` in `apps/player/src/styles/player.css` using the contract's isolated stacking, reserved space, centered 145% geometry, and -10° rotation. Keep `.search-artwork` as the clipped 40 px inner frame; scope the existing vinyl sizing rule so it cannot shrink the stain, and prevent it from intercepting pointer events.
- [X] T008 [US1] Integrate the supplied palette and a locally authored irregular inline SVG in `apps/player/src/components/SearchAdd.tsx`. Keep the `.search-artwork-slot` stable, add `.search-artwork-stain` only behind loaded artwork, and apply Unknown on an absent or unrecognized value of [data-model.md](data-model.md)'s `Search result.artwork_source`. Follow [data-model.md](data-model.md)'s `Player artwork state` transitions and keep artwork and decoration tied to `Search result.result_id` as defined in that model. Keep the existing vinyl placeholder and hide the decoration from assistive technology.

**Checkpoint**: US1 delivers independently testable source colors and fallback across all three search tabs without touching playback surfaces.

## Phase 4: Polish & Cross-Cutting Concerns

- [X] T009 Run the focused lint, contract, component, build, and browser commands in `specs/015-add-source-color-stain/quickstart.md`; fix only regressions introduced by US1.
- [ ] T010 Apply the first-use procedure in `specs/015-add-source-color-stain/quickstart.md` against SC-003 in `specs/015-add-source-color-stain/spec.md` once guest participants are available. Record the observed result or flag the measure as pending, separately from automated validation.

**Validation status**: Automated checks passed (17 backend contract, 37 player component, and 19 browser tests). SC-003 remains pending because it requires ten guest participants.

## Dependencies & Execution Order

**Phase order**: Setup → existing foundations → US1 → polish. US1 has no other story dependencies.

| Execution wave | Prerequisites | Tasks |
|---|---|---|
| Setup | None | T001 |
| US1 test coverage | T001 | T002, T003, T004 |
| US1 isolated implementation | T002–T004 | T005, T006, T007 |
| US1 player integration | T006, T007 | T008 |
| Release validation | T005, T008 | T009; then T010 when participants are available |

## Parallel Example: User Story 1

After setup, author the backend contract tests (T002), player component tests (T003), and browser checks (T004) in parallel. Once those assertions are in place, the backend projection (T005), TypeScript model (T006), and stylesheet (T007) can proceed independently. The player integration (T008) uses the agreed API key and CSS classes.

## Implementation Strategy

**MVP first**: Deliver US1 end to end, including Unknown fallback and unstained placeholders, then validate it independently. There are no additional stories, feature flags, or migrations to stage. Record the automated results independently of the participant-based measure.
