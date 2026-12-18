# Implementation Plan: Guestplayer Search Result Images

**Branch**: `master` (no feature branch created) | **Feature**: `014-add-search-result-images` | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

## Summary

Add a 40 CSS pixel thumbnail on the left of Songs, Artists, and Playlists search rows. Use a decorative vinyl-record placeholder in the player's palette while artwork loads or when it is unavailable. Use the existing result ID to retrieve eligible artwork from the Guestplayer origin without exposing Music Assistant addresses or credentials. Queue and Now Playing render exactly as before, with no artwork slot.

## Technical Context

**Language/Version**: Python 3.12+; TypeScript 5.7 and React 19.

**Primary Dependencies**: FastAPI, existing Music Assistant WebSocket client, HTTPX (currently test-only; promote to runtime), Vite.

**Storage**: Bounded, expiring artwork offers in guest-process memory; no database or configuration changes.

**Testing**: pytest against deterministic fake Music Assistant search and image responses; Vitest and Testing Library for rendering and fallback; Playwright Chromium for the guest journey and layout.

**Target Platform**: Home Assistant add-on guest web app, desktop and mobile browsers.

**Project Type**: Web application with a guest API and a browser player.

**Performance Goals**: Do not fetch artwork on the search response path. No row movement on image completion; fetch only for mounted results in the visible category. Request the upstream 80-pixel variant.

**Constraints**: Keep player CSP, queue behavior, and search authorization intact. Use only a fixed path on the configured Music Assistant origin, with a bounded 3-second overall fetch, 256 KiB response limit, and 16 concurrent upstream reads. Fetch failures degrade to the placeholder.

**Scale/Scope**: Existing search requests up to 10 items per type. Three rendered categories; no album thumbnails, queue thumbnails, or Now Playing thumbnails.

## Constitution Check

*Gate: passed before research and after design.*

| Principle | Design and delivery gate |
|---|---|
| I. Clear, Maintainable Design | Keep source selection and retrieval in a narrow backend artwork boundary; `SearchAdd` alone owns artwork presentation. |
| II. Correctness Through Tests | Cover valid artwork, missing and delayed assets, rejected sources, access boundaries, and regressions in queue and Now Playing with focused tests and fake upstream data. |
| III. Safe Evolution | Add an optional field and route only; do not change existing search categories, state/queue payloads, result IDs, or player actions. |
| IV. Quality Gates | Run targeted lint, type checks, tests, and player build from the [quickstart](quickstart.md); no live service required for deterministic validation. |
| V. Simplicity and Documentation | No new storage or admin settings; use the documented upstream ID route and existing player auth and palette. Unsupported upstream references intentionally fall back. |

## Project Structure

### Documentation (this feature)

```text
specs/014-add-search-result-images/
  spec.md
  plan.md
  research.md
  data-model.md
  quickstart.md
  contracts/search-artwork.md
```

### Source Code (repository root)

```text
backend/app/api/v1/player.py
backend/app/services/ma_proxy.py
backend/app/services/search_artwork.py
backend/pyproject.toml
backend/requirements.txt
backend/requirements-test.txt
backend/tests/contract/test_player_queue_search.py
backend/tests/fake_music_assistant.py
apps/player/src/services/playerApi.ts
apps/player/src/components/SearchAdd.tsx
apps/player/src/styles/player.css
apps/player/src/App.test.tsx
e2e/player/player.spec.ts
```

**Structure Decision**: Extend existing search projection and player API with a small server-side artwork service; confine frontend changes to the search path and leave shared queue and Now Playing renderers untouched.

## Phase 0: Research

[Research](research.md) resolves the upstream artwork reference, authorization, transport, compatibility fallback, and presentation decisions.

## Phase 1: Design

1. Select an eligible artwork reference at result projection time and record a bounded offer independent of queue offers. Return a fetch hint only when an offer is stored.
2. Resolve artwork via the guarded player route from the same device, enforce upstream safety and resource limits, and return a raster image or a generic failure. See the [data model](data-model.md) and [contract](contracts/search-artwork.md).
3. Give search results a fixed leading artwork slot keyed to result identity. Reveal the image only after load; keep the local vinyl placeholder otherwise. Do not mount thumbnails in inactive categories, queue, or Now Playing.
4. Validate the existing category, permissions, and queue workflows alongside new artwork behavior using the [quickstart](quickstart.md).

## Complexity Tracking

No constitution exceptions.
