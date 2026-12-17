# Data Model: Invited Device Information

## Device

| Field | Storage and meaning |
| --- | --- |
| `id`, `key`, `invitation_id`, `active`, `deactivated_at` | Existing identity, invitation relationship and access lifecycle. Display labels never determine access or uniqueness. |
| `created_at` | Existing registration timestamp in UTC for invitation redemptions; immutable. Joined is derived from this only for an invitation-linked row and only if the stored timestamp is valid and zone-qualified. |
| `name` | Existing required label; preserve all legacy values. For new invited registrations set it to the normalized model, or `Unknown`, for compatibility with the current administrative confirmation and sorting rule. |
| `device_summary` | New nullable SQLite text field holding a JSON object with the five normalized fields below for new invitation registrations. SQL `NULL` identifies a record without the new summary; an object of all null values identifies a new registration whose metadata was unavailable. |

### Device summary fields

| Field | Validation |
| --- | --- |
| `model` | Model hint only. Trim and reject empty values, non-printing characters, values longer than the existing 64-character device name limit, IP address literals (including bracketed addresses and endpoints), and apparent raw user-agent strings. Never guess or derive the model from the legacy user agent. |
| `system`, `browser` | Recognized product names from normalized supported values, or null. Use plain text for all fields and do not render markup. |
| `system_version`, `browser_version` | Nullable; require a matching known system or browser and a bounded numeric version (at most 32 characters; normalize separators when known). Omit misleading or ambiguous versions. |

Do not store raw hints or a new raw user-agent copy. Reject the affected value for malformed or oversized input rather than failing redemption; cap each interpreted header at 1 KiB. No additional device identifiers, network address, location, or personal fields are included.

## States and lifecycle

- Migration preserves existing rows, token data, indexes, and timestamps; no metadata backfill. Legacy invitation-linked rows can still show Joined.
- First successful redemption writes the normalized summary and timestamp in the same transaction that consumes one invitation use and registers the device. Missing metadata still writes an all-null summary.
- Reuse of a recognized session for the same invitation writes neither a device nor a new join time or summary. A rejected redemption must not create one.
- Deactivation and invitation deletion/expiry follow the existing lifecycle; the summary is retained or deleted with its device.
