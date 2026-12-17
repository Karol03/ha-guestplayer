---

description: "Implementation tasks for admin invitation management"
---

# Tasks: Admin Invitation Management

**Input**: Design documents from `specs/002-admin-invitation-management/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/admin-invitations.md`, `quickstart.md`

**Tests**: Included because the project constitution requires focused automated coverage for behavior changes and the design specifies contract, integration, UI, and end-to-end validation.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Prepare the existing backend and admin workspace for the feature without changing runtime behavior.

- [X] T001 [P] Add the maintained QR-code encoder dependency to `apps/admin/package.json` and update `package-lock.json`
- [X] T002 [P] Add shared TypeScript invitation, device, privilege, and API response types in `packages/shared/src/contracts.ts`
- [X] T003 [P] Add the admin invitation API module skeleton and typed request helpers in `apps/admin/src/services/adminApi.ts`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Establish persistence, route registration, authorization reuse, and common validation/error conventions before story implementation.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T004 Create migration `backend/migrations/versions/0003_admin_invitations.py` for Device, Invitation, and InvitationPrivilege tables, indexes, foreign keys, uniqueness, and migration downgrade behavior
- [X] T005 Register migration `0003_admin_invitations` in `backend/app/main.py` and preserve fresh-database/restart migration behavior
- [X] T006 [P] Add shared invitation/device persistence helpers and effective-status calculations in `backend/app/services/invitations.py`
- [X] T007 [P] Add controlled privilege values and request/response validation models in `backend/app/api/v1/admin_invitations.py`
- [X] T008 [P] Add the admin invitation `APIRouter` and include it from `backend/app/main.py`, preserving the existing `/api/v1/admin` authorization dependency
- [X] T009 Add backend migration and authorization regression coverage in `backend/tests/integration/test_migration_lifecycle.py` and `backend/tests/contract/test_admin_config_api.py`, including direct-internet/invalid-ingress denial

**Checkpoint**: Persistence, validation primitives, and the existing Home Assistant supervisor-ingress administrator boundary are ready for story work.

---

## Phase 3: User Story 1 - Review and Deactivate Devices (Priority: P1) 🎯 MVP

**Goal**: Let an authenticated Home Assistant administrator list every device and permanently deactivate an active device.

**Independent Test**: Seed active and inactive devices, load the device list through an authorized ingress request, deactivate one active device, and verify its state and access denial without changing another device.

### Tests for User Story 1

- [X] T010 [P] [US1] Add contract tests for `GET /api/v1/admin/devices` and `POST /api/v1/admin/devices/{device_id}/deactivate` in `backend/tests/contract/test_admin_invitations_api.py`
- [X] T011 [P] [US1] Add device deactivation persistence and isolation coverage in `backend/tests/integration/test_admin_invitations_journey.py`
- [X] T012 [P] [US1] Add admin UI tests for device rows, empty state, confirmation, and post-deactivation refresh in `apps/admin/src/App.test.tsx`

### Implementation for User Story 1

- [X] T013 [US1] Implement Device persistence and list/deactivation operations using `data-model.md` `Device.id`, `Device.name`, `Device.key`, `Device.invitation_id`, `Device.active`, `Device.created_at`, and `Device.deactivated_at` in `backend/app/services/invitations.py`
- [X] T014 [US1] Implement authorized device list and idempotent deactivation handlers in `backend/app/api/v1/admin_invitations.py` according to `contracts/admin-invitations.md`
- [X] T015 [US1] Add typed device list/deactivation calls and error mapping in `apps/admin/src/services/adminApi.ts`
- [X] T016 [P] [US1] Create the device table and empty state in `apps/admin/src/components/DeviceList.tsx`
- [X] T017 [US1] Integrate `DeviceList` into `apps/admin/src/App.tsx` with explicit confirmation and reload behavior
- [X] T018 [P] [US1] Add accessible device table, status, confirmation, and empty-state styles in `apps/admin/src/styles/admin.css`
- [X] T019 [US1] Add authorized/unauthorized device-management coverage to `e2e/admin/invitations.spec.ts`

**Checkpoint**: User Story 1 is independently functional: an ingress-authenticated administrator can inspect and deactivate devices.

---

## Phase 4: User Story 2 - Review and Deactivate Invitations (Priority: P1)

**Goal**: Let an administrator review invitation status, validity, usage, and privileges, then deactivate active invitations.

