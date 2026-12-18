# GuestPlayer add-on

The backend exposes the player listener on port 8000 and the administrator surface through
Home Assistant ingress. Persistent state is stored in `/data`.

Setup, all options (`ma_player_id`, `public_url`, `trusted_proxies`…) and publishing the player
through a Cloudflare Tunnel are described in [DOCS.md](DOCS.md), which Home Assistant also shows in
the add-on's Documentation tab.

## Music Assistant

Playback is proxied to [Music Assistant](https://music-assistant.io/) over its WebSocket API.

| Option | Meaning |
|--------|---------|
| `ma_url` | Music Assistant base URL, e.g. `http://homeassistant.local:8095` |
| `ma_token` | Long-lived Music Assistant token (secret; never logged or sent to guests) |
| `ma_player_id` | Player guests control; empty means the first available player |

If either option is empty the connection status is `unconfigured` and all player actions are no-ops.
Guest privileges: `playback_control` (play/pause/stop/mute), `track_navigation` (previous/next),
`seek`, `volume` (whole numbers from 1 to 70), `search`, `queue_add`, `queue_visibility`,
`queue_edit` (reorder), and `queue_clear` (remove items or clear the queue). Adding an item
requires a recent search result from the same device. Requests without the required privilege
are no-ops (`applied: false`) and never reach Music Assistant. Guests cannot shuffle, repeat,
or start a specific queue item directly.

Existing invitations and devices keep their mapped grants after upgrading. Mute is now included
in the former `stop` grant (`playback_control`), not in `volume`.

## Guest access

The player is unavailable (generic 404) without an access token. Guests open the invitation URL
`<public_url>/invitation#token=<invitation token>`. The token is in the URL fragment, which browsers
never send to a server, so it does not reach any access log; the page posts it to `POST /invitation`.
Links in the older `?token=` form are rejected. nginx logs requests without query strings.

If the invitation is active, within its dates and below its usage limit, the backend registers a
device (named from the `User-Agent`), issues an access token in the `gp_access` cookie
(`Secure; HttpOnly; SameSite=Lax`) and opens the player. The backend rejects invitation requests
over HTTP.

- Set `public_url` to an HTTPS address and configure the TLS-terminating proxy in `trusted_proxies`.
- Guest writes and WebSocket handshakes require an allowed `Origin` (scheme, host, and port).
  Admin writes through Ingress require `X-GuestPlayer-CSRF: 1`, which the panel sends automatically.
- The token is re-verified on every page and API call, and every two seconds on open WebSockets,
  so deactivating a device or deleting its invitation revokes access almost immediately.
- Deactivating an invitation stops new joins. If no devices have joined, it is removed immediately.
  Otherwise it stays inactive until deleted, and joined devices keep access until expiry or revocation.
  Explicit deletion removes the invitation and its devices. Cleanup at startup and every minute
  also removes expired invitations that were not manually deactivated, along with their devices.
- Failed redemptions are rate limited per client address (10 failures / 5 minutes); behind a reverse
  proxy set `trusted_proxies` so the limit counts guests, not the proxy.
- Authorized guests are limited per device: 20 searches and 60 player actions per minute.

## Backend dependencies

`backend/pyproject.toml` declares direct dependencies. The Docker image installs from the
generated `backend/requirements.txt` lockfile. `backend/requirements-test.txt` also locks the
test dependencies and uses the same versions for shared packages.

To run backend tests locally with Python 3.12, use these commands from the repository root in a virtual
environment:

```sh
python -m pip install --require-hashes --only-binary=:all: -r backend/requirements-test.txt
python -m pytest backend/tests
```

After editing `pyproject.toml`, regenerate both lockfiles from `backend` with `uv`, in order:

```sh
uv pip compile --no-config --universal --python-version 3.12 --generate-hashes --no-strip-extras pyproject.toml -o requirements.txt
uv pip compile --no-config --universal --python-version 3.12 --generate-hashes --no-strip-extras --extra test -c requirements.txt pyproject.toml -o requirements-test.txt
```
