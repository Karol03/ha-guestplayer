---
description: "Implementation tasks for the GuestPlayer admin panel refresh"
---

# Tasks: Update Admin Panel GUI

**Input**: Design documents in `specs/010-update-admin-panel-gui/`

**Prerequisites**: [Plan](./plan.md), [spec](./spec.md), [research](./research.md), [data model](./data-model.md), [UI contract](./contracts/admin-panel.md), and [quickstart](./quickstart.md).

**Tests**: Focused component and browser cases cover the spec's independent acceptance scenarios and the constitution's automated test requirements.

**Organization**: Tasks are grouped by user story. Paths are relative to the repository root.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: May run alongside other marked tasks once their listed prerequisites are complete; the workers edit different files.
- **[Story]**: User story label; omitted for shared setup, foundation, and polish.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Establish a baseline using the existing admin workspace; no packages or new app.

- [X] T001 Run the existing admin Vitest and workspace build commands from `specs/010-update-admin-panel-gui/quickstart.md`; compare the current entry point in `apps/admin/src/App.tsx` with the layout in `apps/admin/sketch/guestplayer-admin.html` and `apps/admin/sketch/guestplayer-admin.css`, without changing the sketch or its fixtures.

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Establish reusable presentation and request state without changing the current live controls.

- [X] T002 [P] Create the shared labeled modal shell with native dialog behavior, keyboard dismissal, and opener/fallback focus handling in `apps/admin/src/components/AdminDialog.tsx` (FR-009).
- [X] T003 [P] Add opt-in visual styles for the compact header, cards, device tiles, dialogs, new-invitation tile and footer in `apps/admin/src/styles/admin.css`, using the sketch palette, light/dark support, visible focus, and wrapping at 320px (FR-009).
- [X] T004 [P] Introduce the overview loading and refresh hook in `apps/admin/src/services/useAdminOverview.ts` using the existing invitation and device services; distinguish pending, empty and failed loads, expose retry, and keep a failed refresh separate from mutation success (FR-008).

**Checkpoint**: Shared modal, styles, and overview loader are ready.

## Phase 3: User Story 1 - Find an invitation and its devices (Priority: P1, MVP)

**Goal**: Replace separate tables with the sketch-inspired invitation overview without losing device identity or existing actions.

**Independent Test**: With two invitations, duplicate device labels, an empty invitation, and an unmatched device, find the right record and details; dismiss by keyboard at 320px without horizontal scrolling.

### Tests for User Story 1

- [X] T005 [P] [US1] Add overview contract cases for scheduled/expired status, recorded usage, complete grouping, unmatched/legacy device details and failed-load retry in `apps/admin/src/components/InvitationOverview.test.tsx` (FR-001, FR-002, FR-008).
- [X] T006 [P] [US1] Add the browser case for a narrow keyboard-only overview, named controls, opening details, focus restoration, and no horizontal overflow in `e2e/admin/overview.spec.ts` (FR-009, SC-003).

### Implementation for User Story 1

- [X] T007 [US1] Implement the invitation projection and local formatting in `apps/admin/src/components/invitationOverviewModel.ts`; use [data-model.md](./data-model.md) for `Invitation.id`, `Invitation.start_at`, `Invitation.end_at`, `Invitation.status`, `Invitation.deactivated_at`, `Invitation.usage_count`, `Invitation.usage_limit`, `Device.id`, `Device.invitation_id`, `InvitationGroup.invitation`, and `InvitationGroup.devices` (FR-001).
- [X] T008 [P] [US1] Build invitation cards, named device tiles, unmatched section, and distinct loading/empty/error UI with Retry in `apps/admin/src/components/InvitationOverview.tsx`, reusing the overview projection and using [data-model.md](./data-model.md) `Device.name`, `Device.device_summary`, and `Device.active` for tile identity and access states (FR-001, FR-008, FR-009).
- [X] T009 [P] [US1] Build invitation and device details in `apps/admin/src/components/AdminItemDetails.tsx`, reusing the overview projection and extracting existing legacy label and join-time behavior from `apps/admin/src/components/DeviceList.tsx`; implement [data-model.md](./data-model.md) `Invitation.privileges`, `Device.name`, `Device.device_summary`, `Device.created_at`, `Device.key`, `Device.active`, `Device.deactivated_at`, and `Device.invitation_id`, with no invitation secrets (FR-002, FR-004).
- [X] T010 [US1] Wire grouped overview and contextual details into `apps/admin/src/App.tsx`; preserve the existing creation, health, guest-player and mutation controls, moving existing item action callbacks into the contextual details without changing their behavior. Remove superseded table components and replace table assertions in `apps/admin/src/App.test.tsx` with overview/details assertions (FR-001, FR-002, FR-008, FR-009).

