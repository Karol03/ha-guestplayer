---
description: "Implementation tasks for Fast Invitation QR Codes for Home Assistant"
---

# Tasks: Fast Invitation QR Codes for Home Assistant

**Input**: Design documents in `specs/011-add-panel-qr/`

**Prerequisites**: [Plan](./plan.md), [specification](./spec.md), [research](./research.md), [data model](./data-model.md), [admin API](./contracts/fast-invitations.md), [dashboard contract](./contracts/dashboard.md), and [quickstart](./quickstart.md).

**Tests**: Acceptance scenarios and the constitution's regression coverage govern each increment. Write the focused failing tests first.

**Organization**: Tasks are grouped by user story and use repository-relative paths.

## Format: `[ID] [P?] [Story] Description`

`[P]` marks distinct-file work that can run with another task once the listed prerequisites are done. `[US1]`, `[US2]`, and `[US3]` are story labels.

## Phase 1: Setup

**Purpose**: Confirm the existing add-on and test baseline without altering user settings.

- [X] T001 Confirm the Node, Python, test, and add-on packaging baseline in `package.json`, `backend/pyproject.toml`, `Dockerfile`, and `playwright.config.ts` against `specs/011-add-panel-qr/quickstart.md`; identify the real HA/Supervisor test instance needed for release verification.

## Phase 2: Foundational

**Purpose**: Order the shared frontend contracts and local QR behavior before story work.

