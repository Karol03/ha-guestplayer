# GuestPlayer

GuestPlayer lets guests control a Music Assistant player from their phones. You create invitations
in the admin panel (sidebar → GuestPlayer, Home Assistant administrators only by default); a guest
opens the invitation link or scans its QR code and gets a player limited to the privileges you chose.

The add-on has two parts:

- **Admin panel**: reachable only through Home Assistant (ingress), never from the internet.
- **Guest player**: port `8000`, meant to be published on the internet, for example through a
  Cloudflare Tunnel. Everything on it requires an access token from an invitation.

The admin panel requires **Home Assistant Supervisor 2026.10.4 or later**. Update Supervisor
before updating GuestPlayer. At startup, the add-on checks the Supervisor version. If it cannot
verify that the version is supported, it disables admin ingress without stopping the guest
player. Restart GuestPlayer once Supervisor is up to date and reachable. The panel and its API
require a verified Home Assistant user on every request. By default, the user must also be an
authorized Home Assistant administrator.

## Managing invitations and devices

The admin overview groups each device under the invitation it used. Select **New invitation** to
set the validity window, usage limit, and permissions. After generation, copy the link or token
from the result, or share the QR code. Existing invitation cards do not reveal their link or token.

Manual and dashboard invitations allow 1–32 device registrations. An installation can retain up
to 16 invitation groups. All retained invitations count, even if inactive or empty. Permanently
removing an invitation frees its group slot; deactivation alone does not free it if the record remains.
Upgrades do not remove existing groups above the cap, but new invitations cannot be created until
fewer than 16 groups remain.

To place a manual invitation on another dashboard, choose **Download QR code** and use the PNG
in a Home Assistant picture card. Display the entire image, including its white border, and scan
it once to check that it opens the guest-facing address. The image always points to the same
invitation. Anyone who can see it can attempt to use the invitation while it is valid, so only
place it where intended viewers can see it.

Select a device tile to see its reported model, operating system, browser, and available versions.
If a model was not reported, the model says **Unknown**; older devices keep their existing labels.
**Joined** shows the first use of the invitation in your browser's local time (`HH:MM dd-mm-yyyy`).
Reopening the same registered session does not change this time. Use **Key** to distinguish devices
with identical names. Deactivating one device does not free an invitation use.

Each retained device access token has a unique color-and-sign mark across the installation. The
mark is picked at random, preferring colors and signs that fewer devices use. Guests who can search
see their own mark in the greeting above the search box. The overview
shows the mark without exposing the token. Inactive and unmatched token records still
reserve their marks. When all 512 marks are assigned, new devices cannot join until a token record
is permanently removed. Before upgrading an installation with more than 512 retained tokens,
back it up and use supported invitation removal or cleanup on the previous release to reduce the
count. If the upgrade stops at this check, return to the previous release using the unchanged data
or restore the pre-upgrade backup before cleanup. GuestPlayer does not delete records to upgrade.

Visible guest queue entries can show the same mark for additions GuestPlayer matches to a device.
Unknown or ambiguous entries stay unmarked. Simultaneous identical additions from other clients
can be indistinguishable, and marks for existing queue entries are not reconstructed after a
restart. Queue marks are a visual cue, not an audit trail.

Open an invitation's details with its ellipsis button. **Deactivate invitation** stops new joins;
devices that already joined retain access until expiry or revocation. An unused invitation is
removed on deactivation. Where **Delete invitation** is available, it permanently removes the
invitation and revokes devices that joined through it. The health control in the header shows
service and Music Assistant status; the **Guest player** switch in the footer controls guest access
for the entire add-on.

### Automatically remove empty invitations

Select **Auto-cleaning** in the admin footer to open its properties. Save both delays in minutes:
one for invitations created directly in the add-on and one for **Dashboard invitation** links.
Then turn on the separate switch. GuestPlayer checks at startup and once per minute, even if the
panel is closed. It permanently deletes invitations that have reached their own delay since
creation and have no associated devices, even if their links or QR codes are still valid.

