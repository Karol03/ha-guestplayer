# Contract: Admin Panel Access

## Home Assistant add-on option

`admin_only` is a boolean labeled **Admin only** in the English configuration UI. It is on by default and changes take effect after restart. Only explicit `false` delegates normal panel use. The sidebar must be enabled separately; in restricted mode its entry may be visible to users who cannot open the panel.

## Authorization matrix

| Caller | On or absent: panel | Off: panel | Maintenance in either mode |
|---|---|---|---|
| Verified Home Assistant administrator meeting the saved allow-list policy | Allow | Allow | Allow |
| Verified Home Assistant administrator excluded by the allow-list or with invalid/missing allow-list data | Deny | Allow | Deny |
| Verified Home Assistant user without the administrator role | Deny | Allow | Deny |
| Request without verified identity or outside the trusted ingress path | Deny | Deny | Deny |

Panel operations cover `/admin/` and its assets and QR pages, health, invitation and device management, dashboard invitation generation, and normal guest settings. Existing API request-origin and CSRF checks still apply to delegated callers. Existing protected asset denials remain generic, and API routes keep their current error envelope and authentication/authorization distinction (`401` for missing identity, `403` for insufficient authority, `503` when ingress readiness is disabled).

## Maintenance and configuration

- `GET /api/v1/admin/config` keeps its existing response for callers meeting administrator policy. For other users admitted in off mode, the configuration omits `allowed_admin_ids`; normal settings are still returned, even if the stored list is invalid.
- `PUT /api/v1/admin/config` permits delegated changes to normal panel settings. A non-null `allowed_admin_ids` update requires administrator policy; a mixed request denied on that basis must change no settings. Omitting the field or sending `null` retains its existing no-op semantics.
- `/api/v1/admin/events` and `/api/v1/admin/backup` retain their existing administrator policy in both modes.
- The public guest listener does not expose admin assets or APIs. Guest invitation redemption, guest authorization, and guest playback obey the same rules as before.
