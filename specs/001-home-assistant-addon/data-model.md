# Data Model: Home Assistant Music Player Add-on

## MusicSource

Represents the one configured origin from which the collection is discovered.

| Field | Type | Rules |
|---|---|---|
| id | identifier | Singleton record |
| location | string | Required; validated and normalized |
| credentials_reference | protected string | Stored server-side; never returned to clients |
| enabled | boolean | Determines whether refresh and playback discovery may run |
| last_validated_at | timestamp | Updated only after successful validation |
| validation_status | enum | `valid`, `invalid`, or `unreachable` |

## MusicCollectionItem

Represents an artist, album, or track available to authorized player users.

| Field | Type | Rules |
|---|---|---|
| id | identifier | Stable within the collection |
| kind | enum | `artist`, `album`, or `track` |
| parent_id | identifier/null | Links albums to artists and tracks to albums where known |
| title | string | Required, non-empty after normalization |
| searchable_text | string | Derived from normalized metadata |
| duration_seconds | integer/null | Non-negative when present |
| source_reference | protected string | Required for playback, never exposed as a credential |
| availability | enum | `available`, `missing`, or `unsupported` |
| updated_at | timestamp | Updated on refresh |

## PlaybackSession

The authoritative current state shared by all clients.

| Field | Type | Rules |
|---|---|---|
| id | identifier | Singleton active session |
| track_id | identifier/null | Must reference an available track when set |
| status | enum | `stopped`, `playing`, `paused`, or `error` |
| position_seconds | number | Non-negative anchor position |
| position_at | timestamp | Anchor used to derive live progress |
| volume | number | Bounded from 0.0 to 1.0 |
| queue | ordered identifiers | Contains valid track identifiers only |
| revision | integer | Monotonically increasing on every accepted command |
| error_code | enum/null | Safe, user-facing category when status is `error` |
| updated_at | timestamp | Last accepted state change |

**State transitions**:

- `stopped` -> `playing` when a valid track starts.
- `playing` -> `paused` or `stopped` from user controls or track completion.
- `paused` -> `playing` when resumed.
- Any state -> `error` when the selected track becomes unavailable or playback fails.
- `error` -> `playing` after a valid retry or new track selection.

Every mutating command includes the caller's expected `revision`. A mismatch is rejected with the
current state, and the client must refresh before retrying.

## AdministratorConfiguration

Represents add-on settings controlled through the ingress-only administration surface.

| Field | Type | Rules |
|---|---|---|
| id | identifier | Singleton record |
| allowed_admin_ids | list of identifiers | Required for privileged ingress actions; empty fails closed |
| public_player_enabled | boolean | Controls whether the player listener is exposed |
| guestplayer_hostname | string | Hostname used by deployment routing |
| collection_refresh_interval | duration | Positive bounded duration |
| updated_at | timestamp | Last successful settings update |

## OperationalEvent

An append-only diagnostic event visible in sanitized form to administrators.

| Field | Type | Rules |
|---|---|---|
| id | identifier | Monotonic or sortable identifier |
| category | enum | `auth`, `config`, `refresh`, `playback`, or `system` |
| severity | enum | `info`, `warning`, or `error` |
| message | string | Human-readable and free of secrets |
| details | structured data/null | Allowlisted diagnostic fields only |
| created_at | timestamp | Required |

Retention is bounded by a configurable count or age so the local database cannot grow without
limit. Secret values, access tokens, and raw authorization headers are never persisted.
