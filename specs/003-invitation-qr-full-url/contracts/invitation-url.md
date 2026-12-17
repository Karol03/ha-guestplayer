# Contract: Invitation URL

Format: `/invitation?token=<url-encoded token>`

- Scheme/host/path fixed; `token` query parameter carries the percent-encoded invitation token.
- QR payload and the text shown under it MUST be identical to this URL.
- QR image alt text: "Invitation link QR code".
- Backend API (`POST /api/v1/admin/invitations` response `{invitation, token}`) is unchanged.
