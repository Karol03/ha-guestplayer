---
description: "Implementation tasks for readable invited device information"
---

# Tasks: Readable Invited Device Information

**Input**: [Specification](spec.md), [plan](plan.md), [research](research.md), [data model](data-model.md), [contract](contracts/invited-device-info.md), and [quickstart](quickstart.md).

**Tests**: The specification defines independently testable scenarios; the plan and project constitution require focused regression tests. Write each phase's tests first and confirm they fail for the intended missing behavior.

## Format: `[ID] [P?] [Story] Description`

`[P]` marks work that can run alongside other marked tasks in the named batch once its prerequisites are complete. `[US1]` and `[US2]` map to the stories in the specification.

## Path Conventions

Task file paths are repository-relative. Links to design documents are relative to this feature directory. `DeviceSummary` refers to the nested object in the [Device summary fields](data-model.md#device-summary-fields) table.

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Pin a maintained HTTP Structured Fields parser in `backend/pyproject.toml` and regenerate `backend/requirements.txt` and `backend/requirements-test.txt` using the lockfile workflow in `README.md`.

## Phase 2: Foundational (Blocking Prerequisites)

- [X] T002 [P] In `backend/tests/integration/test_migration_lifecycle.py`, cover a fresh database and an upgrade from `0009` with an existing invitation-linked device; verify existing identity, label, join time, and token data survive and the new summary is null.
- [X] T003 [P] Define the additive nullable typed `device_summary` on `AdminDevice` in `packages/shared/src/contracts.ts`, following [data-model.md — `Device.device_summary`](data-model.md#device) and the [admin list contract](contracts/invited-device-info.md#administrator-device-list).
- [X] T004 Add `backend/migrations/versions/0010_device_summary.py` and register it in `backend/app/core.py`; preserve existing rows and indexes with no backfill per [data-model.md — `Device.device_summary`](data-model.md#device). Run the migration cases from T002.

**Checkpoint**: Fresh and upgraded databases support summaries, and the admin client has a typed contract.

## Phase 3: User Story 1 - Recognize a newly joined device (Priority: P1, MVP)

**Goal**: Show the reported model and system/browser versions on two Name lines and the original local join time in Joined without changing registration or deactivation.

**Independent Test**: Redeem one multi-use invitation in two fresh sessions with known details. Verify both rows on the first admin load, distinct device keys even when names match, and that deactivating one leaves the other active. Reuse the second session and verify its original summary, timestamp, and usage count are unchanged.

### Tests for User Story 1

- [X] T005 [P] [US1] Extend `backend/tests/contract/test_invitation_redemption.py` to assert HTTPS landing opt-in without `Critical-CH`, preserve the existing no-store, CSP, body and cookie contract, and verify a valid hinted POST plus recognized-session reuse do not produce an extra record.
- [X] T006 [P] [US1] Extend `backend/tests/integration/test_invitation_redemption_journey.py` and `backend/tests/contract/test_admin_invitations_api.py` to cover the normalized summary on the first protected list load, the original timestamp, denied guest/unauthenticated reads, and no new raw metadata or credential exposure.
- [X] T007 [P] [US1] Add complete-summary cases to `apps/admin/src/App.test.tsx` for the two Name lines and exact Joined formatting with a fixed time zone and date rollover.
- [X] T008 [P] [US1] Extend `e2e/admin/invitations.spec.ts` with a deterministic hinted-redemption journey: two rows sharing a summary remain independently manageable by key, and deactivating one leaves the other active.

### Implementation for User Story 1

- [X] T009 [P] [US1] Implement bounded Structured Fields normalization in `backend/app/services/device_summary.py`: accept only usable model hints, recognize system and browser names, select full versions for the matching product, and ignore GREASE without preferring Chromium over a named browser. Follow [data-model.md — `DeviceSummary.model`, `DeviceSummary.system`, `DeviceSummary.browser`, `DeviceSummary.system_version`, `DeviceSummary.browser_version`](data-model.md#device-summary-fields).
- [X] T010 [US1] Persist the summary and compatible `name` in the existing redemption transaction in `backend/app/services/access_tokens.py`; keep usage counting atomic and timestamps immutable. Follow [data-model.md — `Device.device_summary`, `Device.name`, `Device.created_at`, `Device.id`, `Device.key`, `Device.invitation_id`, `Device.active`, `Device.deactivated_at`](data-model.md#device). Keep direct callers and expectations in `backend/tests/unit/test_access_tokens.py` consistent with the new registration contract.
- [X] T011 [US1] Wire the successful HTTPS landing response and redemption POST in `backend/app/api/v1/invitation.py` to request hints and pass normalized display data only when registering a new device. Preserve existing behavior for recognized sessions, rejected redemptions, cookies, origin and HTTPS checks.
- [X] T012 [P] [US1] Select and decode `device_summary` in `backend/app/services/invitations.py` for the existing protected endpoint in `backend/app/api/v1/admin_invitations.py`; retain the current sorting rule, access controls, and response fields per [data-model.md — `Device.device_summary`, `Device.created_at`](data-model.md#device).
- [X] T013 [P] [US1] Render the model and system/browser details as two lines in Name in `apps/admin/src/components/DeviceList.tsx`; add Joined using the administrator browser's local zone and the fixed format in the [UI contract](contracts/invited-device-info.md#devices-table). Use the existing `name` compatibility value for the confirmation in `apps/admin/src/App.tsx` and retain ID-based deactivation. Follow [data-model.md — `Device.created_at`, `Device.invitation_id`, `Device.name`](data-model.md#device).

**Checkpoint**: The indicated test sessions can join and be identified and managed with no guest changes.

## Phase 4: User Story 2 - Understand incomplete device information (Priority: P2)

**Goal**: Keep valid joins working without hints and show clear fallbacks without relabeling historical devices.

**Independent Test**: Redeem valid invitations with Safari/iOS, incomplete hints, and no usable metadata. Verify the player opens without extra steps and each new row shows the expected `Unknown` values and Joined time; verify an older row keeps its label and remains manageable.

### Tests for User Story 2

- [X] T014 [P] [US2] Add `backend/tests/unit/test_device_summary.py` cases for partial, absent, malformed and oversized inputs, model-only hint sourcing, low-entropy brand fallback, Safari/iOS legacy fallback, and reduced or ambiguous version values.
- [X] T015 [P] [US2] Extend `backend/tests/contract/test_invitation_redemption.py` for successful registration without usable hints and no registration or usage change on rejected redemption. Extend `backend/tests/contract/test_admin_invitations_api.py` to distinguish a new all-null summary from a historical null summary and confirm no raw fallback string is exposed for new entries.
- [X] T016 [P] [US2] Extend `apps/admin/src/App.test.tsx` for partial and unknown summaries, missing versions, a legacy label with a valid Joined timestamp, and the dash for invalid, zone-less, or non-invitation timestamps.

### Implementation for User Story 2

- [X] T017 [P] [US2] Complete low-entropy and conservative legacy fallbacks in `backend/app/services/device_summary.py`; keep useful fields when another field is unusable, and return a summary even if every field is null. Do not infer models or pair unmatched versions. Follow [data-model.md — `DeviceSummary.model`, `DeviceSummary.system`, `DeviceSummary.system_version`, `DeviceSummary.browser`, `DeviceSummary.browser_version`](data-model.md#device-summary-fields).
- [X] T018 [P] [US2] Complete graceful rendering in `apps/admin/src/components/DeviceList.tsx`: show `Unknown` as specified, omit unavailable versions, keep historical labels, and show a dash when an invitation join instant cannot be established. Follow [data-model.md — `Device.device_summary`, `Device.name`, `Device.created_at`, `Device.invitation_id`](data-model.md#device).

**Checkpoint**: Unsupported browsers and older rows are usable without extra guest actions or rewritten records.

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T019 [P] Document both Name lines, the `Unknown` fallback, and the local-time Joined column in `DOCS.md`.
- [X] T020 Run the automated quality gates in `specs/009-improve-invited-device-info/quickstart.md`; resolve regressions caused by the change.
- [X] T021 Perform the real HTTPS browser and ingress scenarios in `specs/009-improve-invited-device-info/quickstart.md` and the SC-003 identification check in `specs/009-improve-invited-device-info/spec.md`; record outcomes or any unavailable prerequisites without marking unperformed checks as passed.

## Dependencies & Execution Order

**Phase graph**: Setup → Foundation → US1 → US2 → Polish. US2 reuses the summary transport and table from US1; its fallback scenarios have a separate acceptance checkpoint. T019 does not block the checks; run automated and manual acceptance after both story checkpoints.

| Phase | Task dependencies |
| --- | --- |
| Foundation | After T001, T002 and T003 can run together. T004 follows T002. |
| US1 | Write T005–T008 in parallel first. Then T009, T012, and T013 can proceed in separate files against the fixed contract. T010 follows T009; T011 follows T010. Integrate and validate all four test tasks after T011–T013. |
| US2 | After US1, write T014–T016 in parallel. Then run T017 and T018 in parallel and validate the story with both changes integrated. |
| Polish | After US2, T019 can run alongside T020. T021 uses the integrated build after T020. |

## Parallel Example: User Story 1

Write guest redemption cases (T005), protected-list cases (T006), table cases (T007), and the browser journey (T008) concurrently. Once those tests exist, split implementation across the normalizer (T009), admin list (T012), and table (T013).

## Parallel Example: User Story 2

Write the normalization, endpoint, and table cases (T014–T016) concurrently. Then implement the fallback behavior independently in the backend normalizer (T017) and admin table (T018).

## Implementation Strategy

**MVP first**: Complete setup, foundation, and US1; demonstrate complete model/system/browser details, Joined formatting, and preserved access behavior with the US1 independent test.

**Incremental delivery**: Add US2 against the same contract, then run automated gates and document real-browser and usability acceptance outcomes. Keep valid redemption possible with no metadata from the first increment; US2 completes the detailed fallback and historical display behavior.

## Phase 6: Convergence

- [X] T022 Recognize the explicit Android WebView Client Hints brand and distinguish the Android WebView legacy user agent from standalone Chrome in `backend/app/services/device_summary.py`. Add focused regressions in `backend/tests/unit/test_device_summary.py` per FR-001, FR-003, and T017 (partial).
- [X] T023 Complete the deployed Home Assistant ingress and physical client checks in `specs/009-improve-invited-device-info/quickstart.md` after T022. Record the observed results without counting the previous local Chromium HTTPS check as deployed verification per T021 and plan: real HTTPS browser negotiation (partial).

## Phase 7: Convergence

- [X] T024 Reject obvious non-model values, including IPv4/IPv6 address literals and raw user-agent strings, in `backend/app/services/device_summary.py` before persisting a model. Keep valid model labels and independently recognized system/browser details; verify rejected values display as `Unknown` without blocking redemption in `backend/tests/unit/test_device_summary.py` and `backend/tests/contract/test_invitation_redemption.py` per FR-003 and FR-005 (contradicts).

## Phase 8: Convergence

- [X] T025 Address the usability shortfall reported after T021 (3 or fewer of 5 administrators identified the target within 30 seconds). Review anonymized observations from the missed or slow attempts, or repeat the session with observation if none were recorded. If the observations reveal a display problem, make the smallest evidence-backed change in `apps/admin/src/components/DeviceList.tsx` and cover it in `apps/admin/src/App.test.tsx`, preserving the two-line Name, Joined format, and existing device actions. Rerun the same three-device check and record the time and correct count in `specs/009-improve-invited-device-info/quickstart.md`; pass only if at least 4 of 5 identify the target within 30 seconds per SC-003 and T021 (partial).
