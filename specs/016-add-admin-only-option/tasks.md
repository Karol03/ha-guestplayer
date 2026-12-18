---
description: "Implementation tasks for the Admin only add-on option"
---

# Tasks: Add Admin Only Option

**Input**: Design documents in `specs/016-add-admin-only-option/`

**Prerequisites**: [Plan](plan.md), [specification](spec.md), [research](research.md), [data model](data-model.md), [panel access contract](contracts/admin-panel-access.md), and [quickstart](quickstart.md).

**Tests**: Implement the focused acceptance and regression checks from the specification and constitution. Run the new behavior checks before implementation; existing restricted-access regression cases should already pass.

## Format: `Tnnn [P?] [Story?] Description`

- **[P]**: Can run alongside the other identified work once its prerequisites are complete.
- **[US1] / [US2]**: Links a task to its user story. Paths are relative to the repository root.

## Phase 1: Setup

**Purpose**: Establish a baseline without changing existing ingress behavior.

- [X] T001 Run the existing admin configuration and app-isolation tests in `backend/tests/contract/test_admin_config_api.py` and `backend/tests/integration/test_app_isolation.py` using `specs/016-add-admin-only-option/quickstart.md`; confirm the current manifest in `config.yaml` and preserve unrelated edits.

## Phase 2: Foundational

**Purpose**: Separate ingress identity verification from the existing administrator policy without changing access.

