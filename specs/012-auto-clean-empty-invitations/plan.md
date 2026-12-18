# Implementation Plan: Auto-cleaning toggle for invitations

**Branch**: `master` (current Git branch) | **Date**: 2026-12-18 | **Spec**: [spec.md](spec.md)

Spec Kit resolves this feature as `012-auto-clean-empty-invitations` from the saved feature directory; no Git branch was created or switched.

## Summary

Add **Auto-cleaning** alongside **Dashboard invitation** in the admin footer, with a separate properties dialog for the delay in minutes. Save the choice through the existing admin configuration API. Extend the existing server-side startup and minute maintenance cycle with an independent, opt-in age rule: delete an invitation when its creation age reaches the saved delay and no device is associated, even if the invitation is still valid. Keep existing expiry cleanup and manual lifecycle rules unchanged.

## Technical Context

**Language/Version**: Python 3.12+; TypeScript 5.7 and React 19.

**Primary Dependencies**: FastAPI/Pydantic, SQLite/Alembic, React/Vite; no new dependencies.

**Storage**: Extend the existing configuration singleton; reuse invitation creation timestamps and device associations.

**Testing**: pytest for migrations, admin config, lifecycle, eligibility, and concurrency; Vitest and Playwright for footer, properties, and persistence flows.

**Target Platform**: Home Assistant GuestPlayer add-on and existing browser-based admin ingress.

**Project Type**: Existing web application with separate admin and guest surfaces.

**Performance Goals**: Check once per minute and on startup; no browser polling or per-invitation jobs.

**Constraints**: Admin-only writes, default off, device associations and current settings checked within the deletion transaction; no changes to guest routes or existing expiry behavior.

**Scale/Scope**: One global preference, one footer control and properties dialog, and one conditional deletion pass in the existing worker lifecycle.

## Constitution Check

| Principle | Before research | Post-design |
|---|---|---|
| I. Clear, Maintainable Design | Reuse config, admin UI patterns, and the cleanup lifecycle. | Pass. Separate the age-based policy from expiry; keep one owner for settings and eligibility. |
| II. Correctness Through Tests | Cover settings, eligibility, and safety boundaries. | Pass. Plan deterministic boundary, upgrade, failure, and transaction-order tests plus a browser journey. |
| III. Safe Evolution | Preserve existing cleanup, admin authorization, and device access. | Pass. Additive config migration defaults off; unrelated config fields and existing expiry/manual behavior remain unchanged. |
| IV. Quality Gates | Use existing project validation tools. | Pass. Quickstart identifies focused suites; implementation also runs the existing formatter, lint, type check, and admin build. |
| V. Simplicity and Documentation | Avoid a new scheduler, API surface, and dependencies. | Pass. Reuse the minute cycle, document behavior in `DOCS.md`, and keep the overview refresh model. |

No exceptions or unresolved clarifications.

## Project Structure

### Documentation (this feature)

- [Research](research.md): maintenance lifecycle, transaction order, and configuration decisions.
- [Data model](data-model.md): preference, timestamp, and device association rules.
- [Admin contract](contracts/admin-auto-cleaning.md): footer interactions, API, and deletion behavior.
- [Quickstart](quickstart.md): focused validation and manual admin journey.

### Source Code (repository root)

```text
backend/
  app/admin_app.py                  # existing admin config and cleanup lifecycle
  app/services/                     # preference parsing and age-based deletion policy
  migrations/versions/              # additive configuration migration
  tests/{contract,integration,unit}/
apps/admin/src/
  App.tsx                           # footer composition
  components/                       # Auto-cleaning control and properties
  services/adminApi.ts              # existing configuration client
  App.test.tsx
packages/shared/src/contracts.ts    # shared configuration types
e2e/admin/configuration.spec.ts
DOCS.md
```

**Structure Decision**: Keep scheduling and config routes in the admin application. Isolate age-based deletion in backend services and consume the same config contract from the new footer control. Reuse the existing dialog and styles without changing Dashboard invitation behavior.
