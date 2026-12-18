# Implementation Plan: Fast Invitation QR Codes for Home Assistant

**Branch**: `master` (feature directory `011-add-panel-qr`) | **Date**: 2026-12-18 | **Spec**: [spec.md](./spec.md)

## Summary

Add one disabled-by-default fast invitation preset to GuestPlayer admin settings. Ship a small custom Lovelace card that calls the ingress-only creation route as the signed-in HA user. Each trigger uses saved lifetime, usage limit, and privileges to create an immediately valid invitation and return its link for local QR display. Reuse current creation and redemption logic; leave manual creation available and add static QR export to its result.

## Technical Context

**Language/Version**: Python 3.12; TypeScript with Node.js 22 build tooling.

**Primary Dependencies**: Existing FastAPI/Pydantic, React/Vite, local `qrcode`, and Home Assistant Supervisor Ingress.

**Storage**: SQLite configuration singleton and existing invitation tables; migration initializes a disabled preset.

**Testing**: pytest, Vitest/Testing Library, Playwright, and a real Home Assistant Supervisor acceptance run.

**Target Platform**: GuestPlayer add-on on Supervisor 2026.10.4 or newer and a supported Home Assistant dashboard browser.

**Project Type**: Home Assistant add-on with separate admin and guest applications.

**Performance Goals**: 19 of 20 warm dashboard clicks display the new QR code within 1 second; no external QR processing.

**Constraints**: Existing Supervisor identity, GuestPlayer admin allow-list, same-origin CSRF rules, and guest redemption behavior remain in force. No new public admin endpoint, standing invitation URL, or credentials in dashboard configuration.

**Scale/Scope**: One preset per installation, one invitation per successful explicit trigger, and one result on the current dashboard.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Before research | After design |
| --- | --- | --- |
| I. Clear, Maintainable Design | Reuse existing admin/API and invitation boundaries. | Pass: preset validation, transactional creation, and shared link/QR logic have separate responsibilities. |
| II. Correctness Through Tests | Require success, boundary, and failure coverage. | Pass: [quickstart](./quickstart.md) covers migration, validation, authorization, disablement, dashboard behavior, and redemption. |
| III. Safe Evolution | Keep current clients and invitations working. | Pass: additive setting and route, disabled default, unchanged manual flow and auth, no mutation of issued invitations. |
| IV. Quality Gates | Use repository tooling and validate the actual HA integration. | Pass: focused test/build checks and a real Supervisor gate are documented; implementation validation remains pending. |
| V. Simplicity and Documentation | No separate persistence or transport credentials. | Pass: single preset, existing Ingress boundary, local QR rendering, documented setup and failure behavior. |

No exceptions.

## Project Structure

### Documentation (this feature)

```text
specs/011-add-panel-qr/
  spec.md
  plan.md
  research.md
  data-model.md
  contracts/
  quickstart.md
```

### Source Code (repository root)
```text
backend/app/admin_app.py
backend/app/api/v1/admin_invitations.py
backend/app/services/
backend/app/core.py
backend/migrations/versions/
backend/tests/
apps/admin/src/
packages/shared/
e2e/admin/
DOCS.md
```

**Structure Decision**: The admin application owns configuration and creation. Add a separate, self-contained Lovelace build entry in the admin workspace, with a narrow HA Ingress adapter and shared invitation link/QR helpers. Distribute that resource with the add-on release and document installation in `DOCS.md`. The guest application needs no new route or permission.

## Design phases

1. **Phase 0**: Record decisions for HA dashboard transport, persistence, invitation reuse, and QR rendering in [research.md](./research.md).
2. **Phase 1**: Define [data model](./data-model.md), [admin API](./contracts/fast-invitations.md), [dashboard behavior](./contracts/dashboard.md), and [acceptance checks](./quickstart.md).

Implementation and task generation are not part of this plan run.
