# Contract: Fast Invitation Settings and Generation

Paths below are relative to the GuestPlayer admin application behind Home Assistant Ingress. The guest application exposes none of these operations. Every request follows existing Supervisor identity, administrator group, configured allow-list, and availability checks; writes also require `X-GuestPlayer-CSRF: 1` and the existing same-origin browser policy. The frontend does not supply identity headers or embed credentials.

## Read and save the preset

- `GET /api/v1/admin/config` adds `configuration.fast_invitation`, with the shape defined in the [data model](../data-model.md). Existing fields remain unchanged.
- `PUT /api/v1/admin/config` accepts optional `fast_invitation`. When present, it replaces the complete preset after validation; when absent, the saved preset is not changed. The success response stays `200 {"status":"saved"}`. Invalid input returns `422` without persisting any of the update.

Example request body:

```json
{
  "fast_invitation": {
    "enabled": true,
    "settings": {
      "lifetime_minutes": 15,
      "usage_limit": 2,
      "privileges": ["playback_control"]
    }
  }
}
```

## Generate a fresh invitation

The built-in invitation page reads `GET /api/v1/admin/invitations/fast/context` to obtain
`{"user_id":"<verified administrator>"}`. This read is admin-only and non-cacheable; it never
creates an invitation.

`POST /api/v1/admin/invitations/fast` accepts an empty JSON object only; supplied keys are rejected, not ignored. In addition to existing auth and CSRF checks, it requires one `X-GuestPlayer-Expected-User` header matching the Supervisor-verified user ID, so a shared ingress cookie cannot silently attribute a trigger to a different browser user. The header is not a credential. The route uses the committed preset and writes one invitation per successful request. No invitation creation occurs on `GET`, card mount, or automatic retry.

| Result | Contract |
| --- | --- |
| `200` | Existing `InvitationCreateResponse`: `invitation`, one-time `token`, and `public_url`. Use the shared link builder to construct the invitation URL with the token in the URL fragment. Set `Cache-Control: no-store`; never log the body. |
| `401` / `403` | Missing verified identity or denied administrator/allow-list/CSRF checks. No creation. |
| `409` | Fast invitations are disabled, regardless of whether the guest-facing address is configured. No creation. |
| `422` | Invalid request body or a missing/invalid guest-facing HTTPS address. No creation. |
| `503` | Ingress unavailable, saved preset unreadable, or storage failure. On an ambiguous transport failure, the dashboard cannot assume creation did not commit and must not retry the POST automatically. |

Manual creation continues to use `POST /api/v1/admin/invitations` and does not consult the fast preset.
