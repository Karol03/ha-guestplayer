# Research: Guestplayer Search Result Images

## Artwork source

- **Decision**: Use only Music Assistant-issued `metadata.images[].proxy_id` references. Prefer a thumbnail reference from the result's own metadata, then an eligible thumbnail from an embedded album for a song when present in the same response. Do not fetch extra catalog metadata. Missing or unsupported references use the vinyl placeholder.
- **Rationale**: The [Music Assistant image model](https://github.com/music-assistant/models/blob/bb5dc0a549d46df7c75b329e0d6e5930f6281cbe/music_assistant_models/media_items/metadata.py#L17-L25) defines an opaque proxy ID. The [server handler](https://github.com/music-assistant/server/blob/513955dea06516152324dd728b321f071a2391e0/music_assistant/controllers/metadata/images.py#L416-L451) serves fixed-size artwork by ID. An 80-pixel upstream variant is sufficient for a 40 CSS pixel thumbnail at 2x density. Only use sources permitted for guest display; an upstream opaque ID is not a guest access grant.
- **Alternatives considered**: Direct browser image URLs reveal upstream sources and require widening the player CSP. The older `path`/`provider` lookup is not registered by the inspected [current server](https://github.com/music-assistant/server/blob/513955dea06516152324dd728b321f071a2391e0/music_assistant/controllers/metadata/controller.py#L224-L229) and would require interpreting raw source data. Neither is used. Music Assistant versions or providers that do not return usable proxy IDs degrade to placeholders.

## Transport and authorization

- **Decision**: Separate search JSON from image bytes. Add an optional `has_artwork` hint and serve artwork through a same-origin player route keyed by the existing opaque result ID. Keep a bounded, expiring, device-scoped mapping separate from queue offers. Recheck the device's current search privilege for every image request.
- **Rationale**: Search stays usable before image bytes arrive. Guestplayer's existing player API applies `private, no-store`, the HTML policy already allows same-origin images, and queue eligibility remains independent of artwork availability. The guest sees neither the upstream ID nor its source URL.
- **Alternatives considered**: Inlining images delays search results and inflates JSON. Reusing the queue offer map would conflate image access and queue eligibility and would exclude browse-only artists.

## Upstream HTTP and resource limits

- **Decision**: Promote the existing test dependency HTTPX to runtime and update both lockfiles. Fetch only `/imageproxy/<proxy_id>?size=80&fmt=jpeg` at the configured Music Assistant HTTP(S) origin and base prefix derived from the WebSocket URL. Disable redirects and environment-derived proxies. Use the existing ingress budgets and bound fetch duration, response size, and concurrent upstream reads.
- **Rationale**: An async client with streamed reads fits FastAPI and avoids blocking unrelated player work. Only expected raster types are forwarded; upstream failures or unsupported images do not turn into search failures. No Music Assistant token or guest cookies are sent upstream to the image route; the inspected server [dispatcher](https://github.com/music-assistant/server/blob/513955dea06516152324dd728b321f071a2391e0/music_assistant/helpers/webserver.py#L232-L246) does not authenticate that route.
- **Alternatives considered**: A synchronous standard-library client would need separate thread and timeout management. Returning redirects would expose the upstream destination and bypass Guestplayer's visibility checks.

## Search-only presentation

- **Decision**: Give `SearchAdd` result rows a fixed leading artwork slot, using a local decorative vinyl SVG styled with the player's ink, red, and line colors. Mount thumbnails only for the selected category; keep the placeholder visible until a successful image load.
- **Rationale**: Search already renders only the selected category's results. A scoped row style keeps shared queue and Now Playing rendering untouched, and a fixed slot prevents artwork from moving text or controls.
- **Alternatives considered**: A shared song-row change could introduce artwork into the queue. An externally hosted placeholder creates an unnecessary dependency and can itself fail.
