# Data Model: Fast Invitations

## Fast invitation preset

An installation-wide setting on the existing SQLite `configuration` singleton. Store it as one JSON value with the migration default `{"enabled":false,"settings":null}`. No change to existing invitation, device, or token storage.

| Field | Type | Rules |
| --- | --- | --- |
| `enabled` | Boolean | Defaults to `false`; can be `true` only with valid settings. |
| `settings` | Object or null | Null means not configured; allowed only while disabled. A disabled preset can retain valid settings for re-enabling. |
| `settings.lifetime_minutes` | Integer | 1 through 525,600 minutes (365 days), within the existing maximum calendar-year invitation window. |
| `settings.usage_limit` | Integer | 1 through 16, matching manual invitation creation. |
| `settings.privileges` | Nonempty list | Existing `InvitationPrivilege` allowlist; normalize duplicates consistently with manual invitations. |

Save and validate the entire preset as a unit. Omission from an existing admin config update leaves it unchanged; invalid input leaves all fields unchanged. A missing or unreadable persisted preset must not generate an invitation. New and upgraded installations start disabled, including after a migration rerun.

## Guest invitation

Use the existing invitation and privilege records and link builder. On a successful trigger, one server UTC timestamp determines both `start_at` and `end_at = start_at + lifetime_minutes`. A creation transaction reads one preset snapshot and inserts the invitation and its privileges together; serialize it with preset writes so a trigger after a disable has committed cannot mint an invitation. No linkage to the preset is needed after creation. Subsequent changes or disablement do not affect already-issued invitations. Standard expiry, revocation, usage counting, and redemption apply.

## Dashboard result

An ephemeral creation result and locally rendered QR image for the authenticated requester. It contains the newly issued guest-facing URL and can show its expiry. No raw token, QR image, or invitation URL is persisted by the dashboard or logged; the underlying invitation retains the existing token hash only. Clear the result on a fresh trigger, loss of a usable HA session, or card teardown. A renderer failure after successful creation retains only the current result's copyable link and a warning.
