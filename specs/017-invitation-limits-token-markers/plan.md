# Implementation Plan: Invitation Limits and Token Markers

**Branch**: `master` (Spec Kit feature ID: `017-invitation-limits-token-markers`) | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

## Summary

Enforce 32 registrations per invitation and a shared cap of 16 retained invitation groups. Allocate one stable, installation-wide unique marker from the exact 512-pair catalog for every retained access token. Show it on admin device tiles and on guest queue entries matched to acknowledged additions, using one shared local renderer and no queue typography changes.

## Technical Context

**Language/Version**: Python 3.12+, TypeScript 5.7, React 19  
**Primary Dependencies**: FastAPI/Pydantic, SQLite, React/Vite, existing Music Assistant JSON-RPC client  
**Storage**: Existing add-on SQLite database; transient queue attribution in the existing player proxy process  
**Testing**: pytest, Vitest/Testing Library, TypeScript checks, Vite builds, Playwright  
**Target Platform**: Home Assistant add-on with desktop/mobile admin and guest browsers  
**Project Type**: Backend with separate admin and guest web apps in one npm workspace  
**Performance Goals**: Bound marker selection to 512 slots; reuse queue reads for attribution and add no per-row network requests  
**Constraints**: Exact marker catalog and SVG geometry, stable marker IDs, no new dependencies, no credential exposure, preserve queue privileges and typography  
**Scale/Scope**: 16 retained invitation groups and 512 retained access-token markers per installation; pre-existing excess groups remain manageable, but excess tokens require cleanup before upgrade

## Constitution Check

| Principle | Before research | After design |
|-----------|-----------------|--------------|
| I. Maintainable design | Reuse existing invitation, device and queue boundaries. | Pass: one allocator, one renderer and one queue projection; attribution is distinct from quota accounting. |
| II. Correctness through tests | Cover caps, migration and presentation, including failure/concurrency. | Pass: the [quickstart](quickstart.md) defines focused automated and end-to-end gates. |
| III. Safe evolution | Preserve existing credentials, data, authorization and playback. | Pass: transactional migration and non-destructive overflow preflight; additive marker fields; queue attribution never grants permissions. |
| IV. Quality gates | Use existing repository tooling. | Pass: targeted tests, lint, build and user journeys are specified for implementation. |
| V. Simplicity and documentation | Avoid new infrastructure and speculative behavior. | Pass: statically defined marks, volatile queue attribution and documented operational limits. |

## Project Structure

### Documentation (this feature)

```text
specs/017-invitation-limits-token-markers/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/
    ├── invitations-and-markers.md
    └── marker-catalog.md
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── core.py
│   ├── api/v1/
│   └── services/       # invitations, fast_invitations, access_tokens, ma_proxy
├── migrations/versions/
└── tests/{contract,integration,unit}/
apps/admin/src/         # invitation forms, dashboard card and device tiles
apps/player/src/        # queue rows and player state types
packages/shared/src/    # common marker contract, registry and renderer
e2e/{admin,player}/
DOCS.md
```

**Structure Decision**: Extend existing flows and shared workspace components. Keep write-side marker assignment with redemption, invitation counts inside the shared creation transaction, and best-effort queue matching in the Music Assistant proxy. Queue output carries only a marker pair, not the underlying identity.

## Implementation Sequence

1. Add an upgrade preflight and migration. Preserve all invitation and device data, widen the SQLite allowance check, backfill stable slots, and reject over-capacity upgrades before making changes.
2. Update both invitation input paths, enforce the serialized group cap, and allocate marker slots within the existing redemption transaction. Expose marker capacity in the authenticated admin overview.
3. Implement the shared [marker catalog](contracts/marker-catalog.md) and display it on device tiles. Add bounded queue matching and expose optional markers via the common queue projection for REST and WebSocket.
4. Update operational documentation and run the [validation guide](quickstart.md). No compatibility exception or new dependency is required.
