# Data Model: Admin Invitation Management

## Device

Represents a registered playback client.

| Field | Type | Rules |
|---|---|---|
| `id` | integer/string identifier | Unique and stable |
| `name` | text | Required display name |
| `key` | text | Required device key; treated as sensitive administrative data |
| `invitation_id` | identifier, nullable | References the invitation used for registration when available |
| `active` | boolean | Defaults true; deactivation is persistent and non-reactivating in this feature |
| `created_at` | UTC timestamp | Set at registration |
| `deactivated_at` | UTC timestamp, nullable | Set when manually deactivated |

## Invitation

Represents a bounded authorization token.

| Field | Type | Rules |
|---|---|---|
| `id` | integer/string identifier | Unique and stable |
| `token` | text | Unique base64 encoding of exactly 64 cryptographically secure random bytes |
| `start_at` | UTC timestamp | Must be at or after generation-time now |
| `end_at` | UTC timestamp | Must be after `start_at` and no more than one year after generation-time now |
| `usage_count` | integer | Defaults 0; never negative; increments on successful device authorization |
| `usage_limit` | integer | Inclusive range 1–16 |
| `active` | boolean | Manual deactivation flag; defaults true |
| `deactivated_at` | UTC timestamp, nullable | Set on manual deactivation |
| `created_at` | UTC timestamp | Set at generation |

Effective status is active only when `active` is true, current time is within the validity window, and `usage_count < usage_limit`. Otherwise it is inactive.

## InvitationPrivilege

Represents the privileges granted by an invitation.

| Field | Type | Rules |
|---|---|---|
| `invitation_id` | identifier | References Invitation |
| `privilege` | controlled text | One of `stop`, `forward`, `volume`, `queuing`, `queue_visibility`, `queue_operations` |

An invitation may have zero or more privilege rows. No selected privileges grants none of the listed privileges.

## Relationships and state transitions

- One invitation can authorize up to its usage limit of devices.
- A device may reference the invitation used to register it; deactivating the invitation does not delete or automatically deactivate existing device records.
- Device transition: `active -> inactive`; no reactivation operation is included.
- Invitation transition: `active -> inactive` by administrator action, end-date expiry, or usage exhaustion; no reactivation operation is included.
- Successful token generation creates an invitation with `usage_count = 0` and a unique token.

## Validation invariants

- All privileged mutation and list operations require the existing administrator authorization dependency.
- Tokens must never be generated with a non-cryptographic random source or reused.
- Deactivation operations are idempotent and retain records.
- API responses must not return token values in list endpoints; the generated-token response returns the token only for the creation result.
