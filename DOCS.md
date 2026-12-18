# GuestPlayer

GuestPlayer lets guests control a Music Assistant player from their phones. You create invitations
in the admin panel (sidebar → GuestPlayer, Home Assistant administrators only); a guest opens the
invitation link or scans its QR code and gets a player limited to the privileges you chose.

The add-on has two parts:

- **Admin panel**: reachable only through Home Assistant (ingress), never from the internet.
- **Guest player**: port `8000`, meant to be published on the internet, for example through a
  Cloudflare Tunnel. Everything on it requires an access token from an invitation.

The admin panel requires **Home Assistant Supervisor 2026.10.4 or later**. Update Supervisor
before updating GuestPlayer. At startup, the add-on checks the Supervisor version. If it cannot
verify that the version is supported, it disables admin ingress without stopping the guest
player. Restart GuestPlayer once Supervisor is up to date and reachable. The panel and its API
also require a verified Home Assistant user ID and administrator group on every request.

## Managing invitations and devices

The admin overview groups each device under the invitation it used. Select **New invitation** to
set the validity window, usage limit, and permissions. After generation, copy the link or token
from the result, or share the QR code. Existing invitation cards do not reveal their link or token.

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

Open an invitation's details with its ellipsis button. **Deactivate invitation** stops new joins;
devices that already joined retain access until expiry or revocation. An unused invitation is
removed on deactivation. Where **Delete invitation** is available, it permanently removes the
invitation and revokes devices that joined through it. The health control in the header shows
service and Music Assistant status; the **Guest player** switch in the footer controls guest access
for the entire add-on.

### Fast invitations from a Home Assistant dashboard

Use the GuestPlayer custom card, not Home Assistant's built-in **Button** card. The GuestPlayer
card has its own **Generate guest invitation** button and displays the newly created invitation
on the same dashboard.

1. In GuestPlayer, open **Fast invitation settings**, enable the feature, and save the lifetime
   (in minutes), usage limit, and privileges. It starts disabled. Changing or disabling the preset
   affects future generation only; it does not change or revoke existing invitations.
2. Select **Download Home Assistant dashboard card** in the fast invitation settings. Copy
   `guestplayer-fast-invitation.js` to `www` inside the Home Assistant configuration directory.
   Go to **Settings → Dashboards → Resources → Add resource**, enter
   `/local/guestplayer-fast-invitation.js`, and select **JavaScript module**. Enable Advanced Mode
   in your Home Assistant profile if the Resources menu is hidden. Replace the resource when
   upgrading the add-on; reload the dashboard after an update.
3. Open the dashboard where you want the button. Select **Edit dashboard → Add card → Manual**.
   Paste the YAML below, then select **Save** and **Done**. Replace the placeholder with the
   full slug from the installed GuestPlayer app's details URL (`/hassio/addon/<slug>/info`),
   including any repository prefix.

   ```yaml
   type: custom:guestplayer-fast-invitation
   addon_slug: "<installed GuestPlayer slug>"
   ```

4. As a Home Assistant administrator allowed to use the GuestPlayer admin panel, select
   **Generate guest invitation**. Each successful click creates a fresh invitation using the
   saved settings and shows its QR code, copyable guest link, and expiration time beneath the
   button. Opening the dashboard does not create an invitation, and dashboard access alone does
   not grant permission to generate one. Do not put an access token or guest URL in the card YAML.

The card requires the logged-in Home Assistant frontend and Supervisor Ingress. If the card cannot
establish a session, confirm GuestPlayer opens from the sidebar, check the installed slug and your
permissions, and try again. A lost generation response may mean an invitation was already created;
check the invitation list before retrying. If only QR rendering fails, use the displayed link.
Dashboard compatibility on a real Home Assistant installation has not yet been verified.

## Configuration

After changing any option, restart the add-on.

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

GuestPlayer denies admin access if the stored administrator allow-list is invalid or missing. An
explicit JSON `[]` still permits any verified Home Assistant administrator. An empty value from an
older version is ambiguous and is not converted to `[]` automatically.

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
