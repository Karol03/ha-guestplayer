# Contract: Search Artwork Provider Stain

## Guest search response

`GET /api/v1/player/search?q=<query>` may add `artwork_source` to a track, artist, or playlist row that already has `has_artwork: true`. It is one of the known wire keys below. Omit the field for unresolved sources, rows with no artwork offer, and albums. An old response without the field still works. Do not return raw provider metadata or change the artwork endpoint, authorization, action eligibility, or queue and playback payloads.

| Music Assistant domain | Wire key | Paint color |
|---|---|---|
| `spotify` | `spotify` | `#246B42` |
| `ytmusic` | `youtube` | `#921F22` |
| `apple_music` | `apple_music` | `#B85459` |
| `tidal` | `tidal` | `#242424` |
| `filesystem_local` | `local_library` | `#435D78` |
| Unresolved or unsupported | Field omitted; player fallback also covers unrecognized keys | `#8C8171` |

## Player rendering

- On successful image load, render one irregular paint stain with the resolved fill behind the image in an isolated stacking context. Center it on the square thumbnail, size it to 145% of that square in each dimension, and rotate it -10°. Preserve the 40 px thumbnail, crop, and rounded clipping; allow the paint to extend visibly beyond the image.
- Reserve a stable, centered thumbnail area in every search row, including those with an unstained placeholder. Allow room for the rotated stain (a 68 px square contains a rotated 58 px square); paint must neither overlap adjacent text or rows nor get clipped at scrollable list edges. Artwork completion or failure does not alter row geometry.
- Pending, missing, or failed artwork retains the existing unstained vinyl placeholder. The stain cannot take pointer events or keyboard focus and adds no accessible name or announcements. It appears only for current search results in the visible category; queue and Now Playing are unchanged.
