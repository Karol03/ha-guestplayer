---
description: "Implementation tasks for invitation limits and token markers"
---

# Tasks: Invitation Limits and Token Markers

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [interface contracts](contracts/invitations-and-markers.md), [marker catalog](contracts/marker-catalog.md), and [quickstart.md](quickstart.md).

**Tests**: Implement the spec's independent acceptance tests and the plan's targeted gates. Write the focused failing tests for each change before implementing it.

## Format: `[ID] [P?] [Story?] Description`

`[P]` marks tasks that can run alongside the other named tasks once their prerequisites are met. `[USn]` maps to the corresponding story in `spec.md`. Paths in task descriptions are relative to the repository root.

## Phase 1: Setup

**Purpose**: Reuse the current Python and npm workspaces; no new dependencies or application scaffold.

- [X] T001 Confirm the isolated test entry points and establish a targeted baseline using `backend/pyproject.toml`, `package.json`, `playwright.config.ts`, and `specs/017-invitation-limits-token-markers/quickstart.md`.

## Phase 2: Foundational

**Purpose**: Land schema and redemption changes together so every successful registration remains writable after migration.

- [X] T002 [P] Add migration lifecycle cases for a fresh database, a populated prior revision, preserved references and credentials, deterministic marker backfill including inactive/unmatched/tokenless rows, and refusal at overflow without schema-version or data changes in `backend/tests/integration/test_migration_lifecycle.py`.
- [X] T003 [P] Add redemption cases for all distinct slots at capacity, a full marker pool despite a free invitation use, competing claims for the last marker, unchanged existing sessions, and reuse only after permanent deletion in `backend/tests/contract/test_invitation_redemption.py` and `backend/tests/integration/test_concurrency.py`.
- [X] T004 Add shared backend limits and slot selection primitives in `backend/app/services/invitation_limits.py`. Apply [data-model.md](data-model.md) `Invitation group.allowance` and `Device access token.marker_slot`; keep catalog coordinates derived rather than storing another allocation.
- [X] T005 Implement non-destructive preflight and the atomic invitations rebuild plus marker backfill in `backend/app/core.py` and `backend/migrations/versions/0015_invitation_limits_token_markers.py`. Preserve indexes, child references, all existing invitation data, and the previous revision on failure; validate foreign keys before commit and restore enforcement. Apply [data-model.md](data-model.md) `Invitation group.allowance`, `Device access token.token hash`, and `Device access token.marker_slot`.
- [X] T006 Reserve a free marker during the existing serialized redemption transaction, roll back on exhaustion without changing the public failure shape, and align fixtures that insert token-bearing devices in `backend/app/services/access_tokens.py`, `backend/tests/conftest.py`, `backend/tests/contract/test_admin_invitations_api.py`, and `e2e/admin/seed_admin.py`. Apply [data-model.md](data-model.md) `Device access token.marker_slot`, `Device access token.token hash`, and `Invitation group.usage count`.

**Checkpoint**: Fresh and upgraded databases can redeem a valid invitation, enforce unique markers, and refuse legacy overflow without deleting data.

## Phase 3: User Story 1 - Invite up to 32 devices per group (P1, MVP)

**Goal**: Accept allowances through 32 in manual and dashboard invitations while preserving the configured redemption limit.

**Independent test**: For each creation flow, set 32 and admit the 32nd device but not the 33rd; reject allowances of 0 or 33, and verify an invitation configured below 32 still stops at its own limit.

