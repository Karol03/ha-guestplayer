# Implementation Plan: Admin Invitation Management

**Branch**: `002-admin-invitation-management` | **Date**: 2026-12-16 | **Spec**: [spec.md](./spec.md)

## Summary

Add an ingress-only Home Assistant administration experience for managing registered devices and invitations. Extend the existing FastAPI/SQLite backend with invitation and device persistence, validated invitation-token generation, list/deactivation endpoints, and migration support. Extend the existing React/Vite admin panel with device and invitation views, generation form, validation feedback, confirmation flows, and QR/token output.

## Technical Context

**Language/Version**: Python 3.12+; TypeScript/React 19

**Primary Dependencies**: FastAPI, Pydantic 2, SQLite, React 19, Vite, Vitest, Playwright; add a maintained QR-code encoder for the admin workspace

**Storage**: Existing SQLite database with numbered migrations and WAL mode

**Testing**: pytest/TestClient for backend contract and integration coverage; Vitest/Testing Library for admin UI; Playwright for ingress and end-to-end admin journeys

**Target Platform**: Home Assistant add-on, accessed through the authenticated Home Assistant panel/ingress path; no public-internet admin exposure

**Project Type**: Full-stack web application embedded in a Home Assistant add-on

**Performance Goals**: Admin lists and generation results should be usable within 5 seconds under the specified acceptance workload; deactivation must take effect on the next authorization/access attempt

**Constraints**: Preserve existing ingress checks and admin authorization; start date cannot be earlier than current time; end date must be after start and no more than one year ahead; usage limit is 1–16; token contains 64 cryptographically secure random bytes before base64 encoding; direct internet access is unsupported and must remain blocked

**Scale/Scope**: Two administrative lists, one invitation-generation flow, two deactivation actions, three new persisted entities/relationships, and focused backend/frontend/e2e tests; no redesign of general authentication or player UI

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **Clear, Maintainable Design**: PASS — keep persistence, validation, API handlers, and UI concerns separated using the repository's existing module boundaries.
- **Correctness Through Tests**: PASS — add focused success, error, boundary, deactivation, token, migration, and ingress tests.
- **Safe Evolution**: PASS — use a new numbered migration, additive admin endpoints, and preserve existing routes and schemas.
- **Quality Gates**: PASS — plan includes existing typecheck, build, pytest, Vitest, and Playwright checks.
- **Simplicity and Documentation**: PASS — reuse the current admin shell and API client; document the contract, invariants, and validation scenarios in this feature directory.
- **Quality Standards**: PASS — use explicit validation and surfaced errors; avoid broad catches and silent fallbacks.
- **Development Workflow**: PASS — scope is limited to admin invitation/device management and the required ingress behavior.

## Project Structure

### Documentation (this feature)

```text
specs/002-admin-invitation-management/
├── plan.md
├── research.md
├── data-model.md
├── contracts/
│   └── admin-invitations.md
├── quickstart.md
└── tasks.md              # created by /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── api/v1/
│   │   └── admin_invitations.py
│   ├── services/
│   │   └── invitations.py
│   └── main.py                         # migration registration and route compatibility
├── migrations/versions/
│   └── 0003_admin_invitations.py
└── tests/
    ├── contract/
    │   └── test_admin_invitations_api.py
    └── integration/
        └── test_admin_invitations_journey.py

apps/admin/src/
├── App.tsx                             # admin page composition
├── components/
│   ├── DeviceList.tsx
│   ├── InvitationList.tsx
│   └── InvitationGenerator.tsx
├── services/
│   └── adminApi.ts                     # typed admin invitation calls
├── types/
│   └── invitations.ts
├── App.test.tsx
└── styles/admin.css

e2e/admin/
└── invitations.spec.ts

packages/shared/src/
└── contracts.ts                         # shared response/status types where useful
```

**Structure Decision**: Use the existing single FastAPI backend plus React admin workspace. Keep invitation business rules in a backend service, expose them through a dedicated admin API module, and compose the existing admin page from focused components. Use the established SQLite migration sequence rather than introducing a new persistence layer.

## Complexity Tracking

No constitution violations identified.
