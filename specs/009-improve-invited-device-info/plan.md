# Implementation Plan: Readable Invited Device Information

**Branch**: `master` (feature `009-improve-invited-device-info`; no branch created) | **Date**: 2026-12-17 | **Spec**: [spec.md](./spec.md)

## Summary

Request optional User-Agent Client Hints on the HTTPS invitation landing response and normalize available details on the existing redemption POST. Persist a model, operating system, and browser summary alongside the registration and return it only through the protected device list. Render a two-line Name cell and format the existing registration timestamp in a separate Joined column. Missing hints never change invitation access or add a guest step.

## Technical Context

**Language/Version**: Python 3.12+; TypeScript and React 19.

**Primary Dependencies**: Existing FastAPI, Starlette, React and Vite; use a maintained Python HTTP Structured Fields parser (such as `http-sfv`) for supported hint shapes and regenerate backend lockfiles if added. No frontend or general-purpose fingerprinting dependency.

**Storage**: SQLite; add nullable `device_summary` in migration `0010` and register it in the runtime migration list. Reuse `devices.created_at`.

**Testing**: pytest (normalization, redemption, migration, ingress contract and integration), Vitest/Testing Library (device table and confirmation), Playwright (admin flow), plus a real HTTPS browser negotiation check.

**Target Platform**: Home Assistant add-on with HTTPS guest redemption through nginx and a separate ingress-protected administrator UI; support browsers without Client Hints.

**Project Type**: Existing full-stack web application; no new services.

**Performance Goals**: No additional requests to complete a join or render the Devices list. Show the summary on the first administrator list load after redemption commits.

**Constraints**: Best-effort, bounded metadata; unchanged authorization, response/cookie behavior, usage counting, and recognized-session reuse. No cross-origin opt-in configuration, model inference, new raw-header logging, or historical data rewrite.

**Scale/Scope**: One invitation response/registration flow, one additive admin list field, one table column, and targeted regression coverage.

## Constitution Check

| Gate | Before research | After design |
| --- | --- | --- |
| I. Clear, Maintainable Design | Pass: use the existing invitation and admin list paths. | Pass: normalize optional metadata independently of authorization and format timestamps in the UI. |
| II. Correctness Through Tests | Pass: plan focused happy-path, fallback, and regression coverage. | Pass: cover malformed and missing hints, first join, reuse, rejected access, legacy migration, time-zone rollover, and duplicate labels. |
| III. Safe Evolution | Pass: preserve existing invitation and device behavior. | Pass: additive migration and admin contract, legacy labels preserved, no changes to guest request body, cookie, or privileges. |
| IV. Quality Gates | Pass: use repository tools. | Pass: targeted pytest, Ruff, Vitest, type check, formatting, admin build, and Playwright commands are in the quickstart. |
| V. Simplicity and Documentation | Pass: reuse current timestamp and endpoints. | Pass: one optional summary, no backfill or new lifecycle; design and contracts document fallback and retention. |

Deterministic fixtures cover outcomes without depending on external services. The manual HTTPS check supplements, rather than replaces, those fixtures. No exceptions required.

## Project Structure

### Documentation (this feature)

```text
specs/009-improve-invited-device-info/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/
    └── invited-device-info.md
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── api/v1/{invitation,admin_invitations}.py
│   ├── core.py
│   └── services/{access_tokens,invitations,device_summary}.py
├── migrations/versions/             # add 0010_device_summary.py
└── tests/
apps/admin/src/
├── App.tsx
├── App.test.tsx
└── components/DeviceList.tsx
packages/shared/src/contracts.ts
e2e/admin/invitations.spec.ts
```

**Structure Decision**: Keep hint parsing and normalization in a small backend helper. The guest route supplies normalized display data only when creating a registration; the existing redemption transaction writes it. The admin service exposes the typed summary without changing the existing sort rule or deactivation identity. `DeviceList` renders it and the existing confirmation uses the compatible `name` value.
