# Data Model: Invitation Limits and Token Markers

| Entity | Fields and relationships | Rules and transitions |
|--------|--------------------------|-----------------------|
| Invitation group | Existing ID, source, credential hash, validity, usage count, allowance, state, and privilege records. Devices can refer to an invitation. | Allowance is an integer 1–32. Every retained invitation row counts against the cap. Deactivation alone does not free slots if the row remains; permanent removal does. Legacy groups above 16 remain manageable and block new creation until the count drops below 16. |
| Device access token | Existing device ID, token hash, issue time, invitation reference and active state; add `marker_slot` on the same row. | `marker_slot` is unique across token-bearing rows and is an integer 0–511. A null token hash implies no marker; a non-null token hash requires one. Existing token/session semantics are unchanged. Deactivated or unmatched token-bearing rows reserve their slots until permanently deleted. |
| Marker pair | Catalog coordinates `color_id` and `mark_id`, derived from `marker_slot`. | `color_id = floor(slot / 32)` and `mark_id = slot mod 32`. Both are zero-based, and the registry order is immutable. Values are visual metadata, not credentials. |
| Queue attribution | Transient map keyed by `(queue_id, queue_item_id)` to the originating device ID, separate from queue quota accounting. | Record only acknowledged, best-effort matched additions; follow the stable queue item ID on reorder. Drop associations when their entries leave the known queue, the queue context is reset, or the originating record is gone. Never transfer an old association when its marker slot is reused. |

## Upgrade and writes

- Count non-null token hashes before upgrade. Above 512, report the count and required cleanup and leave the old schema and data untouched. Do not remove, deactivate, replace, or reissue credentials.
- In the successful migration, preserve all invitation columns, rows, child references and indexes while replacing the 1–16 check. Coordinate foreign-key mode outside the rebuild transaction, avoid implicit commits, validate references before commit, and atomically update the revision with the rebuilt schema and backfill. Test upgrades from an empty database and a populated prior revision.
- Backfill token-bearing rows in deterministic order (creation time, then device ID), leaving tokenless rows unmarked. New redemption claims a random free slot, preferring the least-used color and then sign, in the same write transaction as the usage increment and device insert. On exhaustion, neither write persists.
- Attach only a still-retained device's marker to a queue snapshot. Resolve markers in a bounded batch for matched rows rather than performing a lookup for every rendered row. No queue attribution is backfilled on restart.
