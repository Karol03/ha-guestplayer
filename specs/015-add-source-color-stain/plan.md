# Implementation Plan: Source-Colored Search Artwork Stains

**Branch**: `master` | **Feature**: `015-add-source-color-stain` | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

## Summary

Normalize Music Assistant result providers into five supported source categories in the existing guest search response. The player uses the specified palette, including Unknown, to render a decorative paint stain behind loaded artwork in Songs, Artists, and Playlists. Keep the 40 px thumbnail and the existing vinyl placeholder; scale the supplied 145% stain and -10° rotation relative to that thumbnail.

## Technical Context

| Area | Decision |
|---|---|
| Language and platform | Python 3.12+, TypeScript 5.7, React 19; Home Assistant add-on with desktop and mobile guest browsers. |
| Dependencies and storage | Existing FastAPI guest API, Music Assistant WebSocket client, and Vite player. No new dependencies, storage, or configuration. |
| Testing | pytest with fake Music Assistant results, Vitest/Testing Library for artwork lifecycle and accessibility, and Playwright Chromium for visible geometry and layout. |
| Performance | Resolve sources from metadata already returned by search. No new upstream calls, assets to fetch, or layout shifts when artwork loads. |
| Scope and constraints | Search only, three visible categories, existing search limits. Keep current authorization, artwork delivery, queue behavior, and response fields. Never expose raw provider metadata. |

## Constitution Check

**Pre-research and post-design result: pass.**

| Principle | Design and delivery gate |
|---|---|
| I. Clear, Maintainable Design | Resolve provenance once in the guest search projection; keep palette and rendering in the player. |
| II. Correctness Through Tests | Exercise direct and mapped sources, ambiguous and malformed metadata, missing or failed artwork, result replacement, and narrow layouts. |
| III. Safe Evolution | Add an optional field only for eligible search rows; keep existing permissions, artwork route, queue offers, and playback payloads. |
| IV. Quality Gates | Run the focused lint, contract, component, build, and browser checks in [quickstart.md](quickstart.md). |
| V. Simplicity and Documentation | Reuse the artwork component and fixtures; add one inline decorative shape and no new service, network round trip, or migration. |

## Project Structure

### Documentation (this feature)

- [spec.md](spec.md) and this implementation plan
- [research.md](research.md) for provider and layout decisions
- [data-model.md](data-model.md) and [contracts/search-artwork-stain.md](contracts/search-artwork-stain.md) for the API and UI
- [quickstart.md](quickstart.md) for validation; `tasks.md` is produced separately

### Source Code (repository root)

| Area | Files |
|---|---|
| Guest search projection and contract coverage | `backend/app/services/ma_proxy.py`, `backend/tests/contract/test_player_queue_search.py` |
| Player search model, rendering, and styles | `apps/player/src/services/playerApi.ts`, `apps/player/src/components/SearchAdd.tsx`, `apps/player/src/styles/player.css` |
| UI and browser coverage | `apps/player/src/App.test.tsx`, `e2e/player/player.spec.ts`, existing test fixtures |

**Structure Decision**: Extend feature 014's search response and thumbnail component in place. API projection sends a finite source key only when artwork is offered; the player controls styling and uses Unknown if the key is missing or unrecognized.

## Phase 1 Design

1. Resolve the provider from the result's own Music Assistant metadata using [data-model.md](data-model.md). Leave artwork extraction, result identity, and queue eligibility independent of source.
2. Render one local decorative SVG paint stain behind loaded thumbnails, using the [contract](contracts/search-artwork-stain.md). Reserve its space independently of image loading and keep the existing clipping on the artwork itself, not on the stain.
3. Validate backend and player behavior with fixtures, then check computed color, paint visibility, and row geometry in Chromium at phone and desktop widths as described in the [quickstart](quickstart.md).
