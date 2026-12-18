---
description: "Implementation tasks for separate dashboard invitation cleanup"
---

# Tasks: Separate auto-cleaning delay for dashboard invitations

**Input**: `specs/013-add-dashboard-cleanup-delay/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [admin contract](contracts/admin-invitation-cleanup.md)

**Tests**: Extend existing suites as part of the corresponding implementation tasks, as required by the plan and project constitution. Add focused regression cases before changing the behavior they cover. Use fixed times rather than waiting a real cleanup interval in automated tests.

**Organization**: Each story has its own acceptance checkpoint and can be verified without the later stories.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run alongside other work once its listed prerequisites are complete.
- **[Story]**: User-story ownership; omitted for shared setup, foundation, and polish.
- Paths are repository-relative unless a link points to a document in this feature directory.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Confirm the isolated Python, npm, and Chromium test prerequisites in `specs/013-add-dashboard-cleanup-delay/quickstart.md`, using `backend/requirements-test.txt` and `package.json`; reuse existing fixtures and tooling without introducing dependencies.

## Phase 2: Foundational (Blocking Prerequisites)

- [X] T002 [P] Add and register `backend/migrations/versions/0014_invitation_source_cleanup.py` in `backend/app/core.py` using the canonical definitions of `Invitation.source`, `Auto-cleaning preference.enabled`, `Auto-cleaning preference.delay_minutes`, and `Auto-cleaning preference.dashboard_delay_minutes` in [data-model.md](data-model.md). Exercise fresh, disabled, and enabled upgrades, legacy-source defaults, and preservation of separately saved delays on subsequent starts in `backend/tests/integration/test_migration_lifecycle.py`.
- [X] T003 [P] Extend `packages/shared/src/contracts.ts` with the admin response types for `Invitation.source`, `Auto-cleaning preference.enabled`, `Auto-cleaning preference.delay_minutes`, and `Auto-cleaning preference.dashboard_delay_minutes` as defined in [data-model.md](data-model.md). Keep invitation creation request payloads unchanged.

**Checkpoint**: The schema and shared response types support the two sources and the two delays.

## Phase 3: User Story 1 - Clean up each invitation source on its own schedule (Priority: P1)

**Goal**: Only the delay belonging to an invitation's recorded source can make it eligible for age-based removal.

**Independent Test**: Using the admin API, save delays of 30 minutes for add-on invitations and 5 minutes for dashboard invitations, enable cleanup, and create two otherwise comparable empty invitations. At the dashboard threshold only the dashboard invitation should be removed. Repeat with the delays reversed; linked and unknown-source invitations should remain.

- [X] T004 [P] [US1] Persist `Invitation.source` from [data-model.md](data-model.md) in `backend/app/services/invitations.py`, explicitly assign it in `backend/app/api/v1/admin_invitations.py` and `backend/app/services/fast_invitations.py`, and return it for both creation responses and the admin list. Cover both routes and legacy unknown-source responses in `backend/tests/contract/test_admin_invitations_api.py`; do not expose source in guest-facing responses.
- [X] T005 [P] [US1] Implement `Auto-cleaning preference.enabled`, `Auto-cleaning preference.delay_minutes`, and `Auto-cleaning preference.dashboard_delay_minutes` per [data-model.md](data-model.md) in `backend/app/services/auto_cleaning.py` and `backend/app/admin_app.py`. Merge supplied fields under the existing lock, validate the resulting preference, and preserve the [admin contract](contracts/admin-invitation-cleanup.md) for authorization, failure atomicity, response shapes, and legacy updates. Cover setup, invalid types and values, omitted fields, and rejected enables in `backend/tests/contract/test_admin_config_api.py`; update affected existing expectations in `backend/tests/integration/test_configuration_journey.py`.
- [X] T006 [US1] Apply the two inclusive UTC cutoffs in the existing age-based deletion transaction in `backend/app/services/auto_cleaning.py` using `Invitation.source`, `Invitation.created_at`, and `Device.invitation_id` as defined in [data-model.md](data-model.md). Keep unknown-source rows outside the rule and leave ordinary lifecycle and device access unchanged. Cover both delay orderings, just-before and exact boundaries, linked inactive devices, and join/settings ordering in `backend/tests/unit/test_invitations.py` and `backend/tests/integration/test_concurrency.py`; verify the existing startup and interval checks use the new rule in `backend/tests/integration/test_admin_invitations_journey.py`. Depends on T004 and T005.

**Checkpoint**: Source-specific cleanup works and is verifiable through the existing admin API without the new dialog or card styling.

## Phase 4: User Story 2 - Configure both delays under one switch (Priority: P2)

**Goal**: Administrators can set two delays and control age-based cleanup through the existing switch.

**Independent Test**: Start with one delay missing, try enabling, save both delays, enable, then disable and reload. Setup guidance appears before enabling; both saved values survive, and cleanup remains off after disabling.

- [X] T007 [US2] Update `apps/admin/src/services/adminApi.ts` and `apps/admin/src/components/AutoCleaningSettings.tsx` to edit `Auto-cleaning preference.delay_minutes` and `Auto-cleaning preference.dashboard_delay_minutes` together and toggle `Auto-cleaning preference.enabled` separately, following [data-model.md](data-model.md) and the [admin contract](contracts/admin-invitation-cleanup.md). Add focused coverage in `apps/admin/src/App.test.tsx` for setup guidance with either missing delay, field-specific input validation, and failed saves preserving the last saved state. Depends on T005.
- [X] T008 [US2] Extend the existing journey in `e2e/admin/configuration.spec.ts` to cover two-delay setup, separate enablement, and persistence after disabling and reloading. Use the upgrade cases from T002 for restart compatibility. Depends on T007.

**Checkpoint**: The properties dialog can configure and retain both values without needing the card variant.

## Phase 5: User Story 3 - Recognize dashboard invitations in the admin panel (Priority: P3)

**Goal**: Dashboard invitations have a slightly lighter card and a readable source label without changing grouping, statuses, or actions.

**Independent Test**: With cleanup disabled, view add-on, dashboard, and legacy unclassified invitations together. Only the dashboard card should have the lighter treatment and label, and its actions should remain available.

- [X] T009 [P] [US3] Render the `invitation-card--dashboard` modifier and `Dashboard invitation` label in `apps/admin/src/components/InvitationOverview.tsx` using `Invitation.source` from [data-model.md](data-model.md). Check that `apps/admin/src/services/useAdminOverview.ts` retains source on locally confirmed entries and cover mixed sources in `apps/admin/src/components/InvitationOverview.test.tsx`. Depends on T003; full integration uses T004.
- [X] T010 [P] [US3] Style `invitation-card--dashboard` in `apps/admin/src/styles/admin.css` with a slightly lighter background than the default invitation card while preserving readable text, status colors, and focus/interaction styles. Use the selector agreed in T009; no code from T009 is needed to author the style.
- [X] T011 [US3] Verify the actual lighter card background and label for dashboard entries in `e2e/admin/invitations.spec.ts`, including after refresh. Compare with a standard card and retain coverage for existing actions. Depends on T004, T009, and T010.

**Checkpoint**: The overview distinguishes dashboards independently of Auto-cleaning state.

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T012 Update `DOCS.md` with the two delay settings, the shared toggle, the one-time enabled-upgrade behavior, exclusions for unknown-source and linked invitations, and the dashboard card distinction.
- [X] T013 Run the targeted backend, frontend, lint, build, and browser validation in `specs/013-add-dashboard-cleanup-delay/quickstart.md`. Use `package.json` for the frontend entry points, confirm the normal expiry and manual lifecycle are unchanged, and fix any remaining affected fixtures in the named suites. Depends on T006, T008, T011, and T012.

## Dependencies & Execution Order

### Phase dependencies

Setup (T001) precedes foundation (T002 and T003). The stories may overlap where their task prerequisites allow. Polish follows the three story checkpoints.

### Story dependencies

| Story | Starts after | Standalone verification |
|---|---|---|
| US1 | Foundation | Configure through the existing admin API and verify the two cutoffs without UI changes. |
| US2 | Foundation and T005 | Use the new dialog without the dashboard card variant; T006 is needed only to verify actual removals. |
| US3 | Foundation | Render with seeded source records and cleanup disabled; end-to-end coverage requires T004 for real creation responses. |

### Parallel examples

| Scope | Opportunity |
|---|---|
| Foundation | T002 (SQLite and migration tests) alongside T003 (shared TypeScript contracts). |
| US1 | T004 (invitation creation and response) alongside T005 (settings updates); join in T006. |
| US2 | Once T005 lands, T007 (settings UI) can run alongside T006 (cleanup rules). T008 follows its UI. |
| US3 | T009 (overview markup and component coverage) alongside T010 (CSS), then run T011. |

## Implementation Strategy

**MVP first**: Complete setup, foundation, and US1. Verify both age thresholds through the admin API before layering on the UI. Include US2 for an administrator-configurable release and US3 for the complete requested feature.

**Incremental delivery**: Verify the settings journey and the mixed-source overview as separate increments. Then run the combined validation and publish the administrator documentation.

## Phase 7: Convergence

- [X] T014 Restrict explicit null `delay_minutes` in `backend/app/services/auto_cleaning.py` to disabled legacy full saves containing only `enabled` and `delay_minutes`. In `backend/tests/contract/test_admin_config_api.py`, verify a request that also supplies `dashboard_delay_minutes` returns HTTP 422 and leaves the saved switch and both delays unchanged; verify the disabled legacy shape still accepts null and preserves the dashboard delay. Trace: FR-001, US2/AC2, T005, [admin contract](contracts/admin-invitation-cleanup.md) (contradicts).
