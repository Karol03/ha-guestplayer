# Contract: Search Result Artwork

## Search response

`GET /api/v1/player/search?q=<query>` retains its existing status codes, buckets, and result fields. A song, artist, or playlist with an eligible artwork offer also contains `has_artwork: true`. Omission means there is no offered artwork. The hint is independent of `can_queue` and does not guarantee that the image can be retrieved. No image bytes, upstream IDs, paths, or URLs are returned.

## Artwork response

`GET /api/v1/player/search-artwork/{result_id}` uses the existing player session cookie. This is a read operation, not a queue action.

| Status | Meaning |
|---|---|
| `200` | Image for the requesting device's authorized offer. Return `image/jpeg` or `image/png`, `X-Content-Type-Options: nosniff`, and `Cache-Control: private, no-store`. |
| `401` | No valid player session. |
| `403` | Valid session lacks search permission. Queue-add permission is not required. |
| `404` | No usable offer or image, including a different device's ID, expiry, an unsupported or oversized response, or upstream failure. Do not expose private source details. |
| `429` | Request throttled by existing ingress or local artwork concurrency guard. |

The route accepts only an opaque Guestplayer result ID, not a destination, provider, or image path. The server uses a validated upstream ID with a fixed route and fixed rendition parameters on the configured Music Assistant origin. It does not follow redirects, forward guest headers or cookies, or publish upstream diagnostics. Return only expected raster content whose signature matches its reported type; the browser handles failures to decode that content as unavailable artwork.

## Player UI

In the active Songs, Artists, or Playlists results panel, show a small fixed square on the left of each row, before its text and existing controls. Show a vinyl-record glyph in the existing player palette while the image is pending or unavailable. Images and glyphs are decorative and not focusable. Artwork loading and errors do not modify any search feedback or queue actions.

Do not render images or placeholders in empty or failed search states, inactive result panels, the queue, or Now Playing. No changes to player state or queue schemas are required.
