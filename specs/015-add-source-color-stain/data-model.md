# Data Model: Source-Colored Search Artwork Stains

| Entity | Fields and relationships |
|---|---|
| Search result | Existing opaque `result_id`, display text, `can_queue`, and optional `has_artwork: true`; optional `artwork_source` with a known source key. The source belongs to the result, not its artwork, artist, or album. |
| Music Assistant source candidate | Raw top-level `provider` and `provider_mappings` entries, with `provider_domain` and `provider_instance`. Used within search projection only; not persisted or sent to the player. |
| Player artwork state | Pending, loaded, or failed for the current result. The vinyl placeholder renders while pending or failed (and when no artwork is offered). Only loaded artwork renders the stain. A different result starts fresh; leaving the category or replacing or clearing the query removes the old decoration. |

## Resolution and validation

1. If the top-level provider is a supported domain, use it. If it is a nonempty value other than `library` and not a supported domain, treat it as an instance ID and require an exact `provider_instance` match with a single distinct domain. Do not select unrelated mappings as a fallback.
2. With no provider or the generic `library` provider, require one distinct domain across the well-formed mappings. Multiple instances of the same domain agree; distinct domains are ambiguous even when only one is supported.
3. Ignore malformed mapping entries. A missing, unsupported, or ambiguous resolution yields no source key. Do not infer the result source from its URI, artwork metadata, or another media item.
4. Write `artwork_source` only for a recognized source and a successful artwork offer in a rendered category. The [contract](contracts/search-artwork-stain.md) defines the enum and player fallback. There is no migration.
