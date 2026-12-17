# Implementation Plan: Invitation QR Code Encodes Full URL

**Branch**: `003-invitation-qr-full-url` | **Date**: 2026-12-16 | **Spec**: [spec.md](./spec.md)

## Summary

After an invitation is generated, the QR code in the admin UI must encode
`/invitation?token=<invitation token>`, and the text shown under the
QR code must be that same URL. Frontend-only change in `apps/admin`: a small helper builds the URL
(token URL-encoded, since tokens are base64 and may contain `+`, `/`, `=`), and `InvitationGenerator`
uses it for both the QR payload and the displayed text.

## Technical Context

**Language/Version**: TypeScript 5.7, React 19 (Vite 6)

**Primary Dependencies**: `qrcode` ^1.5.4 (existing)

**Storage**: N/A (backend token generation unchanged)

**Testing**: Admin component tests in `apps/admin/src/App.test.tsx`

**Target Platform**: Browser (Home Assistant ingress admin UI)

**Project Type**: Web application (admin + player apps, FastAPI backend)

**Performance Goals**: QR rendered immediately after generation (unchanged)

**Constraints**: Base URL fixed to ``; path `/invitation`; query param `token`

**Scale/Scope**: One component, one helper, one test update

## Constitution Check

- I. Clear design: single URL-builder helper used for both QR and text. PASS
- II. Tests: update admin test to assert QR alt text and displayed URL. PASS
- III. Safe evolution: API unchanged; QR content change is the explicit new contract. PASS
- IV. Quality gates: run type check and admin tests. PASS
- V. Simplicity: constant base URL, no new config. PASS

Post-design re-check: no violations.

## Project Structure

### Documentation (this feature)

```text
specs/003-invitation-qr-full-url/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/invitation-url.md
```

### Source Code

```text
apps/admin/src/
├── components/InvitationGenerator.tsx   # URL for QR + displayed text, updated alt/heading
├── services/invitationUrl.ts            # new: buildInvitationUrl(token)
└── App.test.tsx                         # updated assertions
```

**Structure Decision**: Frontend-only change within the existing admin app.

## Open Item

`apps/player` has no `/invitation` route yet; guest-side consumption of the token is a follow-up,
outside the requested QR/text change.

## Complexity Tracking

No violations.
