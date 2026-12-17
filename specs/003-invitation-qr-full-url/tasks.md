# Tasks: Invitation QR Code Encodes Full URL

**Input**: Design documents from `/specs/003-invitation-qr-full-url/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/invitation-url.md
**Tests**: Update of the existing admin test is required by plan (Constitution II).

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup

- [X] T001 Review current QR/token rendering in `apps/admin/src/components/InvitationGenerator.tsx` and existing assertions in `apps/admin/src/App.test.tsx`

## Phase 2: Foundational

- [X] T002 Create `apps/admin/src/services/invitationUrl.ts` exporting `buildInvitationUrl(token)` returning `/invitation?token=` + `encodeURIComponent(token)`; base URL is a constant; `token` per data-model.md `Invitation URL.token` (source `InvitationCreateResponse.token`, non-empty), format per `contracts/invitation-url.md`

## Phase 3: User Story 1 - Scan invitation QR to open the guest page (P1) 🎯 MVP

**Goal**: QR code and text under it show the full invitation URL.
**Independent Test**: Generate an invitation; QR payload and displayed text equal `/invitation?token=<encoded token>`; second generation replaces both.

- [X] T003 [US1] Update `apps/admin/src/components/InvitationGenerator.tsx` to compute the URL via `buildInvitationUrl` (from `apps/admin/src/services/invitationUrl.ts`) whenever the result changes (cleared when result is null) and use it as the QR payload for `qrcode` (FR-001–FR-004); keep the existing QR error message and token available (FR-005)
- [X] T004 [US1] In `apps/admin/src/components/InvitationGenerator.tsx` display the full URL in the `token-text` element, change heading to "Invitation link" and QR image alt to "Invitation link QR code" (FR-005, FR-006)
- [X] T005 [US1] Update `apps/admin/src/App.test.tsx` to assert text `/invitation?token=token-text` and image alt "Invitation link QR code"; add a case that a token with `+`, `/`, `=` is percent-encoded

## Phase 4: Polish

- [X] T006 Run `npx tsc --noEmit -p apps/admin` and the admin tests per `specs/003-invitation-qr-full-url/quickstart.md`; fix failures
- [X] T007 Manually verify quickstart steps 3–4 (scan QR, regenerate invitation)

## Dependencies

T001 → T002 → T003 → T004 → T005 → T006 → T007. T003 and T004 edit the same file (sequential). No parallel tasks.

## Implementation Strategy

Single story; MVP = US1 (all of Phase 3). Out of scope: player `/invitation` route (follow-up per plan).

## Phase 5: Convergence

- [X] T008 Add an `/invitation` route/handling in `apps/player` that reads the `token` query parameter and applies the invitation so scanning the QR opens the guest page with the invitation recognized, with a test per US1/AC2 and SC-002 (missing)
- [X] T009 Display the bare invitation token separately and copyable alongside the URL in `apps/admin/src/components/InvitationGenerator.tsx` and assert it in `apps/admin/src/App.test.tsx` per FR-005 and US1/AC3 (partial)
