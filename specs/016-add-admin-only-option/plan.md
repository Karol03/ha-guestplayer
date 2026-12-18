# Implementation Plan: Add Admin Only Option

**Branch**: `master` (Spec Kit feature ID `016-add-admin-only-option`) | **Date**: 2026-12-18 | **Spec**: [spec.md](./spec.md)

## Summary

Add a restart-applied Home Assistant add-on option that preserves the current administrator policy by default and lets any verified Home Assistant user operate the admin panel when explicitly off. Set static `panel_admin: false` to let Supervisor route regular users to ingress, and keep actual panel authorization in the admin backend. Leave the guest player and administrator-only maintenance unchanged.

## Technical Context

**Language/Version**: Python 3.12+ (3.12 in the image), Bash, YAML, TypeScript (Node 22 image)

**Primary Dependencies**: Home Assistant Supervisor 2026.10.4+, FastAPI, Pydantic, nginx

**Storage**: Home Assistant add-on options for policy; existing SQLite administrator allow-list, no migration

**Testing**: pytest contract and integration suites; TypeScript type check; real Home Assistant ingress role matrix

**Target Platform**: Home Assistant add-on on Linux amd64 and aarch64

**Project Type**: Containerized Home Assistant add-on with separate guest and admin services

**Performance Goals**: No new network calls or persistent writes during authorization; reuse existing restricted-mode lookup

**Constraints**: Only explicit false permits all logged-in users. Never trust a request outside the existing Supervisor ingress boundary. Preserve the supported Supervisor gate, API request-origin defenses, allow-list validation, and guest/admin service isolation.

**Scale/Scope**: One add-on preference, shared admin access policy, narrow config contract change, localized option help, and documentation; no new services.

## Constitution Check

| Principle | Design and delivery gate |
|---|---|
| I. Clear, Maintainable Design | Verify ingress identity once per check and use explicit panel and maintenance policies shared by assets and API routes. |
| II. Correctness Through Tests | Cover both modes, invalid configuration, verified roles, asset/API consistency, denied maintenance, and unchanged guest isolation. Validate the real Supervisor handoff before delivery. |
| III. Safe Evolution | Default to the existing policy; preserve allow-list data and restricted response behavior. In delegated mode, omit the allow-list only for users who could not read it before. |
| IV. Quality Gates | Run targeted backend tests and lint, shell syntax and manifest checks, TypeScript checks/build for the contract change, and the Home Assistant role matrix in [quickstart.md](./quickstart.md). |
| V. Simplicity and Documentation | Reuse existing startup, ingress, and storage. Update `DOCS.md` and English and Polish option descriptions. Document that sidebar visibility is not authorization. |

**Pre-research gate**: Pass; no new dependencies or policy exceptions are required.  
**Post-design gate**: Pass; [research](./research.md) resolves the platform constraints, and the [contract](./contracts/admin-panel-access.md) preserves the existing trust boundary and upgrade default. Live Home Assistant validation remains an implementation release gate.

## Project Structure

### Documentation (this feature)

```text
specs/016-add-admin-only-option/
  spec.md
  plan.md
  research.md
  data-model.md
  quickstart.md
  contracts/admin-panel-access.md
```

### Source Code (repository root)

```text
config.yaml                          # Manifest and boolean default/schema
start.sh                             # Load/pass policy to admin process
translations/en.yaml                 # Home Assistant option label and help
translations/pl.yaml
backend/app/auth/admin.py            # Ingress identity and access policies
backend/app/admin_app.py             # Panel assets, configuration and maintenance
backend/app/api/v1/admin_invitations.py
backend/tests/contract/
backend/tests/integration/
packages/shared/src/contracts.ts     # Optional delegated config field
DOCS.md
```

**Structure Decision**: Extend existing entry points. Keep nginx's trust boundary and public guest service unchanged. See [data-model.md](./data-model.md) for mode transitions and [quickstart.md](./quickstart.md) for the validation matrix.