An associated device protects the invitation even if inactive. Older invitations whose source
was not recorded are also excluded from age-based deletion. Turning the switch off keeps both
delays. Normal expiry cleanup and manual invitation management are unchanged.

Auto-cleaning starts off on new installs. If it was already on before the upgrade, the saved
delay is copied once to the dashboard setting so cleanup stays enabled. You can then change
either delay independently.

### Fast invitations from a Home Assistant dashboard

In GuestPlayer, select the **Dashboard invitation** icon or name beside **Guest player** to
open its properties and save the lifetime, usage limit, and privileges. Use the separate switch
to turn dashboard invitations on or off. If you try to turn it on before saving properties,
the dialog opens and the switch stays off. Changes only affect future invitations. In the admin
overview, dashboard-generated invitations have a slightly lighter card and a **Dashboard
invitation** label.

GuestPlayer ships a dedicated Home Assistant Ingress page at `/admin/qr/popup/`. It creates
one invitation when the popup opens and shows only the QR code and copyable URL on success.
Reloading the frame does not create another invitation; close and reopen the popup to generate
a fresh one. Do not use this page in an iframe that loads with the dashboard. For an embedded
page that waits for **Generate guest invitation**, use `/admin/qr/` instead.

For a dashboard popup, use [Browser Mod](https://github.com/thomasloven/hass-browser_mod)
and [Ingress webpage card](https://github.com/lovelylain/ha-addon-iframe-card). Add this YAML
as a manual dashboard card. Replace `2b3a5874_guestplayer` with your full GuestPlayer add-on
slug from `/hassio/addon/<slug>/info`. Use `qr/popup/` after the slug: the iframe card appends
it to the GuestPlayer Ingress entry, which already includes `/admin/`.

```yaml
type: button
name: Udostępnij
icon: mdi:qrcode
tap_action:
  action: fire-dom-event
  browser_mod:
    service: browser_mod.popup
    data:
      title: Kod QR
      content:
        type: custom:addon-iframe-card
        url: "2b3a5874_guestplayer/qr/popup/"
        aspect_ratio: 80%
```

For an existing popup, update the card's `aspect_ratio` to shorten the frame itself.
Start with `80%` for a frame at least 400 px wide. On a narrower display, raise the
percentage so the frame stays about 310 px tall (for example, `100%` at 320 px or
`110%` at 280 px). Check that both the QR and link fit without scrolling.

The page requires Supervisor Ingress and a Home Assistant user allowed to use the panel. Anyone
who can see the QR code or URL can attempt to use the invitation while its rules allow. Do not
put an access token or guest URL in the card YAML. If the popup cannot open the page, confirm
GuestPlayer opens from the sidebar and check the slug and permissions. If a generation response
is lost, check the invitation list before trying again. If only the QR fails, use the displayed link.
Dashboard compatibility on a real Home Assistant installation has not yet been verified.

### Player card for a Home Assistant dashboard

`guestplayer-player-card.js` is an optional dashboard card with the guest player's layout: playback,
search and queue, in the Home Assistant theme. It reaches this add-on through Ingress as the
signed-in Home Assistant user, so it needs no token, invitation or other integration. It controls the
player set in `ma_player_id` and shows the same queue as guests, including the marks of the devices
that added tracks and the source colors in search results.

The add-on installs the card at every start and after every update: it copies the file to
`/config/www/guestplayer/` and registers it as a dashboard resource. A copy installed by hand earlier
is switched to the new address. Reload the browser, choose **GuestPlayer** when adding a card, or use:

```yaml
type: custom:guestplayer-player-card
```

- If `/config/www` did not exist, restart Home Assistant once; the add-on log says so.
- If dashboard resources are managed in YAML, add the address shown in the add-on log yourself, as a
  JavaScript module.
- If the card reports no connection, the code in parentheses says why: `HTTP 502` means the add-on is not
  running or still starting, `HTTP 503` that Supervisor is older than 2026.10.4 or could not be checked,
  and `ingress` that Home Assistant could not open the add-on. The add-on log has the details.
- Set `addon_slug` only to use another GuestPlayer installation than the one that installed the card.

For this the add-on has write access to the Home Assistant configuration directory and API access.
Only its startup step uses them; the guest player and admin panel run as users that cannot. After
uninstalling the add-on, remove the resource and `/config/www/guestplayer/` yourself.

The card needs the add-on to be running. Access follows
[`admin_only`](#admin_only-admin-only): while it is on, only permitted administrators can use the
card. Switching off **Guest player** does not affect it. Tracks added from the card have no mark. The
guests' limits apply to each Home Assistant user: at most 20 tracks in one add, 40 of their tracks
waiting, 100 waiting in total, and volume up to 70%. The card refreshes every two seconds while the
dashboard is visible.

## Configuration

After changing any option, restart the add-on.

### `admin_only` (Admin only)

Leave this on (the default) to restrict the GuestPlayer admin panel to Home Assistant
administrators permitted by the existing allow-list. Turn it off and restart the add-on to let
any signed-in Home Assistant user manage invitations, devices, and guest player settings, and use
the dashboard player card. Changing
the allow-list, viewing diagnostic events, and creating a database backup still require an
authorized administrator.

Open **GuestPlayer** from the Home Assistant sidebar when the sidebar entry is enabled. A
visible entry does not grant access when **Admin only** is on. This option does not change public
guest player access or make the admin panel available at the public guest address.

### `ma_url` and `ma_token`

The Music Assistant address, for example `http://homeassistant.local:8095`, and a Music Assistant
long-lived token. The token stays in the add-on: it is never logged and never sent to guests.

### `ma_player_id`

The Music Assistant player that guests control, for example `media_player.living_room` or the
player's internal ID. When it is empty, GuestPlayer uses the first available player, which may change
when players come and go, so set it if you have more than one player.

To find the ID:

1. Fill in `ma_url` and `ma_token`, leave `ma_player_id` empty and start the add-on.
2. Open the add-on's **Log** tab. GuestPlayer lists the available players:

   ```
   ma_player_id is not set; available Music Assistant players: 'Living room' = media_player.living_room, 'Kitchen' = 7f3c…
   ```

3. Copy the ID after `=` of the player you want into `ma_player_id` and restart the add-on.

If the ID does not match any available player (a typo, or the player is switched off), the log shows
the same list with `ma_player_id matches no available player`, and guests see the player as
unavailable until it comes back.

### `public_url`

The address guests use to open the player, as they type it in the browser: scheme and host only, no
path, for example `https://guestplayer.example.com`. The admin panel requires an HTTPS URL to
create invitations.

GuestPlayer uses it to:

- build the invitation link and QR code (`https://guestplayer.example.com/invitation#token=…`);
- accept WebSocket connections from that origin even when a reverse proxy rewrites the `Host` header.

The backend rejects invitation requests over HTTP and always sets a `Secure` access cookie.
Configure your public reverse proxy to require HTTPS and forward `X-Forwarded-Proto: https`.
Guests cannot use invitations over `http://<IP>:8000`, even on the local network.

Invitation links contain the address they were created with. If you change `public_url`, create new
invitations; old links still point to the old address.

### `trusted_proxies`

The addresses of reverse proxies that forward guest traffic to port `8000` (Cloudflare Tunnel,
NGINX Proxy Manager, Caddy, Traefik…). Each entry is an IP address or a network in CIDR notation, for
example `172.30.32.0/23` or `192.168.1.10`.

For requests that come from one of these addresses, GuestPlayer believes the proxy's
`X-Forwarded-For` (the guest's real IP address) and `X-Forwarded-Proto` (`https`) headers. From any
other address it ignores them, so nobody can fake them by sending the headers directly.

Without `trusted_proxies`, the backend cannot see that the browser used HTTPS and will reject
invitation requests. Trusting the proxy also lets the backend apply its limit of 10 failed attempts
in 5 minutes per guest IP, rather than sharing a limit across all guests behind the proxy.

Which address to enter:

| The proxy runs… | `trusted_proxies` |
|---|---|
| as a Home Assistant add-on (for example Cloudflared) | `172.30.32.0/23` (the add-on network of Home Assistant) |
| on another machine in your network | that machine's IP, for example `192.168.1.10` |
| in Docker on the Home Assistant host, outside add-ons | the Docker bridge gateway, usually `172.17.0.1` |

`172.30.32.0/23` trusts every add-on on that network. Narrow it to a single address once you know it:
open the player through the proxy and look at the add-on's **Log** tab. Each request line starts with
the client address. With a correct setting it is the guest's public IP; if you still see a
`172.30.x.x` address, that is the proxy's address, and it is not covered by `trusted_proxies`.

## Recovering admin access after an upgrade

In **Admin only** mode, GuestPlayer denies panel access if the stored administrator allow-list is
invalid or missing. Administrator-only maintenance uses the same rule in both modes. An explicit
JSON `[]` permits any verified Home Assistant administrator. An empty value from an older version
is ambiguous and is not converted to `[]` automatically.

If locked out, stop the add-on and make a backup of its SQLite database (normally
`/data/guestplayer/guestplayer.sqlite3`, formerly `/data/guestplayer.sqlite3`). The first start
after upgrading moves the old database and any SQLite sidecar files to the new directory.
Prefer restoring a known-good database backup. If the `configuration`
row with `id = 1` is present, a trusted operator can instead use an offline SQLite editor to set
its `allowed_admin_ids` column to a JSON array of the intended Home Assistant user IDs (not display
names). Do not use `[]` unless all verified Home Assistant administrators should have access.
Restart the add-on after restoring the configuration.

For custom Docker deployments using `GUESTPLAYER_DB`, place the database in a dedicated directory
writable by both service accounts through the `guestplayer-db` group. Set the directory's setgid
bit and grant the group read/write access to any existing database and sidecar files. The old
default path `/data/guestplayer.sqlite3` is treated as an alias for the new default.

## Publishing the player through a Cloudflare Tunnel

A Cloudflare Tunnel publishes the player under your domain with HTTPS, without opening ports on your
router. Publish **only** the guest player; the admin panel is not reachable on port `8000` anyway.

### With the Cloudflared add-on

1. Install and set up the Cloudflared add-on (community add-on repository) as its documentation
   describes, so that it already works with your domain.
2. In its configuration, add the player as an additional host:

   ```yaml
   additional_hosts:
     - hostname: guestplayer.example.com
       service: http://192.168.1.20:8000
   ```

   Replace `guestplayer.example.com` with the hostname for guests and `192.168.1.20` with the IP
   address of your Home Assistant machine. Restart the Cloudflared add-on.

### With a tunnel managed in the Cloudflare dashboard

1. In Cloudflare Zero Trust, open **Networks → Tunnels**, choose your tunnel and add a
   **Public hostname**.
2. Subdomain and domain: the address for guests, for example `guestplayer` + `example.com`.
3. Service: type `HTTP`, URL `192.168.1.20:8000` (the IP address of your Home Assistant machine).

### Then, in GuestPlayer

1. Set `public_url` to `https://guestplayer.example.com` (the same hostname as in the tunnel).
2. Set `trusted_proxies`:
   - Cloudflared as a Home Assistant add-on: `172.30.32.0/23`;
   - `cloudflared` on another machine: that machine's IP.
3. Restart GuestPlayer, create an invitation and open its link on a phone using mobile data
   (not your Wi-Fi), to test the path from the internet.

### Things to check in Cloudflare

- **No Cloudflare Access on this hostname.** Access would ask guests to log in with Cloudflare.
  GuestPlayer already lets in only people with an invitation.
- **WebSockets enabled** (Network settings of the domain; on by default). The player uses them for
  live updates.
- Do not forward port `8000` on your router as well. With the tunnel, nothing else needs to be open.
