# Data Model

No persisted changes. Derived value:

- **Invitation URL** (computed, not stored): `/invitation?token=` + `encodeURIComponent(token)`.
  - Source: `InvitationCreateResponse.token` (non-empty).
  - Used as both QR payload and displayed text; recomputed whenever a new invitation result is set (clears when result is null).