- [X] T002 Factor reusable verified identity and strict administrator-policy checks in `backend/app/auth/admin.py`, keeping existing callers strictly authorized and preserving CSRF, readiness, and denial semantics. Implement `Verified ingress identity.User ID`, `Verified ingress identity.Source and ingress token`, and `Verified ingress identity.Groups` per [data-model.md: Verified ingress identity](data-model.md#verified-ingress-identity) and `Administrator allow-list.Storage` and `Administrator allow-list.Meaning` per [data-model.md: Administrator allow-list](data-model.md#administrator-allow-list).

**Checkpoint**: Existing restricted-mode tests still pass; no non-admin ingress has been enabled.

## Phase 3: User Story 1 - Keep the panel restricted to administrators (P1, MVP)

**Goal**: Preserve access for allowed Home Assistant administrators and deny all other users when the option is on, absent, or invalid.

**Independent test**: For omitted and explicitly on settings, open the panel and manage an invitation with an allowed administrator. Confirm that an excluded administrator and a regular signed-in user cannot do either, and that invalid configuration never widens access.

### Tests for User Story 1

- [X] T003 [P] [US1] Add focused startup-option coverage in `backend/tests/contract/test_admin_only_options.py` for absent, on, off, and invalid input, confirming only an actual JSON `false` yields the delegated mode value that will be used in US2.
- [X] T004 [P] [US1] Cover default and explicit-on cases, including an excluded administrator, in `backend/tests/integration/test_app_isolation.py`; retain the existing invalid or missing allow-list coverage in `backend/tests/contract/test_admin_invitations_api.py`.

### Implementation for User Story 1

- [X] T005 [P] [US1] Load `admin_only` using the existing options path in `start.sh` and forward its normalized value only to the admin process; warn on a non-boolean value without logging its contents. Implement `Add-on setting.admin_only` per [data-model.md: Add-on setting](data-model.md#add-on-setting) and the existing startup configuration conventions.
- [X] T006 [P] [US1] Declare the `admin_only` boolean option and restrictive default in `config.yaml`, keeping `panel_admin: true` until US2 is ready; apply `Add-on setting.admin_only` per [data-model.md: Add-on setting](data-model.md#add-on-setting).

**Checkpoint**: The default and on mode are ready to demonstrate independently. This is a compatibility checkpoint, not a release of the complete toggle.

## Phase 4: User Story 2 - Let signed-in users manage guest access (P2)

**Goal**: Enable ordinary panel operations for any verified Home Assistant user when explicitly off, without expanding access to maintenance or changing the guest service.

**Independent test**: Disable the option and restart. A regular user can open the panel, manage an invitation and device, and change a guest setting. Signed-out users and unauthorized maintenance requests remain denied. Restart with the option on and confirm the original access rules return without rewriting the allow-list.

### Tests for User Story 2

- [X] T007 [P] [US2] Extend `backend/tests/contract/test_admin_config_api.py` and `backend/tests/contract/test_admin_health_api.py` with ordinary delegated reads and writes, omitted allow-list on delegated reads (including invalid stored data), preserved ingress and CSRF requirements, and denied maintenance including atomic rejection of mixed allow-list updates.
- [X] T008 [P] [US2] Add delegated invitation, dashboard generation, and device management coverage in `backend/tests/contract/test_admin_invitations_api.py`; check assets, policy switch-back, unavailable or unverified ingress, and public isolation in `backend/tests/integration/test_app_isolation.py`; cover dashboard role handling in `apps/admin/src/dashboard/FastInvitationCard.test.ts`.

### Implementation for User Story 2

- [X] T009 [P] [US2] Apply explicit off mode to ordinary panel authorization in `backend/app/auth/admin.py`, sharing it between panel assets and normal API dependencies, including the routes in `backend/app/api/v1/admin_invitations.py`. Keep a strict maintenance check; enforce `Add-on setting.admin_only` per [data-model.md: Add-on setting](data-model.md#add-on-setting) and `Administrator allow-list.Relationship` per [data-model.md: Administrator allow-list](data-model.md#administrator-allow-list).
- [X] T010 [P] [US2] Make the administrator allow-list optional in `packages/shared/src/contracts.ts`; let the server authorize dashboard users in `apps/admin/src/dashboard/FastInvitationCard.ts`, and update access wording in `apps/admin/src/dashboard/ingressClient.ts` and `apps/admin/src/qr.tsx`.
- [X] T011 [US2] Wire normal config and health operations to the panel policy in `backend/app/admin_app.py`, keeping diagnostics, backups, and allow-list reads and updates under the strict policy. Check denied mixed updates before any write, preserve the current response for eligible administrators, and apply `Administrator allow-list.Relationship` per [data-model.md: Administrator allow-list](data-model.md#administrator-allow-list).
- [X] T012 [US2] After the backend authorization tests pass, set static `panel_admin: false` in `config.yaml` so Supervisor can route ordinary authenticated users; keep the nginx ingress-only boundary in `rootfs/etc/nginx/nginx.conf` unchanged.

**Checkpoint**: Both access modes are enforced at panel entry and on API requests. The public guest player behaves as before.

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T013 Update `translations/en.yaml`, `translations/pl.yaml`, and `DOCS.md` with the option label, restrictive default, restart requirement, delegated permissions, sidebar behavior, and unchanged guest access.
- [X] T014 Run the targeted pytest, lint, Bash syntax, TypeScript, admin build, and container checks in `specs/016-add-admin-only-option/quickstart.md`, recording any environment-limited checks rather than treating skips as passes.
- [ ] T015 Run the on/off/back-on role matrix, configuration and translation checks, and guest smoke test on a supported Home Assistant installation following `specs/016-add-admin-only-option/quickstart.md`. Treat this live pass as a release gate.

Local validation passed: 81 backend tests, 6 nginx tests in Linux, 31 frontend tests, lint, TypeScript, Bash syntax, and the production image build. Container restarts with a stub Supervisor version check confirmed missing, false, true, and invalid settings. T015 remains open because no live Home Assistant Supervisor installation was available.

## Dependencies & Execution Order

### Phase Dependencies

`Setup -> Foundational -> US1 (restricted checkpoint) -> US2 (explicit delegation) -> Polish and release validation`

### User Story Dependencies

- **US1** depends on the shared identity and administrator policy only. It can be demonstrated without exposing non-admin ingress.
- **US2** uses US1's startup setting and default manifest option. Its off-mode acceptance test is separate from the on/default test.

### Within Each User Story

- `T001 -> T002 -> (T003, T004) -> (T005, T006)`.
- After the US1 checkpoint, `(T007, T008) -> (T009, T010)`. `T011` consumes `T009`'s policy. Run the backend suite against `T009` and `T011` before `T012`; finish `T010` before the cross-cutting type and build checks.
- Finish the US2 integration before `T013 -> T014 -> T015`. Do not publish the static ingress change without its corresponding backend policy.

### Parallel Opportunities

- US1: The startup option test and restricted-role regressions use separate files. The startup loader and manifest option can also be implemented in parallel once those checks are written.
- US2: Configuration/maintenance checks and invitation/asset checks use separate files. After the tests are written, the backend authorization change and TypeScript contract can proceed independently.

## Parallel Example: User Story 1

```text
T003: Startup policy parsing checks in backend/tests/contract/test_admin_only_options.py
T004: Restricted panel and API checks in backend/tests/integration/test_app_isolation.py and backend/tests/contract/test_admin_invitations_api.py
```

## Parallel Example: User Story 2

```text
T009: Mode-aware panel and strict maintenance authorization in backend/app/auth/admin.py
T010: Delegated configuration response type in packages/shared/src/contracts.ts
```

## Implementation Strategy

### MVP First (User Story 1 Only)

Complete `T001` through `T006` and verify the restrictive default and explicit on behavior without enabling non-admin Supervisor ingress. Use this as a compatibility checkpoint, not a release of the incomplete option.

### Incremental Delivery

Implement and verify explicit delegation, then update the static ingress registration. Deliver the toggle once both modes, the protected maintenance operations, and the guest smoke test pass.

### Parallel Team Strategy

Pair separate-file tasks at the marked checkpoints. Coordinate changes in shared auth, manifest, and test files in the dependency order above.

## Phase 6: Convergence

- [X] T016 Add dashboard ingress compatibility in `apps/admin/src/dashboard/ingressClient.ts` for [the protocol used by Core 2026.10.4's bundled frontend](https://github.com/home-assistant/frontend/blob/20260930.5/src/data/hassio/ingress.ts) as well as the newer commands. Fall back only when the newer command is unavailable, not when authorization fails; retain fresh user-bound sessions and a single invitation POST. Cover both protocols and denied access in `apps/admin/src/dashboard/FastInvitationCard.test.ts` per FR-004, US2/AC1, and T008/T010 (partial).
- [ ] T017 Complete the live verification in `specs/016-add-admin-only-option/quickstart.md` after T016: record the Home Assistant Core and Supervisor versions and the on/off/back-on results, including the sidebar on upgrade, regular-user dashboard invitation generation where configured, and the guest smoke test. Use the supported older command path and the newer path where test installations are available; report any untested combination explicitly per plan: live Home Assistant release gate and T015 (partial).

Both command paths passed the dashboard tests, including no fallback on authorization denial and no duplicate invitation POST. The admin UI tests, typecheck, and production image build also passed. T015 and T017 remain open: neither command path has been exercised against a live Home Assistant Core/Supervisor pair in this environment.
