# Data Model: Update Admin Panel GUI

These are frontend projections of existing records. No schema or service payload changes are required.

| Entity | Fields and relationships | Rules |
| --- | --- | --- |
| Invitation | `id`, `start_at`, `end_at`, `status`, optional `deactivated_at`, `usage_count`, `usage_limit`, `privileges` | Use local time for display. A listed record can show Inactive (explicit deactivation), Scheduled (before start), Expired (at or after end), Full, or Active. Do not infer access from the display label or recreate records absent from the service. |
| Device | `id`, nullable `invitation_id`, `active`, optional `deactivated_at`, `name`, nullable `device_summary` (optional reported model/system/browser and versions), `created_at`, `key` | Group by exact invitation ID; null or unmatched IDs go under a separate section. Use stable IDs to distinguish duplicate names. Preserve legacy labels, `Unknown` for a missing reported model, and existing join-time fallbacks. For supported dates show local `HH:mm dd-mm-yyyy`. |
| Invitation group (`InvitationGroup`) | `invitation` and `devices` (zero or more associated devices) | Use backend ordering of invitations and devices, show all associated devices, and use recorded redemption count even when a device is deactivated. Show an empty message for a group without devices. |
| Creation result (`CreationResult`) | `invitation`, `token`, `public_url`, derived `shareLink` and optional `qrImage` | Keep credentials in the creation result only. An unavailable QR image does not invalidate the link or token. |
| Health | `service`, `music_assistant` (connection status and available check/sync timestamps) | Loading or unsuccessful response must not be interpreted as healthy. Classify independently of the overview. |
| Guest-player availability (`GuestPlayerAvailability`) | `public_player_enabled`, `loadState` (loading/ready/error), `saveState` (idle/pending/success/error) | No assumed enabled value before load. Publish the new flag only after successful save; otherwise preserve the previous setting. |

## Validation and transitions

- `CreationRequest.start_at` and `CreationRequest.end_at` default to now and roughly 24 hours later; preserve current start clamping and end-date bounds. `CreationRequest.usage_limit` defaults to 1 and must be an integer from 1-16. `CreationRequest.privileges` has no preselected values and requires at least one choice. The service remains the authority.
- Device deactivation transitions an active device to deactivated without reducing recorded usage. There is no reactivation action.
- Invitation deactivation stops new joins: an unused invitation is removed, while a joined invitation and its devices are retained subject to existing expiry and revocation rules. Permanent deletion removes the targeted invitation and linked devices.
- A confirmed mutation and a subsequent overview reload are separate outcomes. If the reload fails, report it and offer retry without inviting the administrator to repeat a mutation that already succeeded.
