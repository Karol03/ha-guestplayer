# Data Model: Guestplayer Search Result Images

| Entity | Fields | Rules |
|---|---|---|
| Search result | Existing `result_id`, `title`, `artist`, `can_queue`; optional `has_artwork: true` | Associate by result ID, never by title. The artwork hint applies only to songs, artists, and playlists with an eligible reference. No changes to album, queue, or playback-state payloads. |
| Artwork offer (server-only) | `device_id`, `result_id`, validated upstream `proxy_id`, monotonic expiration | Key by device and result. Accept only a bounded, single path-segment ID from Music Assistant metadata; reject raw source paths and URLs. Keep up to 3,000 offers per guest process for up to 10 minutes; prune expiration and evict oldest entries at capacity. No persistence or queue privileges derived from an offer. |
| Search thumbnail (view-only) | Current `result_id`, optional same-origin image source, presentation state | One fixed-size decorative slot per visible result; no source is created when the hint is absent. Never store artwork on a queue item or current-track state. |

## State and validation

- **Offer**: An eligible result creates an offer. Retrieval requires a current valid session, search privilege, and a live offer for the same device. Misses, expiration and eviction result in unavailable artwork. Separate tabs can use their own displayed results until the offer expires.
- **Thumbnail**: Start with the vinyl placeholder. An eligible source begins loading without replacing the placeholder or delaying text and actions. A successful image replaces the placeholder in the same slot; a failed image leaves the placeholder. Clearing a query or changing the visible results unmounts the old thumbnail and drops its presentation state.
- **Source selection**: Check the result's thumbnail metadata first; for songs, fall back to thumbnail metadata from the embedded album when present. An unsupported or unshareable source creates no offer. Do not use artwork paths or URLs from upstream metadata.