**Independent Test**: Seed active, expired, exhausted, and manually inactive invitations; verify displayed effective status and deactivate an active invitation while retaining its record and usage.

### Tests for User Story 2

- [X] T020 [P] [US2] Add contract tests for `GET /api/v1/admin/invitations` and `POST /api/v1/admin/invitations/{invitation_id}/deactivate` in `backend/tests/contract/test_admin_invitations_api.py`
- [X] T021 [P] [US2] Add effective-status, usage retention, and invitation deactivation coverage in `backend/tests/integration/test_admin_invitations_journey.py`
- [X] T022 [P] [US2] Add admin UI tests for invitation status, usage display, inactive states, and confirmation in `apps/admin/src/App.test.tsx`

### Implementation for User Story 2

- [X] T023 [US2] Implement invitation list/effective-status queries using `data-model.md` `Invitation.id`, `Invitation.start_at`, `Invitation.end_at`, `Invitation.usage_count`, `Invitation.usage_limit`, `Invitation.active`, `Invitation.deactivated_at`, and `Invitation.created_at` in `backend/app/services/invitations.py`
- [X] T024 [US2] Implement invitation list and idempotent deactivation handlers without returning `Invitation.token` in `backend/app/api/v1/admin_invitations.py`
- [X] T025 [US2] Include `InvitationPrivilege.invitation_id` and `InvitationPrivilege.privilege` values in list responses using the controlled values defined in `data-model.md`
- [X] T026 [US2] Add typed invitation list/deactivation calls in `apps/admin/src/services/adminApi.ts`
- [X] T027 [P] [US2] Create the invitation table with status, dates, usage, privileges, and empty state in `apps/admin/src/components/InvitationList.tsx`
- [X] T028 [US2] Integrate `InvitationList` into `apps/admin/src/App.tsx` with explicit confirmation and reload behavior
- [X] T029 [US2] Extend `e2e/admin/invitations.spec.ts` to verify active, expired/exhausted, and manually deactivated invitation display

**Checkpoint**: User Stories 1 and 2 are independently functional and preserve inactive records for administration.

---

## Phase 5: User Story 3 - Generate an Invitation Token (Priority: P1)

**Goal**: Let an administrator create a bounded invitation with selectable privileges and receive a QR code plus the exact token text.

**Independent Test**: Submit valid and boundary-invalid invitation forms through the authorized admin panel, then verify persistence, token output, QR scannability, and actionable errors.

### Tests for User Story 3

- [X] T030 [P] [US3] Add contract tests for `POST /api/v1/admin/invitations` in `backend/tests/contract/test_admin_invitations_api.py`, including token secrecy on list responses
- [X] T031 [P] [US3] Add integration coverage for token entropy/encoding, unique persistence, date boundaries, usage limits, and selected privileges in `backend/tests/integration/test_admin_invitations_journey.py`
- [X] T032 [P] [US3] Add admin UI tests for valid generation, validation errors, QR output, and matching token text in `apps/admin/src/App.test.tsx`

### Implementation for User Story 3

- [X] T033 [US3] Implement invitation creation and privilege persistence using `data-model.md` `Invitation.token`, `Invitation.start_at`, `Invitation.end_at`, `Invitation.usage_count`, `Invitation.usage_limit`, `Invitation.active`, `Invitation.deactivated_at`, and `Invitation.created_at` in `backend/app/services/invitations.py`
- [X] T034 [US3] Generate each token with 64 cryptographically secure random bytes and base64 encoding, enforce `Invitation.token` uniqueness, and return it only in the successful creation response
- [X] T035 [US3] Implement request validation for `Invitation.start_at`, `Invitation.end_at`, `Invitation.usage_limit`, and `InvitationPrivilege.privilege` in `backend/app/api/v1/admin_invitations.py`
- [X] T036 [US3] Implement the `POST /api/v1/admin/invitations` endpoint and standard error responses in `backend/app/api/v1/admin_invitations.py`
- [X] T037 [US3] Add typed invitation-creation request/response calls in `apps/admin/src/services/adminApi.ts`
- [X] T038 [US3] Create the invitation form with dates, usage limit, and the six privilege checkboxes in `apps/admin/src/components/InvitationGenerator.tsx`
- [X] T039 [US3] Render the generated token as a QR code and exact text, and surface validation/generation failures without a success-shaped result in `apps/admin/src/components/InvitationGenerator.tsx`
- [X] T040 [US3] Integrate `InvitationGenerator` with `App.tsx` and refresh the invitation list after successful creation
- [X] T041 [P] [US3] Add form, QR result, token text, validation, loading, and error styles in `apps/admin/src/styles/admin.css`
- [X] T042 [US3] Extend `e2e/admin/invitations.spec.ts` to generate a valid invitation, verify QR/text output, exercise date and usage-limit boundaries, and confirm no token is shown on list views

