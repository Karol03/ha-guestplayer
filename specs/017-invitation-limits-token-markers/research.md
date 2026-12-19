# Research: Invitation Limits and Token Markers

## Shared invitation capacity

**Decision**: Count all retained invitation rows inside a serialized creation transaction shared by both flows. Have each caller enter the transaction before invoking the shared service; the dashboard already starts `BEGIN IMMEDIATE` before reading settings.

**Rationale**: Both flows converge in `backend/app/services/invitations.py`; `backend/app/services/fast_invitations.py` already serializes preset read and creation. Counting in a UI, or before acquiring a write lock, can admit a 17th group.

**Alternatives considered**: Per-flow caps would be inconsistent; counting only active invitations would not bound the overview.

## Upgrade and marker allocation

**Decision**: Preflight the token-bearing device count before mutating an existing database; refuse an upgrade above 512 without touching records. Use a single atomic migration for the invitations table rebuild and device marker backfill. Store a nullable unique marker slot on the device row, populated exactly when there is a token hash. Reuse an unoccupied slot only after permanent deletion. Allocate during the existing redemption write transaction.

**Rationale**: The original SQLite allowance check is in `backend/migrations/versions/0003_admin_invitations.py`. The runner in `backend/app/core.py` enables foreign keys; the rebuild must coordinate its transaction boundary with the runner. `backend/app/services/access_tokens.py` already serializes redemption; tokenless legacy devices need no marker, but inactive or unmatched token-bearing rows still reserve slots. More than 512 retained tokens cannot fit the supplied domain. The confirmed policy requires administrator cleanup on the previous release, not migration-time deletion.

**Alternatives considered**: Hashing into the fixed domain permits collisions; per-group allocation excludes unmatched devices and risks duplication; expanding the palette or leaving overflow tokens unmarked conflicts with the confirmed policy.

## Guest queue attribution

**Decision**: After a successful add acknowledged by Music Assistant, compare bounded, consistent before/after pending-queue snapshots and match only new item IDs whose canonical media identity and multiplicity match the resolved request. Skip deferred, incomplete or observably ambiguous matches. Key the transient association by queue and item ID, and resolve it against the retained device's current marker before emitting it.

**Rationale**: [`player_queues/play_media` returns no created item IDs](https://github.com/music-assistant/server/blob/ebeb24b65a058afd6fbbbc25e4d34100ea21b6bb/music_assistant/controllers/player_queues/controller.py#L973-L990). `backend/app/services/ma_proxy.py` already reads a bounded queue window around a guest add, but its quota bookkeeping can assign every newly seen ID to the guest, including an external write. It must not be used directly for display. Identical concurrent external writes can still be indistinguishable; the user approved this best-effort limitation. Queue visibility and actions continue to use existing gates.

**Alternatives considered**: Matching by title, position, or quota owner would show misleading marks on more rows; upstream authoritative attribution is not available in the verified command and would require a separate integration capability.

## Rendering

**Decision**: Put the supplied path registry and palette in the shared npm workspace, with one shared SVG renderer consuming catalog IDs.

**Rationale**: Admin and guest surfaces need identical marks. Registry index is the stable identity; a local SVG avoids new dependencies and preserves rendering offline.

**Alternatives considered**: Duplicate registries could drift; emoji, icon libraries and remote images do not satisfy the visual contract.
