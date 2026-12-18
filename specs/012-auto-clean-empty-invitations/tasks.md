---
description: "Implementation tasks for the invitation Auto-cleaning toggle"
---

# Tasks: Auto-cleaning toggle for invitations

**Input**: Design documents in `specs/012-auto-clean-empty-invitations/`

**Prerequisites**: [Plan](plan.md), [spec](spec.md), [research](research.md), [data model](data-model.md), [admin contract](contracts/admin-auto-cleaning.md), and [quickstart](quickstart.md).

**Tests**: The spec's independent tests and the constitution's automated coverage requirement drive the test tasks below. Run new behavior tests against the baseline before implementing their matching changes where practical.

**Validation outcome**: Focused pytest, Vitest, Chromium, Ruff, TypeScript, and admin build checks passed. The browser test confirms the keyboard flow at 320px. The representative-administrator usability target (SC-003) was not measured.

## Format: `[ID] [P?] [Story?] Description`

`[P]` identifies tasks that can run concurrently in the groups listed below. File paths are repository-relative unless a link points to a sibling design artifact.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Confirm the migration head, reusable SQLite fixtures, and admin test runners in `backend/migrations/versions/0012_fast_invitation_preset.py`, `backend/tests/conftest.py`, `package.json`, and `playwright.config.ts` against the [quickstart](quickstart.md); reuse existing tooling and add no dependencies.

## Phase 2: Foundational (Blocking Prerequisites)

- [X] T002 Extend `backend/tests/integration/test_migration_lifecycle.py` to cover fresh and upgraded databases starting unconfigured without changing existing settings or invitations.
- [X] T003 [P] Add reversible migration `backend/migrations/versions/0013_auto_cleaning.py` after `0012` to persist and initialize both [Configuration singleton.auto_cleaning.enabled](data-model.md) and [Configuration singleton.auto_cleaning.delay_minutes](data-model.md) as defined in the data model.
- [X] T004 [P] Define the strict persisted preference model and configuration-row reader in `backend/app/services/auto_cleaning.py`, enforcing [Configuration singleton.auto_cleaning.enabled](data-model.md) and [Configuration singleton.auto_cleaning.delay_minutes](data-model.md), including the cross-field invariant and explicit handling of invalid persisted config.
- [X] T005 [P] Add the shared preference and config response types in `packages/shared/src/contracts.ts` for [Configuration singleton.auto_cleaning.enabled](data-model.md) and [Configuration singleton.auto_cleaning.delay_minutes](data-model.md) without redefining runtime validation.

**Checkpoint**: Fresh and upgraded schemas, type definitions, and the settings reader agree on the default-off state and delay.

## Phase 3: User Story 1 - Configure and run Auto-cleaning (Priority: P1, MVP)

**Goal**: Configure the delay from the admin footer, explicitly enable the feature, and remove old-enough invitations with no associated devices.

**Independent Test**: With valid invitations above and below the chosen age and an older one with a device, save a delay and enable cleanup. Close the panel; reopen it after the next cycle. Only old-enough empty invitations should be missing, regardless of creation source.

### Tests for User Story 1

- [X] T006 [P] [US1] Extend `backend/tests/contract/test_admin_config_api.py` to cover authorized config round trips, rejected unauthorized changes, invalid input without partial writes, and preservation of unrelated and omitted settings under the [API contract](contracts/admin-auto-cleaning.md).
- [X] T007 [P] [US1] Add deterministic eligibility cases to `backend/tests/unit/test_invitations.py`: just below and exactly at the delay, older empty future-start or still-valid invitations, retained inactive linked devices, no matches, and the current delay applied to existing records.
- [X] T008 [P] [US1] Extend `backend/tests/integration/test_admin_invitations_journey.py` to verify startup catch-up and periodic cleanup without an open panel, using controlled timing and both manual and dashboard invitations; keep the existing expiry cleanup regression.
- [X] T009 [P] [US1] Extend `backend/tests/integration/test_concurrency.py` to verify both commit orders for redemption versus cleanup and for a settings save versus cleanup, including preservation of a winning join and no age-based deletion under a previously committed disable.
- [X] T010 [P] [US1] Extend `apps/admin/src/App.test.tsx` to cover accessible footer controls, opening properties instead of enabling when unconfigured, rejecting invalid input, saving without enabling, and saving the explicit enable action; keep Dashboard invitation regression coverage and update shared mock config responses.

### Implementation for User Story 1

- [X] T011 [P] [US1] Add the single-transaction cleanup operation in `backend/app/services/auto_cleaning.py`: take the write lock before reading [Configuration singleton.auto_cleaning.enabled](data-model.md) and [Configuration singleton.auto_cleaning.delay_minutes](data-model.md); delete only invitations meeting the [Invitation.created_at](data-model.md) cutoff with no matching [Device.invitation_id](data-model.md) for [Invitation.id](data-model.md). Leave device rows and the existing purge in `backend/app/services/invitations.py` untouched.
- [X] T012 [P] [US1] Extend authorized config GET/PUT in `backend/app/admin_app.py` using [Configuration singleton.auto_cleaning.enabled](data-model.md) and [Configuration singleton.auto_cleaning.delay_minutes](data-model.md), enforce field-preserving partial updates, and align existing exact response assertions in `backend/tests/integration/test_configuration_journey.py`.
- [X] T013 [P] [US1] Implement the footer switch and properties dialog in `apps/admin/src/components/AutoCleaningSettings.tsx` using typed calls from `apps/admin/src/services/adminApi.ts`. Follow the Dashboard invitation interaction pattern, apply [Configuration singleton.auto_cleaning.delay_minutes](data-model.md) validation, and require a separate switch action for [Configuration singleton.auto_cleaning.enabled](data-model.md).
- [X] T014 [US1] Integrate the control beside Dashboard invitation in `apps/admin/src/App.tsx`, reusing the existing styles in `apps/admin/src/styles/admin.css` and existing dialog focus behavior; make only the layout changes needed for three controls on narrow screens.
- [X] T015 [US1] Invoke the age-based pass at startup and on the existing minute cycle in `backend/app/admin_app.py`, using an independent transaction from the existing expiry cleanup and the existing background lifecycle.

