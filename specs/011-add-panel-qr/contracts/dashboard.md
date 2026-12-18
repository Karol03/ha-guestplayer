# Contract: Home Assistant Dashboard Trigger

## Setup and authority

- The dashboard action is available only in the authenticated Home Assistant frontend. GuestPlayer verifies the identity and authorization independently via the existing admin boundary; hiding the action is not an authorization check.
- Setup documentation identifies the GuestPlayer Ingress page without storing an HA access token, ingress cookie, guest invitation, or QR image in the dashboard configuration.
- Administrators who place the trigger or a downloaded QR on a shared dashboard must know that anyone who sees a displayed QR can attempt to redeem its invitation. Normal guest access rules still apply.

## Built-in invitation page

- The **Dashboard invitation** switch beside **Guest player** reflects the saved preset and opens the preset dialog on activation.
- GuestPlayer serves `/admin/qr/` through Ingress. A Home Assistant administrator can place it in an Ingress-capable iframe or an on-demand popup without installing a GuestPlayer dashboard resource. The plain URL only creates on an explicit click. For an explicitly opened popup, `?generate=1` triggers one POST after the page initializes, then is removed so reloading the result does not generate another invitation. Do not configure this parameter in an always-mounted dashboard iframe.
- The page loads the verified administrator identity from `GET /api/v1/admin/invitations/fast/context` and passes it to the existing CSRF-protected POST as a consistency check. Both requests are relative to the same Ingress base. No creation occurs in the page or context GET.

## Legacy standalone card

The self-contained `guestplayer-fast-invitation.js` build remains available for dashboards that previously installed it. It is not required for the built-in page.

1. Use the current connected `hass` object and `supervisor/ingress/info` with the configured slug. Accept only the matching app's valid same-origin `/api/hassio_ingress/` base; resolve the admin API below the ingress base, not below the panel entry `/admin/`.
2. Before each explicit creation, call `supervisor/ingress/session` with the slug. Apply HA's `ingress_session` cookie conventions (`Path=/api/hassio_ingress/`, `SameSite=Strict`, `Secure` on HTTPS). Do not use a previous cookie if establishing this request's session failed.
3. Use a same-origin POST to the [fast invitation API](./fast-invitations.md), with the CSRF header and current HA user ID as an identity consistency check. Reject user mismatches on the server against verified Supervisor identity; the client value never authorizes a request. Abort on a card disconnect or HA user change, and ignore late completions.

If the frontend ingress command or session is unavailable, show an actionable error. Reacquire on the next explicit click; never replay a POST automatically. Verify the supported Home Assistant Core/Supervisor combination against a real instance before release.

## Trigger behavior

| State | Expected behavior |
| --- | --- |
| Idle | Show a labeled **Generate guest invitation** control to the authorized operator. Mounting the plain page or reloading the result does not generate an invitation. |
| In progress | Clear the previous result, indicate the request is pending, and prevent a second click while it is outstanding. |
| Success | Show the new QR with an accessible text description, the copyable guest-facing link, and its expiry. Generate the image locally from exactly that link. |
| Creation failed | Show a useful disabled, access, configuration, or availability message with no prior link or QR. Do not retry the creation request automatically. |
| QR render failed | Report the render failure and leave the freshly created link copyable. Never substitute the previous QR. |
| Session lost / card removed | Clear the result and ignore late requests or QR completions; no dashboard persistence or state broadcast. |

Creation uses the [fast invitation API](./fast-invitations.md). A built-in image card can still display a manually exported static QR; viewing that image never creates or refreshes an invitation.