**Checkpoint**: All three user stories are functional through the Home Assistant admin panel.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Verify the complete feature, preserve security boundaries, and align documentation and quality gates.

- [X] T043 [P] Add focused unit coverage for token generation, effective invitation status, and privilege validation in `backend/tests/unit/test_invitations.py`
- [X] T044 [P] Add direct-public-access and missing/invalid ingress-header coverage for `/admin` assets and `/api/v1/admin/*` in `e2e/security/redaction.spec.ts`
- [X] T045 Run `python -m pytest backend/tests`, `npm run typecheck`, and `npm run test` and fix feature-caused failures
- [X] T046 Run `npm run build` and `npm run test:e2e -- e2e/admin/invitations.spec.ts e2e/security/redaction.spec.ts` and fix feature-caused failures
- [X] T047 [P] Update `apps/admin/src/App.test.tsx` and `e2e/admin/invitations.spec.ts` selectors/fixtures to keep the existing admin health/configuration journeys passing
- [X] T048 Run every validation scenario in `specs/002-admin-invitation-management/quickstart.md` and record any known limitation in the implementation handoff

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies; T001–T003 can run in parallel.
- **Foundational (Phase 2)**: Depends on Setup; T004/T005 block all story work, while T006–T008 can proceed in parallel after the migration shape is agreed.
- **User Stories (Phases 3–5)**: Depend on Foundational completion. US1 can begin first; US2 and US3 share invitation persistence but can be developed in parallel after T004–T008 if separate ownership avoids shared-file conflicts.
- **Polish (Phase 6)**: Depends on all selected stories being complete.

### User Story Dependencies

- **US1 (P1)**: Depends on Foundational only; MVP.
- **US2 (P1)**: Depends on Foundational only, with shared migration/service files; independently testable.
- **US3 (P1)**: Depends on Foundational only, with shared invitation service/API files; independently testable.

### Within Each User Story

- Write story tests before implementation and make them fail against the missing behavior.
- Complete backend persistence/service work before endpoint work, then typed client/UI integration, then end-to-end coverage.
- Keep token values out of list responses even after generation is implemented.

### Parallel Opportunities

- T001–T003 are independent setup tasks.
- T006–T008 can proceed in parallel after the migration design is fixed.
- In US1, T010–T012 and T016/T018 can proceed in parallel when their files are independently owned.
- In US2, T020–T022 and T027 can proceed in parallel.
- In US3, T030–T032, T037, and T041 can proceed in parallel after contract shapes are agreed.
- T043, T044, and T047 can proceed in parallel during polish.

## Parallel Example: User Story 1

```text
Task T010: Contract tests for device list/deactivation in backend/tests/contract/test_admin_invitations_api.py
Task T011: Device journey coverage in backend/tests/integration/test_admin_invitations_journey.py
Task T012: Device UI tests in apps/admin/src/App.test.tsx
Task T016: DeviceList component in apps/admin/src/components/DeviceList.tsx
Task T018: Device styles in apps/admin/src/styles/admin.css
```

## Parallel Example: User Story 2

```text
Task T020: Invitation list/deactivation contract tests in backend/tests/contract/test_admin_invitations_api.py
Task T021: Invitation status journey coverage in backend/tests/integration/test_admin_invitations_journey.py
Task T022: Invitation UI tests in apps/admin/src/App.test.tsx
Task T027: InvitationList component in apps/admin/src/components/InvitationList.tsx
```

## Parallel Example: User Story 3

```text
Task T030: Invitation creation contract tests in backend/tests/contract/test_admin_invitations_api.py
Task T031: Token and boundary integration tests in backend/tests/integration/test_admin_invitations_journey.py
Task T032: Generator UI tests in apps/admin/src/App.test.tsx
Task T041: Generator styles in apps/admin/src/styles/admin.css
```

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1 setup and Phase 2 foundation.
2. Complete Phase 3 device listing/deactivation.
3. Run the US1 contract, integration, UI, and ingress checks.
4. Stop for an MVP review before adding invitation management and generation.

