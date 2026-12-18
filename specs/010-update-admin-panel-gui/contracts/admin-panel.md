# UI Contract: GuestPlayer Administration

The admin page and all admin requests remain restricted to authorized Home Assistant ingress. Use the existing relative service client and guards. This refresh adds no endpoint, storage, or public access.

| Surface | User-facing contract |
| --- | --- |
| Header and health | GuestPlayer identity and an explicitly labeled health button. Healthy means the service is OK and Music Assistant is connected. A returned non-healthy operational state is degraded (show the reported status in details); missing or failed health data is unavailable. The overview remains usable if health fails. |
| Overview | Cards show local validity, status and recorded usage. Each card exposes a labeled details action and device buttons with identity and text access state. Devices with no matching invitation stay separately actionable. Differentiate loading, no invitations, no joined devices, and a failed read with Retry. |
| Invitation details | Show identifier, validity, usage and permission names without a token. Show **Deactivate** for active invitations and **Delete** for full, future, or explicitly deactivated invitations, consistent with the existing eligibility rules. Do not infer action eligibility from the new display badge. Confirm with target and consequences. |
| Device details | Show reported identity, access state, local join time when known, key identifier and invitation association. Active devices can be deactivated after confirmation; there is no unblock control. |
| New invitation | Reveal an accessible form for start, end, limit and permissions. Invalid or rejected submissions retain the form and explain what to correct. Successful submission shows the link, selectable token and QR code; if QR rendering fails, leave both text values visible. Closing the result does not delete the invitation. |
| Footer switch | Show the last confirmed guest-player state, disable repeated saves while pending, and announce the result. If configuration cannot be read, do not show an assumed state as actionable. |
| Dialogs and feedback | Keep the active modal labeled; focus lands on a relevant control, Escape dismisses, and focus returns to the opener or a relevant surviving control. Expose pending and error messages in the affected surface and prevent repeated submissions. No horizontal scrolling at 320px and no state conveyed by color alone. |

## Existing service mapping

All paths below are relative to the existing admin API base.

| Surface | Existing operations |
| --- | --- |
| Overview | `GET /invitations`, `GET /devices` |
| Creation | `POST /invitations` |
| Item actions | `POST /devices/{id}/deactivate`, `POST /invitations/{id}/deactivate`, `DELETE /invitations/{id}` |
| Health and guest-player controls | `GET /health`, `GET /config`, `PUT /config` with only the guest-player setting being changed |