**Checkpoint**: Grouped invitations and device details work with the existing admin operations.

## Phase 4: User Story 2 - Create and share an invitation (Priority: P2)

**Goal**: Create a real invitation from the overview and share it without exposing its credentials in ordinary details.

**Independent Test**: From an empty overview, open the form, correct invalid input, then share a valid link or scan its QR; confirm a QR failure still leaves the link and token available.

### Tests for User Story 2

- [X] T011 [P] [US2] Add creation contract cases for defaults, rejected input retention, pending submission, and QR-only failure in `apps/admin/src/components/InvitationGenerator.test.tsx` (FR-003, FR-004, FR-008).
- [X] T012 [P] [US2] Update the creation and invalid-boundary journeys in `e2e/admin/invitations.spec.ts` to use New invitation and assert the resulting card, link/QR availability, and absence of secrets in existing details (FR-003, FR-004).

### Implementation for User Story 2

- [X] T013 [US2] Adapt `apps/admin/src/components/InvitationGenerator.tsx` for modal use, retaining form input on rejection and separating the successful creation result from QR rendering; implement [data-model.md](./data-model.md) `CreationRequest.start_at`, `CreationRequest.end_at`, `CreationRequest.usage_limit`, `CreationRequest.privileges`, `CreationResult.invitation`, `CreationResult.token`, `CreationResult.public_url`, `CreationResult.shareLink`, and `CreationResult.qrImage` with the existing URL helper and QR dependency (FR-003, FR-004, FR-008).
- [X] T014 [US2] Replace the always-visible form with a labeled New invitation action and shared dialog in `apps/admin/src/App.tsx`; update the overview after confirmed creation without hiding the result or repeating the create request if refresh fails, and update affected wiring assertions in `apps/admin/src/App.test.tsx` (FR-003, FR-004, FR-008, FR-009).

**Checkpoint**: Invitation creation and sharing work in the new dialog and return focus to the overview.

## Phase 5: User Story 3 - Manage guest access and check service health (Priority: P3)

**Goal**: Put access actions, health diagnostics, and guest availability controls in their sketch-inspired locations.

**Independent Test**: Cancel and confirm eligible access actions, inspect health while the overview remains available, then change guest-player availability and reload to verify the confirmed setting.

### Tests for User Story 3

- [X] T015 [P] [US3] Add control contract cases for health classifications, health read failure independent of overview, rejected guest-player save, and disabled repeat saves in `apps/admin/src/components/AdminControls.test.tsx` (FR-006, FR-007, FR-008).
- [X] T016 [P] [US3] Update lifecycle browser journeys in `e2e/admin/invitations.spec.ts` to use contextual confirmations and cover cancel versus confirm, retained sessions after invitation deactivation, permanent deletion of only the target and its devices, and denied admin access without authorized ingress; retain the existing guest-port isolation check in `e2e/admin/configuration.spec.ts` (FR-005, FR-010).

### Implementation for User Story 3

- [X] T017 [P] [US3] Implement health summary/details and guest-player footer controls in `apps/admin/src/components/AdminControls.tsx`; implement [data-model.md](./data-model.md) `Health.service`, `Health.music_assistant`, `GuestPlayerAvailability.public_player_enabled`, `GuestPlayerAvailability.loadState`, and `GuestPlayerAvailability.saveState` (FR-006, FR-007).
- [X] T018 [P] [US3] Add named confirmations and pending/error feedback for device deactivation, invitation deactivation and permanent deletion in `apps/admin/src/components/AdminItemDetails.tsx`; keep original eligibility and use [data-model.md](./data-model.md) `Device.active`, `Device.deactivated_at`, `Invitation.status`, `Invitation.start_at`, `Invitation.deactivated_at`, `Invitation.usage_count`, and `InvitationGroup.devices` for the relevant actions and their transitions, not the derived badge (FR-005, FR-008).
- [X] T019 [US3] Integrate the branded header health control and footer switch in `apps/admin/src/App.tsx` using `apps/admin/src/services/healthApi.ts` and `apps/admin/src/services/adminApi.ts`; load health and configuration independently, save only the player setting, and replace native confirmation prompts with the shared modal while retaining existing ingress routes and actions. Update the integration cases in `apps/admin/src/App.test.tsx` for failed/canceled actions, confirmed saves, and post-mutation refresh failure (FR-005 through FR-010).