**Checkpoint**: An administrator can configure and immediately enable or disable Auto-cleaning; the enabled background pass removes only eligible invitations.

## Phase 4: User Story 2 - Keep cleanup under administrator control (Priority: P2)

**Goal**: Verify restart and reload persistence, retain the delay on disable, and keep saved state clear and reliable on failed saves or cleanup runs.

**Independent Test**: Enable with a saved delay, restart GuestPlayer and reload the panel, then disable it. An old-enough unexpired empty invitation survives two checks including a restart, the delay remains saved, and previously removed invitations stay gone. A failed preference save displays an error without changing the last saved state.

### Tests for User Story 2

- [X] T016 [P] [US2] Add a configurable save-failure case to `apps/admin/src/App.test.tsx` for a rejected switch or delay update without falsely changing the displayed saved state.
- [X] T017 [P] [US2] Extend `backend/tests/integration/test_admin_invitations_journey.py` to verify an injected cleanup failure is diagnosed and a subsequent cycle retries, and that disabled state survives a restart and prevents age-based removals without changing expiry behavior.
- [X] T018 [P] [US2] Extend `e2e/admin/configuration.spec.ts` with a browser journey that saves a delay, enables and reloads, then disables and reloads, asserting the retained delay and the footer's keyboard-accessible controls.

### Implementation for User Story 2

- [X] T019 [P] [US2] Finalize loading, pending, and failure handling in `apps/admin/src/components/AutoCleaningSettings.tsx`: hydrate both saved values on load; retain them on failed writes, expose a readable error, and retain the saved delay when turning off.
- [X] T020 [P] [US2] Give startup and periodic cleanup in `backend/app/admin_app.py` a diagnostic and retry path for expected age-based cleanup failures, keeping later ticks and existing expiry cleanup independent; retain transaction rollback in `backend/app/services/auto_cleaning.py` without weakening its eligibility rules.

**Checkpoint**: Administrators can rely on saved settings and disablement across restarts, and a failed run does not stall the cleanup loop.

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T021 Update `DOCS.md` with footer setup, creation-age versus expiry, the association rule, and the effect of disabling; preserve existing documentation edits.
- [X] T022 Run the focused backend, frontend, and browser validation in `specs/012-auto-clean-empty-invitations/quickstart.md`, also including `backend/tests/integration/test_admin_invitations_journey.py` and `backend/tests/integration/test_configuration_journey.py`. Run applicable formatting, lint, type checks, and admin build; exercise the administrator usability check in `specs/012-auto-clean-empty-invitations/spec.md` with representative administrators when available and record any outcome not verified.

## Dependencies & Execution Order

| Phase | Prerequisites and ordering |
|---|---|
| Setup | T001 starts immediately. |
| Foundation | After T001, write T002 before T003. T003, T004, and T005 may then proceed independently. |
| US1 | After Foundation, write T006-T010 before their corresponding implementation. T011-T013 can proceed in parallel. T014 needs T013. T015 needs T011 and T012, which also edits `admin_app.py`. |
| US2 | After US1, T016-T018 can be written in parallel. T019 follows T016; T020 follows T017. Run the E2E journey once both implementation tasks are complete. |
| Polish | After both stories and documentation, complete T022. |

## Parallel Examples

- **US1**: Draft the configuration contract tests (T006), eligibility tests (T007), and footer tests (T010) concurrently. Then build the deletion policy (T011), config API (T012), and footer component (T013) in separate files.
- **US2**: Draft UI failure (T016), cleanup lifecycle (T017), and browser persistence (T018) in separate suites. Then implement UI feedback (T019) and backend recovery (T020) concurrently.

## Implementation Strategy

1. Complete setup and foundation, then deliver **US1 as the MVP**. Run its independent check with mixed invitation ages and device associations before moving on.
2. Deliver **US2** for persistence and failure recovery. Verify its disabled behavior independently with an already configured instance.
3. Update administrator documentation and run the cross-cutting validation before delivery.

## Phase 6: Convergence

- [X] T023 Prevent a stale Auto-cleaning properties save from changing the current switch state and a stale switch action from overwriting the current delay. Apply only the intended change atomically or reject a stale save without applying it; keep the footer aligned with the authoritative settings. Update `apps/admin/src/components/AutoCleaningSettings.tsx` and `backend/app/admin_app.py` as needed, and cover both cross-session save orders in `backend/tests/contract/test_admin_config_api.py` and the footer's response in `apps/admin/src/App.test.tsx`, per FR-002, FR-006, and T013 (partial)
