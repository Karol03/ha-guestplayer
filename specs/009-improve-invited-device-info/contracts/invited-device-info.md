# Contract: Invited Device Information

## Guest invitation

- `GET /invitation` on the successful HTTPS landing response sends `Accept-CH: Sec-CH-UA-Model, Sec-CH-UA-Platform-Version, Sec-CH-UA-Full-Version-List`. Preserve no-store, CSP, and fragment handling. Do not send `Critical-CH`.
- `POST /invitation` is still the existing same-origin JSON redemption with only `token` in the request body. Supported browsers may supply optional HTTP hints; the server also reads `Sec-CH-UA-Platform`, `Sec-CH-UA` and legacy `User-Agent` for conservative display fallbacks. Absent or malformed metadata does not change the result. Success remains `204`; existing cookies, invalid-invitation behavior, and authorization checks are unchanged. No summary is returned to the guest.
- The guest session response retains its `device_name` field but uses `Unknown device` for new registrations so that it does not expose the administrator-only model. Legacy session names are unchanged.

## Administrator device list

`GET /api/v1/admin/devices` keeps its existing ingress/admin checks and `{ "items": [...] }` shape. Existing item fields remain intact. Each item adds `device_summary`, either `null` for a legacy record or an object with five nullable string fields:

```json
{
  "model": "Pixel 8",
  "system": "Android",
  "system_version": "15",
  "browser": "Chrome",
  "browser_version": "131.0.6778.81"
}
```

`created_at` remains the registration instant, not a preformatted local time. No raw metadata or new public list is exposed. Device deactivation still addresses the device by ID, not label.

## Devices table

| Column | Display |
| --- | --- |
| Name | New entries use two lines: model (or `Unknown`), then system and browser joined by ` · `. With a missing version show only the known name; with an unknown name show `Unknown`. Example: `Pixel 8` on line one, `Android 15 · Chrome 131.0.6778.81` on line two. Legacy entries keep their existing label. |
| Joined | Original invitation registration time as `HH:MM dd-mm-yyyy`; use the administrator browser's local zone, 24-hour time (`00` through `23`), ASCII digits and zero padding, without seconds. Use a dash for a missing/invalid timestamp or a row without an invitation. |
| Other columns | Keep Key, Invitation, Status and Actions. Duplicate Names do not affect the per-device deactivation control. |
