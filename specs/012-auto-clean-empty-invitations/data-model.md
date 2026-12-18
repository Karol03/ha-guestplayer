# Data Model: Auto-cleaning toggle

| Entity | Relevant fields | Rules |
|---|---|---|
| Configuration singleton | `auto_cleaning.enabled`, `auto_cleaning.delay_minutes` | Store the preference as one JSON value following `fast_invitation`. Migration defaults new and existing instances to `false` and `null`, preserving other settings. A non-null delay is a whole number from 1 to 525,600; enabled requires a delay. |
| Invitation | `id`, `created_at` | Reuse the existing creation timestamp. Eligible at `created_at <= now - delay_minutes` when enabled and no device is associated. `start_at`, `end_at`, `active`, and `usage_count` are not filters for this rule. |
| Device | `invitation_id` | Any associated row protects the invitation regardless of device activity. Age-based cleanup never deletes a device row. |

## State and transactions

- **Unconfigured** (`false`, `null`): switch stays off; the administrator must save a delay first.
- **Configured, off** (`false`, valid delay): existing cleanup runs as before; no age-based removals. Enablement retains the delay.
- **Configured, on** (`true`, valid delay): startup and periodic checks apply the current delay to every invitation. Editing the delay keeps the state and does not change timestamps. Disabling retains the saved delay.
- Read the preference and delete qualifying invitations within one SQLite write transaction. The transaction serializes with joins and settings updates. Invitation privilege rows follow their existing cascades. Age-based deletion is permanent and has no restore transition.
