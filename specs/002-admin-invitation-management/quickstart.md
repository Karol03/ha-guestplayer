# Quickstart: Admin Invitation Management

## Prerequisites

- Node.js and npm dependencies installed from the repository root.
- Python 3.12+ with backend test dependencies installed.
- The backend configured to use a temporary SQLite database for local validation.
- Admin requests made through the existing supervisor-ingress headers and an allowed administrator identity.

## Backend validation

From the repository root:

```powershell
python -m pytest backend/tests/contract/test_admin_invitations_api.py backend/tests/integration/test_admin_invitations_journey.py
```

Expected outcomes:

1. Requests without Home Assistant supervisor-ingress identity are rejected.
2. Device and invitation lists return records without exposing invitation tokens.
3. Valid invitation creation returns a unique base64 token generated from 64 random bytes.
4. Start/end date and usage-limit boundaries are accepted or rejected exactly as specified.
5. Device and invitation deactivation persists and prevents subsequent authorization/use.
6. A fresh database and an existing database both apply the new migration successfully.

## Frontend validation

```powershell
npm run typecheck
npm run test -- --run apps/admin/src/App.test.tsx
npm run build --workspace apps/admin
```

Expected outcomes:

- The admin page renders the device list, invitation list, and invitation generator.
- Validation messages appear for invalid dates and usage limits.
- Successful generation displays a scannable QR code and matching token text.
- Deactivation requires confirmation and refreshes the affected row.

## End-to-end validation

```powershell
npm run test:e2e -- e2e/admin/invitations.spec.ts
```

The scenario must open the admin UI through the Home Assistant ingress-compatible test setup, verify that unauthenticated/direct requests are blocked, create an invitation, verify both token representations, and deactivate a device and invitation.
