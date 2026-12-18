# Implementation Plan: Separate auto-cleaning delay for dashboard invitations

**Branch**: `master` | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

## Summary

Record source at creation and use it for both independent cleanup cutoffs and dashboard card styling. Add the dashboard delay to the existing settings and switch without changing normal invitation expiry or treating legacy invitations as if their source were known.

## Technical Context

- **Language/Version**: Python 3.12+, TypeScript
- **Primary Dependencies**: FastAPI, Pydantic, React, Vite
- **Storage**: SQLite migrations and existing JSON auto-cleaning preference
- **Testing**: pytest, Vitest, Playwright
- **Target Platform**: Home Assistant add-on and browser-based admin panel
- **Project Type**: Add-on web service and admin SPA
- **Performance Goals**: Keep startup and one-minute cleanup cadence; no extra admin request per card
- **Constraints**: Preserve admin authorization, configuration partial updates, and transaction ordering with guest joins; no new dependencies
- **Scale/Scope**: Two creation paths, one existing config section, one overview card variant, one additive migration

## Constitution Check

| Principle | Initial gate and post-design result |
|---|---|
| I. Maintainable design | Pass: one stored source and one existing cleanup service drive selection; no second scheduler or UI-side inference. |
| II. Correctness through tests | Pass: plan focused migration, source creation, validation, threshold, linked device, transaction, and mixed-overview tests. |
| III. Safe evolution | Pass: preserve enabled upgrades with a one-time copy, don't guess historical source, maintain legacy config shapes where consistent with requiring two delays, and preserve non-age lifecycle behavior. |
| IV. Quality gates | Pass: [quickstart](quickstart.md) defines targeted tests, lint/type checks, and admin build. |
| V. Simplicity and documentation | Pass: reuse existing property dialog, card tokens, and config route; update `DOCS.md` with the new setup and upgrade behavior. |

## Project Structure

### Documentation (this feature)

```text
specs/013-add-dashboard-cleanup-delay/
  spec.md
  plan.md
  research.md
  data-model.md
  contracts/admin-invitation-cleanup.md
  quickstart.md
```

### Source Code (repository root)

```text
backend/app/core.py
backend/app/admin_app.py
backend/app/api/v1/admin_invitations.py
backend/app/services/{auto_cleaning,fast_invitations,invitations}.py
backend/migrations/versions/
backend/tests/{contract,integration,unit}/
packages/shared/src/contracts.ts
apps/admin/src/components/{AutoCleaningSettings,InvitationOverview}.tsx
apps/admin/src/services/adminApi.ts
apps/admin/src/styles/admin.css
e2e/admin/
DOCS.md
```

**Structure Decision**: Extend existing backend services, config and invitation contracts, and admin components. No new subsystem or endpoint is needed.

## Phase 0: Outline & Research

[Research decisions](research.md) resolve source attribution, safe upgrade behavior, atomic settings and cleanup, and readable card differentiation. No unresolved technical clarifications remain.

## Phase 1: Design & Contracts

1. Add the source field and the configuration migration together; verify fresh, enabled, and disabled upgrades.
2. Wire explicit source values through both creation paths and admin invitation representations. Compute both age cutoffs in the existing cleanup transaction and retain the device exclusion.
3. Extend the existing settings dialog and shared types. Use the same input bounds for both delays. Style and label dashboard cards in the normal and locally confirmed overview states.
4. Update administrator documentation and verify the journeys in [quickstart.md](quickstart.md).

See the [data model](data-model.md) and [admin contract](contracts/admin-invitation-cleanup.md) for precise behavior.
