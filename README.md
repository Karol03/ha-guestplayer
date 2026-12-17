# GuestPlayer add-on

The backend exposes the player listener on port 8000 and the administrator surface through
Home Assistant ingress. Persistent state is stored in `/data`.

## Music Assistant

Playback is proxied to [Music Assistant](https://music-assistant.io/) over its WebSocket API.

| Option | Meaning |
|--------|---------|
| `ma_url` | Music Assistant base URL, e.g. `http://homeassistant.local:8095` |
| `ma_token` | Long-lived Music Assistant token (secret; never logged or sent to guests) |

If either option is empty the connection status is `unconfigured` and all player actions are no-ops.
Guest privileges: `stop` (play/pause), `forward` (previous/next/seek), `volume`, `queuing` (search and
add to queue), `queue_visibility`, `queue_operations` (remove/clear/reorder). Requests without the
required privilege are no-ops (`applied: false`) and never reach Music Assistant.

## Guest access

The player is unavailable (generic 404) without an access token. Guests open the invitation URL
`https://<host>/invitation?token=<invitation token>`; if the invitation is active, within its dates and
below its usage limit, the backend registers a device (named from the `User-Agent`), issues a 64-byte
access token in the `gp_access` cookie (`HttpOnly; Secure; SameSite=Strict`) and redirects to the player.

- Serve the player over HTTPS: browsers do not store `Secure` cookies over plain HTTP (localhost is exempt).
- The token is re-verified on every page, API call and WebSocket message, so deactivating a device or
  invitation takes effect immediately.
- Redemption is a `GET` with side effects; link previewers that prefetch the URL can consume a use.
- Failed redemptions are rate limited per client address (10 failures / 5 minutes).
