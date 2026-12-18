# Data Model: Admin Only Panel Access

## Add-on setting

| Field | Source | Validation |
|---|---|---|
| `admin_only` | Home Assistant add-on options, loaded on startup | JSON boolean. Default and absent are `true`; invalid input does not widen access. |

| Transition | Effective policy |
|---|---|
| Startup with `true` or absent | Require the existing administrator policy for all panel and maintenance operations. |
| Startup with explicit `false` | Allow verified Home Assistant users normal panel operations; require the existing administrator policy for maintenance. |
| Option edited without restart | Continue to use the previous effective value. |
| Restart after switching back on | Reapply the same saved administrator allow-list to all requests, including those from existing ingress sessions. |

## Verified ingress identity

- **User ID**: Nonblank identity from the trusted Supervisor ingress path; required in both modes.
- **Source and ingress token**: Require the verified Supervisor source and the expected ingress token when configured. An unsupported or unverified Supervisor keeps ingress unavailable.
- **Groups**: Supervisor-supplied membership. Only a verified member of `system-admin` satisfies the administrator role; absent groups do not prevent normal panel access in open mode.

## Administrator allow-list

- **Storage**: Existing `configuration.allowed_admin_ids` JSON list; IDs continue to use current normalization rules. No migration.
- **Meaning**: An empty valid list allows any verified administrator; a nonempty list also requires membership. Missing or invalid data denies administrator-policy operations.
- **Relationship**: In open mode, normal panel operations do not require a valid list. Only callers meeting the administrator policy may view or change it. Switching modes does not write it.

The public player setting, invitations, registered devices, and guest sessions retain their existing models and rules.
