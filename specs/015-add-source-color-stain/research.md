# Research: Source-Colored Search Artwork Stains

## Music Assistant provider provenance

- **Decision**: Resolve the result's top-level provider or match it to its mapping by exact instance ID. For generic database `library` results or results without a provider, use a single unambiguous mapped domain. Map only known domains, including `filesystem_local` for Local Library; otherwise use Unknown.
- **Rationale**: The [media model](https://github.com/music-assistant/models/blob/bb5dc0a549d46df7c75b329e0d6e5930f6281cbe/music_assistant_models/media_items/media_item.py#L48-L59) allows a domain or instance at the top level, and the [mapping model](https://github.com/music-assistant/models/blob/bb5dc0a549d46df7c75b329e0d6e5930f6281cbe/music_assistant_models/media_items/provider_mapping.py#L15-L60) supplies separate domain and instance fields but no primary designation. Music Assistant's [database row projection](https://github.com/music-assistant/server/blob/513955dea06516152324dd728b321f071a2391e0/music_assistant/controllers/music/media/base.py#L3523-L3543) assigns `library` to catalog items regardless of streaming origin.
- **Alternatives considered**: First mapping, provider instance prefix guessing, the artwork's provider, and treating all `library` items as Local Library. These would mislabel ambiguous or saved streaming results.

## Guest-facing data boundary

- **Decision**: Project only an optional allowlisted `artwork_source` key next to `has_artwork`. Keep the palette in the player and treat an absent or unsupported key as Unknown.
- **Rationale**: The existing artwork offer and result ID already associate the decoration with the correct row. A finite source key is additive and does not expose raw domains, instance IDs, paths, or URLs.
- **Alternatives considered**: Sending raw mappings, embedding color in the artwork response, or requesting provider metadata separately. None is needed for display.

## Paint stain geometry

- **Decision**: Use one locally authored irregular inline SVG, centered behind the square thumbnail at 145% width and height and rotated -10°. Scale the reference to the existing 40 px artwork instead of making search thumbnails 100 px.
- **Rationale**: The player currently uses a 40 px clipped artwork box. An isolated outer wrapper with reserved space lets the stain extend beyond the image without tinting it, being clipped in scrollable lists, or overlapping text and controls.
- **Alternatives considered**: A solid background would disappear under opaque artwork; scaling the image itself to 100 px would substantially change search density and narrow-screen usability.
