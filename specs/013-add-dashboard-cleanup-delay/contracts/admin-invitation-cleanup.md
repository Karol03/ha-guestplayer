# Contract: Admin invitation cleanup and overview

## Settings

`GET /api/v1/admin/config` returns the complete `configuration.auto_cleaning` preference. The fresh default is:

```json
{"enabled":false,"delay_minutes":null,"dashboard_delay_minutes":null}
```

`PUT /api/v1/admin/config` retains the existing admin-only route and outer response conventions. The footer sends either `{"auto_cleaning":{"enabled":true}}` or `{"auto_cleaning":{"delay_minutes":30,"dashboard_delay_minutes":5}}`, with the same toggle form for disabling. A successful footer update returns `status: "saved"` and the resulting complete `auto_cleaning` preference.

- Settings updates merge only properties explicitly supplied. Existing enabled-only, add-on-delay-only, and legacy full (`enabled` plus `delay_minutes`) requests preserve an omitted dashboard delay. Legacy full saves still return `{"status":"saved"}`. Omitting `auto_cleaning` leaves its preference untouched.
- Delay edits require whole numbers from 1 to 525,600; reject non-integers, booleans, numeric strings, and out-of-range values. Preserve the existing legacy full-save allowance for null `delay_minutes` when disabled. Dashboard null is an unconfigured read state, not a way to clear a saved value.
- Reject an update with HTTP 422 when the resulting preference would be enabled without both delays, including legacy callers that try to enable an unconfigured instance. Invalid settings leave the saved configuration unchanged. Authorization and unrelated settings are unchanged.
- The properties dialog labels both sources explicitly, explains that empty invitations may be removed before expiry, and shows validation or save errors without presenting unsaved values as saved. Both dialog inputs are required to save. Attempting to enable with a missing delay opens properties and leaves the switch off.

## Invitation responses and overview

- `GET /api/v1/admin/invitations` and both admin creation responses (`POST /api/v1/admin/invitations` and `POST /api/v1/admin/invitations/fast`) include `source` on the invitation representation. Allowed values: `addon`, `dashboard`, `unknown`. Neither create request supplies the source.
- Only `dashboard` cards get a slightly lighter background and a visible `Dashboard invitation` text label. `addon` and `unknown` retain the existing appearance. Apply the same rule to confirmed local entries and loaded entries, regardless of invitation status or whether cleanup is enabled. Keep text and controls readable, keyboard interaction intact, and existing statuses, sorting, and actions unchanged.
- No change to guest-facing responses, invitation validity, or device access.
