# Research: Categorized Guestplayer Search Results

## One search call, typed result buckets

**Decision**: Add `artist` to the existing `music/search` media types and map the returned `artists` bucket using the same metadata mapper as tracks and playlists. Keep requesting and returning albums for existing API consumers; the new UI ignores them. Missing upstream buckets map to empty lists. Keep existing per-type limits and ordering.

**Rationale**: The [Music Assistant search command](https://github.com/music-assistant/server/blob/219f20c547bb88daaf6ca7c6908643bf36bd7912/music_assistant/controllers/music/controller.py#L710-L728) accepts media types and a per-type limit. Its [result model](https://github.com/music-assistant/models/blob/df3c8a91b0216e5fc82266dd44f7303747115947/music_assistant_models/media_items/__init__.py#L113-L127) separates `artists`, `tracks`, `albums`, and `playlists`. Name and URI come from the returned media, not from inference using track credits. These upstream snapshots establish the schema; repository tests use the deterministic Music Assistant fake rather than assuming any provider's coverage.

**Alternatives considered**: Per-tab calls add latency and consume the same device's rate limit. Inferring artists from tracks misses artist-only matches. Replacing `albums` with `artists` would break older API consumers.

## View-local selection and accessible navigation

**Decision**: Use horizontal tabs with automatic activation: selecting a tab or focusing it with the tablist arrow keys shows its panel immediately. Default to Songs on a fresh view and preserve the choice within that view. Preserve existing search dispatch and ignore stale completion; changing tab or locale does not dispatch a search.

**Rationale**: [WAI-ARIA tabs guidance](https://www.w3.org/WAI/ARIA/apg/patterns/tabs/) recommends automatic activation when panels can appear without noticeable latency. All results are already loaded together. Localized labels can change independently of stable category keys and returned media.

**Alternatives considered**: Manual activation adds a keypress despite instant panel updates. Auto-selecting the first populated category hides the explicit Songs default. Persisting a preference adds state outside the requested lifetime.

## Artist authorization and failure handling

**Decision**: Never offer artist matches to the same-device queue authorization cache. Preserve legacy offers for tracks, playlists, and albums. Report a Music Assistant failure during a dispatched search as a sanitized non-success response; retain existing behavior for denied, blank, and unavailable-before-dispatch requests.

**Rationale**: The current queue URI validator can accept artist-shaped URIs, so hiding the Add button alone would expand what search and queue privileges permit. The proxy also currently maps a Music Assistant request error to empty results, which would mislead guests about both category and search-wide emptiness.

**Alternatives considered**: UI-only gating does not enforce browse-only behavior on the backend. Removing all legacy album offers breaks API behavior beyond the UI scope. Displaying provider errors verbatim leaks service details and bypasses localized feedback.