- [X] T002 [P] Add shared typed preset and config contracts in `packages/shared/src/contracts.ts` and `packages/shared/src/index.ts`, reusing the existing invitation privilege and response types; model [`Fast invitation preset.enabled`, `Fast invitation preset.settings`, `Fast invitation preset.settings.lifetime_minutes`, `Fast invitation preset.settings.usage_limit`, and `Fast invitation preset.settings.privileges`](./data-model.md#fast-invitation-preset) as defined in `data-model.md`.
- [X] T003 [P] Extract a local QR renderer in `apps/admin/src/services/invitationQr.ts` using `apps/admin/src/services/invitationUrl.ts` as the canonical full-link builder; refactor the existing QR rendering in `apps/admin/src/components/InvitationGenerator.tsx` without changing the existing link, error, or token display.

**Checkpoint**: The shared types and local QR renderer are ready.

## Phase 3: User Story 1 - Configure and trigger a fast invitation (Priority: P1)

**Goal**: Configure one opt-in preset and generate a fresh invitation and QR in one explicit dashboard action.

**Independent Test**: Save and enable a preset, restart, then generate from a separate dashboard as an authorized administrator. Compare the returned link, lifetime, usage limit, and privileges with the saved preset; disable the preset and confirm no further invitation is created.

### Tests for User Story 1

- [X] T004 [P] [US1] Cover default disabled state on upgrade, repeat migration, and settings persistence in `backend/tests/integration/test_migration_lifecycle.py`; cover valid, invalid, and omitted preset updates preserving existing configuration in `backend/tests/contract/test_admin_config_api.py`.
- [X] T005 [P] [US1] Cover fast creation, repeated fresh results, preset changes and disablement, no request overrides, invalid public URL, authorization/CSRF/identity mismatch, and absence from the public listener in `backend/tests/contract/test_admin_invitations_api.py` and `backend/tests/integration/test_app_isolation.py`; cover preset save versus generation consistency in `backend/tests/integration/test_concurrency.py`.
- [X] T006 [P] [US1] In `apps/admin/src/App.test.tsx`, cover loading, saving, validating, and disabling the preset through settings without altering unrelated admin settings.
- [X] T007 [P] [US1] In `apps/admin/src/dashboard/FastInvitationCard.test.ts`, cover same-origin Ingress resolution and fresh session setup, explicit click only, no duplicate clicks or automatic POST replay, denied/unavailable session, current-result scoping, and fresh-link fallback when QR rendering fails.

### Implementation for User Story 1

- [X] T008 [US1] Add `backend/migrations/versions/0012_fast_invitation_preset.py`, register it in `backend/app/core.py`, and implement validation and persistence in `backend/app/services/fast_invitations.py` for [`Fast invitation preset.enabled`, `Fast invitation preset.settings`, `Fast invitation preset.settings.lifetime_minutes`, `Fast invitation preset.settings.usage_limit`, and `Fast invitation preset.settings.privileges`](./data-model.md#fast-invitation-preset) per `data-model.md`; upgrade without changing existing invitations.
- [X] T009 [US1] Extend the existing admin config GET/PUT in `backend/app/admin_app.py` using the preset service from T008; keep updates atomic and preserve absent fields and legacy request/response behavior.
- [X] T010 [US1] Add transactional preset-based generation in `backend/app/services/fast_invitations.py` and expose the guarded POST in `backend/app/api/v1/admin_invitations.py`. Reuse the HTTPS address check and existing creation service, honor [`Guest invitation.start_at` and `Guest invitation.end_at`](./data-model.md#guest-invitation) in `data-model.md`, use one committed preset snapshot, enforce the verified-user match, and return a non-cacheable response without logging token-bearing data.
- [X] T011 [P] [US1] Update `apps/admin/src/App.tsx`, `apps/admin/src/components/FastInvitationSettings.tsx`, and `apps/admin/src/services/adminApi.ts` to edit the preset with explicit enablement, validation, and save feedback using T002's shared types and the additive contract.
- [X] T012 [P] [US1] Implement the same-origin HA adapter in `apps/admin/src/dashboard/ingressClient.ts`: resolve the configured add-on slug, obtain a fresh user-bound session, validate the ingress base, send the required CSRF and expected-user headers, and never replay a creation POST.
- [X] T013 [US1] Implement `apps/admin/src/dashboard/FastInvitationCard.ts` using T003 and T012, with an explicit generate action and ephemeral QR/link/expiry result per [`Dashboard result`](./data-model.md#dashboard-result) in `data-model.md`; clear stale state on trigger or session loss, ignore late completions, and preserve the fresh link if its image fails.
- [X] T014 [US1] Package `guestplayer-fast-invitation.js` as a self-contained release asset using `apps/admin/vite.dashboard.config.ts` and `apps/admin/package.json`; verify `Dockerfile` already copies the output and include the installed-slug setup and operator checks in `DOCS.md`.

**Checkpoint**: The opt-in dashboard generation flow is usable without the manual QR export increment.

## Phase 4: User Story 2 - Export a panel-ready invitation QR code (Priority: P2)

**Goal**: Export the exact QR for a manually created invitation and display it in a standard image-capable dashboard card without re-entering the link.

**Independent Test**: Create a manual invitation, download its QR image, place it on another dashboard, and scan it; create another invitation and confirm the first downloaded image still points to the first link.

### Tests for User Story 2

- [X] T015 [P] [US2] Cover QR export and correct image-to-result association, including a second invitation with a different link, in `apps/admin/src/components/InvitationGenerator.test.tsx` and `e2e/admin/invitations.spec.ts`.

### Implementation for User Story 2

- [X] T016 [US2] Add a standalone PNG export in `apps/admin/src/components/InvitationGenerator.tsx` using the current result and local renderer from T003; prevent offering a previously generated image after the invitation changes.
- [X] T017 [P] [US2] Document placing a downloaded image on an image-capable card without cropping, scan-checking the exact link, and limiting its audience in the static export section of `DOCS.md`.

**Checkpoint**: A standard image-capable card can display the exported QR without needing the fast-generation card.

## Phase 5: User Story 3 - Recover safely when an invitation or its QR image is unusable (Priority: P3)

**Goal**: Retain a copyable current link when rendering fails and preserve normal guest access enforcement for shared images.

**Independent Test**: Force manual QR rendering to fail after invitation creation and copy the current link. Scan an already shared image after expiring or revoking its invitation and confirm that no guest access is granted.

### Tests for User Story 3

- [X] T018 [P] [US3] Cover rejection of expired, revoked, and exhausted fast invitations through normal guest redemption in `backend/tests/contract/test_invitation_redemption.py`; verify that copying or displaying their URLs changes none of those rules.
- [X] T019 [P] [US3] Cover manual QR render rejection or a stale completion across results, current link copyability, and the in-product sharing warning in `apps/admin/src/components/InvitationGenerator.test.tsx`.

### Implementation for User Story 3

- [X] T020 [P] [US3] In `apps/admin/src/components/InvitationGenerator.tsx`, keep the current link copyable on QR failure, suppress stale results and export controls, and show a warning that people who see the image can use its invitation subject to existing access rules.
- [X] T021 [P] [US3] In `apps/admin/src/dashboard/FastInvitationCard.ts`, show the corresponding sharing warning for the current result; verify the UI never shares invitation data through HA entities or persistent dashboard state.

**Checkpoint**: Rendering failures do not block link sharing, and a shared QR cannot bypass invitation rules.

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T022 Run the repository's focused formatter, lint, type-check, build, and regression commands and the local flows in `specs/011-add-panel-qr/quickstart.md`; fix only feature-caused issues in covered files.
- [ ] T023 Verify release readiness on real Home Assistant/Supervisor using `specs/011-add-panel-qr/quickstart.md`: session and allow-list isolation, internet-unavailable use, warm-click performance, scan fidelity, static export setup, and expired/revoked access. Record the verified HA compatibility and any unmet release gates in `DOCS.md`.

## Dependencies & Execution Order

### Phase dependencies

Setup → Foundation → story increments → cross-cutting validation. The `[P]` tasks in Foundation can run together after T001. Prioritize US1 as the MVP; US2 does not need the fast trigger and can proceed after Foundation. US3 extends both flows without blocking the MVP.

### Story and task dependencies

- **US1**: T004–T007 start after Foundation. T008 takes the migration and config coverage from T004; T009 and T010 follow T008 in order because both use the same preset service. T011 can proceed against the published API contract while backend work runs; T012 can proceed after T007. T013 needs T012 and T007, and T014 needs T013. Validate against the working backend once T009–T010 land.
- **US2**: T015 starts after Foundation. T016 follows T015. T017 can proceed independently from the export contract; serialize its `DOCS.md` edit with T014.
- **US3**: T018 and T019 can run together after the relevant US1 and US2 implementation. T020 follows T019 and T016; T021 follows T013. T020 and T021 can proceed together without sharing files.
- **Final gates**: T022 follows all implementation tasks. T023 uses the result of T022 and must complete before release.

## Parallel examples

| Story | Independent work |
| --- | --- |
| US1 | Run T004–T007 in separate files. Then do T011 (admin settings) and T012 (Ingress adapter) while the backend is implemented. |
| US2 | Write T015's export coverage while drafting T017's guide, once `DOCS.md` is free. |
| US3 | Do T018 (backend redemption) and T019 (manual renderer failure) together; then T020 and T021 can proceed in separate components. |

## Implementation Strategy

1. **MVP**: Complete setup, foundation, and US1. Demonstrate that enabling one preset unlocks a dashboard trigger that returns a newly minted invitation without bypassing GuestPlayer admin authorization.
2. **Incremental delivery**: Add US2 static export, then US3 recovery and sharing guardrails. Validate each story independently and keep the original manual flow working.
3. **Release**: Complete local gates and the real Home Assistant acceptance run. Do not treat mocked Ingress as evidence of actual HA compatibility.

## Phase 7: Convergence

- [X] T024 CRITICAL: Make `backend/app/api/v1/admin_invitations.py` reject guest-facing HTTPS addresses that browsers cannot open before minting an invitation. Add regression coverage in `backend/tests/contract/test_admin_invitations_api.py` for a malformed hostname returning `422` without inserting a row, while preserving valid HTTPS addresses, per FR-009 and Constitution Quality Standards (contradicts).
- [X] T025 Return the documented disabled response when the preset is off even if `public_url` is unset, without weakening authorization or the transaction's preset snapshot. Cover both disabled and enabled states with a blank address in `backend/tests/contract/test_admin_invitations_api.py`, per US1/AC4 and T005 (partial).
- [ ] T026 Complete the outstanding T023 release gate: run `specs/011-add-panel-qr/quickstart.md` on a real Home Assistant Core/Supervisor pair, verify Ingress identity and offline behavior, and record the versions and measured timing, scan, and setup results in `DOCS.md`, per T023 and SC-001–SC-005 (partial).

## Phase 8: Convergence

- [X] T027 Add an explicit intended-viewers-only placement warning next to the manual QR download in `apps/admin/src/components/InvitationGenerator.tsx`; keep the existing access-rule explanation and cover the warning in `apps/admin/src/components/InvitationGenerator.test.tsx`, per US3/AC4 and T020 (partial).