**Checkpoint**: The refreshed panel preserves the distinct device, invitation, and guest-player access behaviors.

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T020 Update `DOCS.md` so administrators can find grouped devices, share invitations, interpret health, and distinguish deactivation from deletion.
- [X] T021 Run the targeted checks and browser journeys in `specs/010-update-admin-panel-gui/quickstart.md`, review the sketch match in light and dark schemes on narrow and desktop views, and record observed usability outcomes separately from any unrun live Home Assistant scenarios (SC-001 through SC-004).

**Validation record**: TypeScript, the admin build, 13 component tests, and 11 local Playwright journeys passed, including keyboard navigation at 320px dark and 1280px light. The five-person timed usability exercises and a real QR scan through a live Home Assistant installation were not run.

## Dependencies & Execution Order

```text
T001 -> T002 + T003 + T004 -> US1 -> US2 -> US3 -> T020 -> T021
US1: T005 + T006 -> T007 -> T008 + T009 -> T010
US2: T011 + T012 -> T013 -> T014
US3: T015 + T016 -> T017 + T018 -> T019
```

The story order is for integration into shared `App.tsx` and browser files, not a dependency between the user journeys. Each checkpoint has a standalone verification scenario.

## Parallel Examples

| Story | Independent work after prerequisites |
| --- | --- |
| US1 | Write overview component and browser coverage together (T005/T006). Once the projection is ready, build card and detail views separately (T008/T009). |
| US2 | Write form/result coverage and the end-to-end creation journey together (T011/T012). |
| US3 | Write control and lifecycle coverage together (T015/T016), then implement health/footer controls separately from item confirmations (T017/T018). |

## Implementation Strategy

**MVP first**: Deliver US1 on the shared foundation. Verify the grouped overview and accessible details with existing creation and access actions preserved.

**Incremental delivery**: Add US2's creation and sharing dialog, then US3's health, guest access and contextual confirmations. Integrate changes to shared files in story order; use the parallel groups for files that do not overlap.

## Phase 7: Convergence

- [X] T022 CRITICAL: Add a rejected access-mutation regression test in `apps/admin/src/App.test.tsx` that verifies the confirmation reports the error, re-enables the pending controls, does not announce success, and leaves the target and related records unchanged. Keep this distinct from the existing successful mutation followed by a failed refresh, per Constitution II, T019, and SC-004 (missing)
- [X] T023 Restore Escape dismissal and opener/fallback focus during pending creation and access changes in `apps/admin/src/components/AdminDialog.tsx` and `apps/admin/src/App.tsx`. Keep the in-flight request guarded from resubmission; after dismissal, make its outcome available and preserve any newly issued credentials only in the creation result. Add a keyboard test for a held-open request in `e2e/admin/overview.spec.ts` or `e2e/admin/invitations.spec.ts`, per FR-009, FR-004, FR-008, and SC-003 (partial)
- [X] T024 Show the confirmed invitation card in `apps/admin/src/App.tsx` and `apps/admin/src/components/InvitationOverview.tsx` even when no overview snapshot has loaded and a post-creation refresh fails. Keep the retry/error visible and do not imply the partial list is complete or expose credentials on the card. Cover a failed initial read followed by successful creation and a failed refresh in `apps/admin/src/App.test.tsx`, per FR-004 and US2/AC3 (partial)
- [X] T025 In `apps/admin/src/App.tsx` and `apps/admin/src/services/useAdminOverview.ts`, reconcile confirmed invitation deactivation with the next authoritative overview. If refresh fails, do not offer deletion on the unreconciled record, since the server may already have removed it if no devices joined. Test both a removed unused invitation and a retained used invitation without changing server-side access rules, per FR-005, FR-008, and US3/AC6 (partial)

## Phase 8: Convergence

- [X] T026 After confirmed permanent deletion, remove the invitation from both the loaded snapshot and the confirmed-creation list in `apps/admin/src/services/useAdminOverview.ts` and `apps/admin/src/App.tsx`, preserving all unrelated records and any refresh error. In `apps/admin/src/App.test.tsx`, cover creating a scheduled invitation while the overview is unavailable, deleting it successfully, and verifying it stays absent and cannot be deleted again when refresh fails, per FR-005, US3/AC2, and T024 (partial)
