# Data Model: Categorized Guestplayer Search Results

## Search Query

- `text`: current, unmodified guest input; the existing trimmed, nonblank dispatch rule and API length limit still apply.
- `status`: `idle`, `loading`, `done`, or `error`.
- `results`: one result set belonging to the current query, present for successful completion only.
- An edit invalidates the previous result set and pending completion. Blank input stays idle; submitting or reaching the existing debounce dispatches the current query. Only a completion for the still-current request may move `loading` to `done` or `error`. Stale success and failure are ignored.

## Search Result Set and Match

- API buckets: `tracks`, `artists`, `playlists`, plus the compatible `albums` bucket. A bucket may be empty; results retain the provider's order.
- Match fields: `uri` identifies the result and existing queue target, `title` displays the returned name, `artist` carries optional artist credit, and `image_ref` carries optional artwork metadata. Keep the existing mapped fields and nullability.
- Bucket membership determines the category, not the item's title, credits, or URI. Equal names in different buckets are valid. Albums do not count toward the guest-visible result total.
- Server queue offers are separate from visibility. Only the existing track, album, and playlist buckets participate in same-device offer tracking. Artists do not create or refresh offers.

## Search Category Selection

| Category key | English label | Bucket | Guest action |
|---|---|---|---|
| `songs` | Songs | `tracks` | Existing queue add when allowed and available |
| `artists` | Artists | `artists` | Browse only |
| `playlists` | Playlists | `playlists` | Existing queue add when allowed and available |

`songs` is the initial value for a fresh player view. Selection persists across query edits, clears, failures, and language changes within the same view. Localized labels are presentation only. On successful search, distinguish an empty active bucket from all three supported buckets being empty; those derived conditions are not stored separately.