- [X] T007 [P] [US1] Extend API coverage for the manual creation and dashboard settings boundary values and the reported allowed range in `backend/tests/contract/test_admin_invitations_api.py`.
- [X] T008 [P] [US1] Extend the redemption journey for a 32-device invitation and concurrent attempts for its final use in `backend/tests/integration/test_invitation_redemption_journey.py`; keep fixture setup independent of dashboard and marker display.
- [X] T009 [US1] Update allowance validation and error reporting for both invitation inputs and keep the configured allowance intact when saving or generating in `backend/app/api/v1/admin_invitations.py`, `backend/app/services/invitations.py`, and `backend/app/services/fast_invitations.py`. Apply [data-model.md](data-model.md) `Invitation group.allowance`.
- [X] T010 [US1] Update both admin forms' input bounds and validation feedback, and cover the configured maximum through the existing UI journey in `apps/admin/src/components/InvitationGenerator.tsx`, `apps/admin/src/components/FastInvitationSettings.tsx`, and `e2e/admin/invitations.spec.ts`. Apply [data-model.md](data-model.md) `Invitation group.allowance`.

**Checkpoint**: Both creation paths and redemption support the new allowance without relying on group-limit or marker UI work.

## Phase 4: User Story 2 - Keep the invitation overview to 16 groups (P1)

**Goal**: Apply one installation-wide cap to retained groups across manual and dashboard creation.

**Independent test**: Seed 15 retained groups, race one creation from each flow, and verify just one succeeds. At capacity, both paths reject with no shareable output; permanently remove one group and create a replacement.

- [X] T011 [P] [US2] Add contract and concurrency cases for mixed creation, cap errors, retained groups in multiple lifecycle states, replacement after removal, and grandfathered installations above the cap in `backend/tests/contract/test_admin_invitations_api.py` and `backend/tests/integration/test_concurrency.py`.
- [X] T012 [P] [US2] Add UI cases that surface capacity rejection without showing a stale QR code or link in `apps/admin/src/components/InvitationGenerator.test.tsx` and `apps/admin/src/dashboard/FastInvitationCard.test.ts`.
- [X] T013 [US2] Serialize group counting and insertion through the existing shared service; start the manual write transaction before counting, reuse the dashboard transaction without nesting it, and return the shared capacity conflict before producing a token in `backend/app/services/invitations.py`, `backend/app/api/v1/admin_invitations.py`, and `backend/app/services/fast_invitations.py`. Apply [data-model.md](data-model.md) `Invitation group.state` and the retained-group counting rule.
- [X] T014 [US2] Preserve actionable group-limit errors and clear stale share output in the manual generator and dashboard popup/inline card in `apps/admin/src/components/InvitationGenerator.tsx`, `apps/admin/src/dashboard/FastInvitationCard.ts`, and `apps/admin/src/dashboard/ingressClient.ts`; show group fullness in `apps/admin/src/components/InvitationOverview.tsx`.

**Checkpoint**: The group cap and replacement flow work independently of marker display.

## Phase 5: User Story 3 - Distinguish devices by their token markers (P2)

**Goal**: Display each retained token's stable visual identifier on its device tile.

**Independent test**: Show identically named devices across different groups and the unmatched section, confirm each token-bearing record has a distinct marker, and reopen the overview without changing the assignments.

- [X] T015 [P] [US3] Add the authenticated device API contract case for distinct pairs, inactive/unmatched and tokenless records, and absence of raw credential, hash, and slot fields in `backend/tests/contract/test_admin_invitations_api.py`.
- [X] T016 [P] [US3] Add rendering cases for distinct markers on same-name devices, tokenless tiles, marker stability, and the exact slot and dot geometry in `apps/admin/src/components/InvitationOverview.test.tsx`.
- [X] T017 [P] [US3] Derive and expose marker coordinates from retained device rows without returning credential fields in `backend/app/services/invitations.py` and `backend/app/api/v1/admin_invitations.py`. Apply [data-model.md](data-model.md) `Device access token.marker_slot`, `Device access token.token hash`, `Marker pair.color_id`, and `Marker pair.mark_id`.
- [X] T018 [P] [US3] Define shared device marker fields and implement one immutable catalog and SVG renderer in `packages/shared/src/contracts.ts`, `packages/shared/src/userMarks.ts`, `packages/shared/src/UserMark.tsx`, and `packages/shared/src/index.ts`; follow the [marker catalog](contracts/marker-catalog.md) for all IDs, paths, and geometry. Apply [data-model.md](data-model.md) `Marker pair.color_id` and `Marker pair.mark_id`.
- [X] T019 [US3] Render the shared marker on grouped and unmatched device tiles, and show token usage separately from group fullness, in `apps/admin/src/components/InvitationOverview.tsx`, `apps/admin/src/styles/admin.css`, and `e2e/admin/overview.spec.ts` (after T017 and T018).

