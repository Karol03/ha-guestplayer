# Data Model: Update Admin Panel GUI

These are frontend projections of existing records. No schema or service payload changes are required.

| Entity | Fields and relationships | Rules |
| --- | --- | --- |
| Invitation | ID, start/end timestamps, returned status, optional deactivation timestamp, recorded usage/limit, permissions | Use local time for display. A listed record can show Inactive (explicit deactivation), Scheduled (before start), Expired (at or after end), Full, or Active. Do not infer access from the display label or recreate records absent from the service. |
| Device | ID, nullable invitation ID, active flag, optional deactivation timestamp, name, optional model/system/browser and versions, registration timestamp, key | Group by exact invitation ID; null or unmatched IDs go under a separate section. Use stable IDs to distinguish duplicate names. Preserve legacy labels, `Unknown` for a missing reported model, and existing join-time fallbacks. For supported dates show local `HH:mm dd-mm-yyyy`. |
| Invitation group | Invitation and zero or more associated devices | Use backend ordering of invitations and devices, show all associated devices, and use recorded redemption count even when a device is deactivated. Show an empty message for a group without devices. |
| Creation result | Created invitation, token, configured public base URL, derived share link and optional QR image | Keep credentials in the creation result only. An unavailable QR image does not invalidate the link or token. |
| Health | Service status, Music Assistant connection status and available check/sync timestamps | Loading or unsuccessful response must not be interpreted as healthy. Classify independently of the overview. |
| Guest-player availability | Saved enabled flag, loading/error state, pending save | No assumed enabled value before load. Publish the new flag only after successful save; otherwise preserve the previous setting. |

## Validation and transitions

- Creation retains existing start and end defaults (now and roughly 24 hours later), default usage limit of 1, and no preselected permissions. Require at least one permission and an integer limit of 1-16; preserve current start clamping and end-date bounds. The service remains the authority.
- Device deactivation transitions an active device to deactivated without reducing recorded usage. There is no reactivation action.
- Invitation deactivation stops new joins: an unused invitation is removed, while a joined invitation and its devices are retained subject to existing expiry and revocation rules. Permanent deletion removes the targeted invitation and linked devices.
- A confirmed mutation and a subsequent overview reload are separate outcomes. If the reload fails, report it and offer retry without inviting the administrator to repeat a mutation that already succeeded.
