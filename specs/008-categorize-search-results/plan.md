# Implementation Plan: Categorized Guestplayer Search Results

**Branch**: `master` (feature ID: `008-categorize-search-results`) | **Date**: 2026-12-17 | **Spec**: [spec.md](./spec.md)

## Summary

Show **Songs** by default in a fresh player view, with **Artists** and **Playlists** available for the same query. Keep the active category while the guest searches again or changes language. Extend the existing search response with artists without removing its legacy album field. Render only the selected category, never display standalone albums, and keep artists browse-only.

## Technical Context

**Language/Version**: TypeScript 5.7 / React 19; Python 3.12+ / FastAPI.

**Primary Dependencies**: Existing React/Vite player and Music Assistant WebSocket client. No new dependencies.

**Storage**: Transient player state; no persisted category preference or schema changes.

**Testing**: Vitest and Testing Library for the player, pytest with the Music Assistant fake for API and authorization, and Playwright for the integrated guest flow.

**Target Platform**: Existing mobile and desktop Guestplayer browsers, including touch and keyboard use in English or Polish.

**Project Type**: Home Assistant add-on with a browser player and FastAPI guest backend.

**Performance Goals**: One upstream search per dispatched query; category changes display already loaded results without a request or loading delay. Keep the existing debounce, explicit-submit behavior, search limit, and rate limit.

**Constraints**: Preserve search and queue permissions, same-device queue offers, query encoding, and the existing disabled/offline behavior. Distinguish a failed dispatched search from a successful empty search.

**Scale/Scope**: One search view, one existing guest endpoint, one existing upstream command, and their tests. No admin UI or playback redesign.

## Constitution Check

| Principle | Pre-design gate | Post-design result |
|---|---|---|
| I. Clear, Maintainable Design | Reuse search, result mapping, localization, and queue paths. | Pass: one query lifecycle and one category selector; no parallel search pipeline. |
| II. Correctness Through Tests | Plan focused success, failure, and boundary tests. | Pass: quickstart covers typed buckets, default selection, stale results, failure/empty states, and the queue authorization boundary. |
| III. Safe Evolution | Keep existing successful API fields and public behavior outside the specified change. | Pass: `artists` is additive; albums stay in the API, not the new UI; upstream failure is explicitly documented as an error. |
| IV. Quality Gates | Identify narrow existing validation commands. | Pass: quickstart lists whitespace, lint, test, type-check, and build checks. |
| V. Simplicity and Documentation | Avoid persistent state and speculative interactions. | Pass: category state is view-local; the API and UI contracts document the compatibility and security invariants. |

No exceptions or unresolved clarifications.

## Project Structure

### Documentation (this feature)

```text
specs/008-categorize-search-results/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/
    ├── player-search-api.md
    └── search-categories-ui.md
```

### Source Code (repository root)

```text
apps/player/src/
├── components/SearchAdd.tsx
├── localization/messages.ts
├── services/playerApi.ts
└── App.test.tsx
backend/app/
├── api/v1/player.py
└── services/ma_proxy.py
backend/tests/
├── contract/test_player_queue_search.py
└── fake_music_assistant.py
e2e/player/
└── player.spec.ts
```

**Structure Decision**: Keep search interaction state in the existing player search component; extend the existing API client, proxy, and route rather than creating a second search path. Use the existing player styles, localized messages, fake, and test suites. Implementation tasks are generated separately by `/speckit-tasks`.
