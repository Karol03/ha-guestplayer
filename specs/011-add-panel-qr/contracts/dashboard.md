# Contract: Home Assistant Dashboard Trigger

## Setup and authority

- The dashboard action is available only in the authenticated Home Assistant frontend. GuestPlayer verifies the identity and authorization independently via the existing admin boundary; hiding the action is not an authorization check.
- Setup documentation identifies the supported dashboard resource and GuestPlayer add-on without storing an HA access token, ingress cookie, guest invitation, or QR image in the dashboard configuration.
- Administrators who place the trigger or a downloaded QR on a shared dashboard must know that anyone who sees a displayed QR can attempt to redeem its invitation. Normal guest access rules still apply.

Install the self-contained `guestplayer-fast-invitation.js` release asset under Home Assistant's configuration `www` directory, register `/local/guestplayer-fast-invitation.js` as a JavaScript module dashboard resource, and configure the card with the installed add-on's full slug:

```yaml
type: custom:guestplayer-fast-invitation
addon_slug: "<installed GuestPlayer add-on slug>"
```

The resource contains no site-specific URLs, credentials, or invitation data.

## Ingress adapter

1. Use the current connected `hass` object and `supervisor/ingress/info` with the configured slug. Accept only the matching app's valid same-origin `/api/hassio_ingress/` base; resolve the admin API below the ingress base, not below the panel entry `/admin/`.
2. Before each explicit creation, call `supervisor/ingress/session` with the slug. Apply HA's `ingress_session` cookie conventions (`Path=/api/hassio_ingress/`, `SameSite=Strict`, `Secure` on HTTPS). Do not use a previous cookie if establishing this request's session failed.
3. Use a same-origin POST to the [fast invitation API](./fast-invitations.md), with the CSRF header and current HA user ID as an identity consistency check. Reject user mismatches on the server against verified Supervisor identity; the client value never authorizes a request. Abort on a card disconnect or HA user change, and ignore late completions.

If the frontend ingress command or session is unavailable, show an actionable error. Reacquire on the next explicit click; never replay a POST automatically. Verify the supported Home Assistant Core/Supervisor combination against a real instance before release.

## Trigger behavior

| State | Expected behavior |
| --- | --- |
| Idle | Show a labeled **Generate guest invitation** control to the authorized operator. Mounting or reloading a dashboard does not generate an invitation. |
| In progress | Clear the previous result, indicate the request is pending, and prevent a second click while it is outstanding. |
| Success | Show the new QR with an accessible text description, the copyable guest-facing link, and its expiry. Generate the image locally from exactly that link. |
| Creation failed | Show a useful disabled, access, configuration, or availability message with no prior link or QR. Do not retry the creation request automatically. |
| QR render failed | Report the render failure and leave the freshly created link copyable. Never substitute the previous QR. |
| Session lost / card removed | Clear the result and ignore late requests or QR completions; no dashboard persistence or state broadcast. |

Creation uses the [fast invitation API](./fast-invitations.md). A built-in image card can still display a manually exported static QR; viewing that image never creates or refreshes an invitation.