**Checkpoint**: Administrators can distinguish all marked device records without exposing secret tokens or changing guest queue behavior.

## Phase 6: User Story 4 - See guest marks on queue entries (P2)

**Goal**: Show the same marker for best-effort matches to acknowledged guest additions without changing queue typography, controls, or permissions.

**Independent test**: Add a track to a stable queue, move it, and verify the same mark remains on that item in REST and WebSocket views. Verify unmatched, ambiguous and externally added rows remain unmarked.

- [X] T020 [P] [US4] Cover single and multi-item matches using media identity and new item IDs, duplicate media and ambiguous external writes, rejected/timed-out adds, reorder, removed devices, and restart/reset in `backend/tests/unit/test_ma_proxy_authorization.py`.
- [X] T021 [P] [US4] Cover marker parity between REST and WebSocket snapshots, queue visibility, republishing after attribution, and omission of originating identity in `backend/tests/integration/test_ma_state_fanout.py` and `backend/tests/contract/test_playback_websocket.py`.
- [X] T022 [P] [US4] Add guest queue cases for marked and unmarked rows, stable placement on reorder, unchanged title/artist typography, and existing queue interactions in `apps/player/src/components/QueueView.test.tsx` and `e2e/player/player.spec.ts`.
- [X] T023 [US4] Build transient attribution from bounded, consistent before/after snapshots after acknowledged adds; match new IDs by canonical media identity and multiplicity, ignore ambiguous or deferred results, and never read quota ownership as attribution. Resolve retained device markers in a batch and omit stale associations in `backend/app/services/ma_proxy.py` and `backend/app/services/access_tokens.py`. Apply [data-model.md](data-model.md) `Queue attribution.queue_id`, `Queue attribution.queue_item_id`, `Queue attribution.originating device ID`, `Marker pair.color_id`, and `Marker pair.mark_id`.
- [X] T024 [US4] Publish marker-bearing queue projections consistently via existing REST and WebSocket routes; refresh after attribution changes even if the upstream event arrived first in `backend/app/services/ma_proxy.py`, `backend/app/api/v1/player.py`, and `backend/app/guest_app.py` (after T023).
- [X] T025 [P] [US4] Extend the player queue type and render the shared SVG in `apps/player/src/services/playerApi.ts`, `apps/player/src/components/QueueView.tsx`, and `apps/player/src/styles/player.css`; preserve existing text styling, controls and interaction targets (after T018 and T022). Apply [data-model.md](data-model.md) `Marker pair.color_id` and `Marker pair.mark_id`.

**Checkpoint**: Stably matched rows display the contributor's marker, while unknown rows and existing queue access rules remain unchanged.

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T026 Document invitation limits, retained marker capacity, cleanup before upgrade, and the best-effort queue attribution limitation in `DOCS.md`.
- [X] T027 Run the focused backend and frontend suites, lint, build and Playwright acceptance runs in `specs/017-invitation-limits-token-markers/quickstart.md`; fix only failures caused by this feature.

## Dependencies & Execution Order

