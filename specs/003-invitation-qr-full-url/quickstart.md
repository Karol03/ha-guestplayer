# Quickstart: Validation

1. Run admin tests/type check (from repo root): `npm test` (or the repo's configured test script) and `npx tsc --noEmit -p apps/admin`.
2. Expected: test generating an invitation with token `token-text` finds the text
   `/invitation?token=token-text` and the image alt "Invitation link QR code".
3. Manual: run the admin app, generate an invitation, scan the QR with a phone camera; it must show the same URL as the text below it (see [contract](./contracts/invitation-url.md)).
4. Generate a second invitation; QR and text update to the new URL.