### Incremental Delivery

1. Setup + Foundation → migration, authorization boundary, and shared contracts ready.
2. US1 → device administration MVP.
3. US2 → invitation visibility and revocation.
4. US3 → invitation creation and QR/token delivery.
5. Polish → full regression, build, security, and quickstart validation.

## Traceability Summary

| User story | Primary requirements | Contract/data-model coverage |
|---|---|---|
| US1 | FR-001, FR-001a, FR-002–FR-004, FR-017 | `GET /devices`, device deactivation; Device fields |
| US2 | FR-001, FR-001a, FR-005–FR-008, FR-017 | `GET /invitations`, invitation deactivation; Invitation and InvitationPrivilege fields |
| US3 | FR-001, FR-001a, FR-009–FR-016 | `POST /invitations`; token, date, usage, and privilege constraints |

## Notes

- Every task uses the required checkbox, sequential ID, optional `[P]` marker, story label where applicable, and an explicit file path.
- Canonical constrained fields are cited from `data-model.md` in their implementing tasks.
- The implementation must not expose the admin site directly to the public internet; the existing Home Assistant supervisor-ingress boundary remains authoritative.

---

## Phase 7: Convergence

**Purpose**: Close implementation gaps identified by comparing the current code with the specification, plan, and existing tasks.

- [X] T049 [US1] Enforce inactive-device access denial at the playback/device authorization boundary and cover FR-004 and US1/AC2 with backend contract and integration tests (FR-004, US1/AC2; missing)
- [X] T050 [US2] Add invitation authorization before device registration/use, reject inactive, expired, and exhausted invitations, increment usage only after successful authorization, and cover FR-008 and US2/AC2 (FR-008, US2/AC2; missing)
- [X] T051 [US3] Handle token-generation collisions and persistence/cryptographic failures with the standard actionable error response, ensuring no invitation success result is returned on failure (FR-016; partial)
- [X] T052 [P] [US1] Add admin UI tests for device rows, empty states, confirmation, and refresh behavior in `apps/admin/src/App.test.tsx` (US1/AC1–AC3; missing)
- [X] T053 [P] [US2] Add admin UI tests for invitation status, usage, inactive states, empty states, and confirmation in `apps/admin/src/App.test.tsx` (US2/AC1–AC4; missing)
- [X] T054 [P] [US3] Add admin UI tests for valid generation, boundary validation, QR rendering, matching token text, and failure handling in `apps/admin/src/App.test.tsx` (US3/AC1–AC6, SC-002, SC-003, SC-005; missing)
- [X] T055 Create an authenticated Home Assistant ingress E2E fixture that seeds an allowed administrator and isolated database, then add `e2e/admin/invitations.spec.ts` coverage for device and invitation lists, deactivation, generation, QR/text output, boundary validation, and token secrecy (US1/AC1–AC3, US2/AC1–AC4, US3/AC1–AC6; missing)
- [X] T056 [P] Extend `e2e/security/redaction.spec.ts` to verify direct `/admin` asset denial and invalid/missing ingress-header denial for all new admin routes (FR-001a, plan: ingress boundary; missing)

---

## Phase 8: Convergence

**Purpose**: Close remaining browser-level coverage gaps identified by comparing the current implementation with the specification, plan, and existing tasks.

- [X] T057 [US1] Extend `e2e/admin/invitations.spec.ts` with seeded active/inactive devices, authorized device listing, explicit deactivation confirmation, and post-deactivation access denial (US1/AC1–AC3; missing)
- [X] T058 [US2] Extend `e2e/admin/invitations.spec.ts` with active, expired, exhausted, and manually deactivated invitations, including list status/usage assertions and active-invitation deactivation (US2/AC1–AC4; missing)
- [X] T059 [US3] Extend `e2e/admin/invitations.spec.ts` with start-date, end-date, and usage-limit boundary failures and actionable validation-message assertions (US3/AC2–AC4, SC-003; partial)
- [X] T060 [US1/US2/US3] Complete the authenticated Home Assistant ingress E2E journey using an isolated seeded database, covering device and invitation lists, deactivation flows, generation, QR/text output, boundary validation, and token secrecy (US1/AC1–AC3, US2/AC1–AC4, US3/AC1–AC6; partial)