| Phase or task | Prerequisite |
|---------------|--------------|
| Foundation, T002–T006 | T001. T002 and T003 can run together; T004–T006 proceed in order after the tests are authored. |
| US1 | Foundation. T007 and T008 precede T009; T010 follows T009. |
| US2 | Foundation; T011 also follows T007 to avoid simultaneous edits to the API tests. Run T011 and T012 before T013. T013 follows T009; T014 follows T010 and T013. US2 behavior does not require the new allowance to be exercised. |
| US3 | Foundation; T015 also follows T011 to avoid simultaneous edits to the API tests. T015 and T016 can run together. T017 requires T015 and the shared backend edits through T013; T018 can proceed after T016. T019 requires T017, T018 and T014 to avoid editing the same overview simultaneously. |
| US4 | Foundation and the T018 shared renderer/contract for frontend integration. T020 and T021 precede T023, then T024. T025 can run alongside T023/T024 after T018 and T022. US4 does not depend on rendering the admin tile in T019. |
| Polish | All four stories; T027 follows T026. |

Within each story, exercise its boundary or failing scenario first, implement the smallest behavior needed, then rerun the independent test. Cross-story ordering on shared files avoids conflicting edits, not behavioral coupling.

## Parallel Examples

| Story | Independent work once prerequisites are met |
|-------|---------------------------------------------|
| US1 | T007 validates inputs while T008 covers actual redemption. |
| US2 | T011 covers the backend transaction while T012 covers capacity errors on the two UI paths. |
| US3 | T015 and T016 cover separate interfaces; T017 and T018 then implement backend metadata and the shared catalog independently. |
| US4 | T020, T021 and T022 exercise distinct surfaces; T025 can integrate the UI while T023/T024 complete the backend projection. |

## Implementation Strategy

1. **MVP:** Deliver foundation and US1, then verify both invitation flows and 32-device redemption. Treat this as a demo checkpoint, not completion of the full feature.
2. **Incremental delivery:** Add the shared group cap, admin markers, and guest queue marks in story order; validate each independently.
3. **Release:** Finish the operational documentation and run the complete feature validation guide.

## Phase 8: Convergence

- [X] T028 **CRITICAL (F1):** Preserve the existing empty-pending-queue admission path when a marker consistency read fails or cannot be made. Keep quota checks intact, treat inconclusive attribution as unmarked, and add a regression test that still sends `play_media` after a valid empty-queue read in `backend/app/services/ma_proxy.py` and `backend/tests/unit/test_ma_proxy_authorization.py` per Constitution III and FR-008 (contradicts).
- [X] T029 **F2:** Invalidate a deleted contributor's marker for already-connected queue viewers even when Music Assistant sends no new events. Use the existing visibility-gated projection, avoid per-row requests, and test that a separate viewer receives the unmarked row while the queue is idle in `backend/app/guest_app.py`, `backend/app/services/ma_proxy.py`, and `backend/tests/integration/test_ma_state_fanout.py` per FR-008 and T024 (partial).
- [X] T030 **F3:** Drive manual creation and dashboard-preset generation through their real admin endpoints, then redeem each resulting invitation with distinct guest sessions through device 32 and verify that device 33 is refused without affecting existing sessions in `backend/tests/integration/test_invitation_redemption_journey.py` per US1/AC1, US1/AC3, and SC-001 (partial).

## Phase 9: Convergence

- [X] T031 **F4:** Return a field-level validation message stating the full 1–32 allowance range for both manual creation and dashboard preset settings. Preserve the existing HTTP 422 envelope and validate 0, 1, 32, and 33 through both endpoints in `backend/tests/contract/test_admin_invitations_api.py`; reuse the shared bounds in `backend/app/api/v1/admin_invitations.py` and `backend/app/services/fast_invitations.py` per FR-001, US1/AC2, and T007 (partial).
- [X] T032 **F5:** Add an HTTP redemption contract case in `backend/tests/contract/test_invitation_redemption.py` that fills all 512 marker slots while an invitation still has an unused slot. Verify that a new guest gets the same generic 404 as other failed joins, with no cookie, new device, or consumed use, while an existing same-invitation guest can still use and reopen their session without a new token per T003 (partial).
