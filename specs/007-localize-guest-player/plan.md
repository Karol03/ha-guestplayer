# Implementation Plan: Polish and English Guest Player

**Branch**: `master` (Spec Kit feature identifier: `007-localize-guest-player`) | **Date**: 2026-12-17 | **Spec**: [spec.md](./spec.md)

## Summary

Localize the guest player without changing playback, permissions, or transport schemas. Choose the initial language from a saved override or ranked browser preferences, with English as fallback. Render Polish and English from local catalogs and verify UTF-8 across assets, HTTP, and bidirectional WebSocket traffic, including the Music Assistant connection.

## Technical Context

**Language/Version**: TypeScript 5.7 / React 19; Python 3.12+ for the guest service.  
**Primary Dependencies**: Vite 6, browser language/storage APIs, FastAPI/Starlette, and Python `websockets`; no new dependencies.  
**Storage**: One browser-local explicit language choice; no server persistence or migration.  
**Testing**: Vitest + Testing Library, Playwright, and pytest with the existing fake Music Assistant.  
**Target Platform**: GuestPlayer's existing desktop/mobile browsers and Home Assistant add-on guest service.  
**Project Type**: Browser player with HTTP and WebSocket services.  
**Performance Goals**: Correct language on first player render; switch in under one second without reload or extra requests.  
**Constraints**: UTF-8 applies end to end to player text. Preserve current JSON schemas, socket limits, session behavior, permissions, and source metadata.  
**Scale/Scope**: Two languages for the guest player only, including states after its shell has loaded. Excludes invitation redemption, generic unauthenticated 404, and admin UI.

## Constitution Check

| Principle | Before research | After design |
| --- | --- | --- |
| I. Clear, Maintainable Design | Centralize selection and copy; keep encoding at existing boundaries. | One localization module and matching catalogs; no localization logic in the proxy. |
| II. Correctness Through Tests | Cover browser choice, failure paths, and fidelity in both directions. | Unit/UI cases plus HTTP and WebSocket round trips using the fake music service. |
| III. Safe Evolution | Do not change access, APIs, schemas, or metadata. | A browser-local preference is the only new persisted data; no migration or transport change planned. |
| IV. Quality Gates | Use existing tooling. | [Quickstart](./quickstart.md) defines focused gates; run UI/browser/protocol checks when implemented. |
| V. Simplicity and Documentation | No dependency expansion without need. | Native browser APIs and existing UTF-8 transport; documented boundaries and fallback behavior. |

Both gates pass; no exceptions or unresolved design questions.

## Project Structure

### Documentation (this feature)

```text
specs/007-localize-guest-player/
  spec.md
  plan.md
  research.md
  data-model.md
  contracts/player-localization.md
  quickstart.md
```

### Source Code (repository root)

```text
apps/player/
  index.html
  src/
    main.tsx
    pages/PlayerPage.tsx
    components/
    services/
backend/
  app/api/v1/player.py
  app/guest_app.py
  app/services/{ma_proxy,music_assistant}.py
  tests/{contract,integration}/
e2e/player/player.spec.ts
```

**Structure Decision**: Keep locale selection, both translation catalogs, and error presentation in `apps/player/src`. Keep the player page mounted across language changes. Add protocol checks to existing backend tests; change production transport code only if those tests expose a fidelity gap.

## Phase 0: Research

See [research.md](./research.md) for browser precedence, translation ownership, and encoding decisions. Existing transports already use the correct primitives; exact decoded values matter, not the appearance of JSON escapes.

## Phase 1: Design

Use the [data model](./data-model.md) and [interface contract](./contracts/player-localization.md) to implement selection before first render, expose the switch in the shared player shell, translate player-owned text in place, and validate both language behavior and UTF-8 with the [quickstart](./quickstart.md).
