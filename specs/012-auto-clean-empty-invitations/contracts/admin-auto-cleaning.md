# Admin Auto-cleaning Contract

## Footer and properties

- The admin footer presents an **Auto-cleaning** switch and a separate **Auto-cleaning properties** button alongside **Dashboard invitation**. Properties use the existing accessible dialog pattern.
- The properties dialog includes **Delete empty invitations after (minutes)** and explains that a link with no associated devices can be deleted before its normal expiry.
- Trying to enable without a saved delay opens properties with setup guidance and leaves the switch off. Saving the delay does not turn it on. Disabling retains the delay; editing the delay retains the switch state.
- Display pending, validation, and save failure states using existing admin conventions. Failed changes do not replace saved values. A subsequent overview load shows the removal; no live refresh is promised.

## Configuration API

Extend the existing administrator-only `GET /api/v1/admin/config` response with `configuration.auto_cleaning`:

```json
{ "enabled": false, "delay_minutes": null }
```

`PUT /api/v1/admin/config` accepts an optional `auto_cleaning` field containing the complete preference object:

```json
{ "auto_cleaning": { "enabled": true, "delay_minutes": 15 } }
```

- `enabled` is a boolean. `delay_minutes` is null only when disabled, otherwise a whole number from 1 to 525,600. Fractions, strings, booleans in place of a number, out-of-range values, and enabled-without-delay are invalid.
- The footer sends only the field it controls: `{"auto_cleaning":{"delay_minutes":15}}` or `{"auto_cleaning":{"enabled":false}}`. The server merges that field with the current preference atomically. A delay-only request requires a valid non-null delay; an enable-only request requires a saved delay. The response includes the resulting complete `auto_cleaning` preference alongside `"status":"saved"`.
- Omitting `auto_cleaning` leaves its saved state unchanged. A request supplying only `auto_cleaning` does not replace unrelated settings. Existing full-object saves still return `{"status":"saved"}`. Invalid input returns HTTP 422 using the existing error format and does not change saved settings.
- Authorization and responses for unprivileged requests are unchanged. No guest-facing or run-now API is added.

## Cleanup behavior

On startup and once per minute thereafter, an enabled check deletes invitations whose creation time is at or before `now - delay` and which have no associated device at deletion. Manual and dashboard invitations follow the same rule. A committed disable prevents any later age-based deletion; existing expiry and deactivation cleanup remains independent.
