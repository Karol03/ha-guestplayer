# Interface Contracts: Limits and Marker Display

## Invitation management

- `POST /api/v1/admin/invitations` and the dashboard settings in `PUT /api/v1/admin/config` accept a device allowance of 1–32 inclusive. Reject invalid values with HTTP 422 and show the allowed range in the form. Saving dashboard settings does not create a group.
- `POST /api/v1/admin/invitations` and `POST /api/v1/admin/invitations/fast` share the same 16-group cap. At or above it, return HTTP 409 with a clear group-limit message and no success payload, invitation, link, or QR code. Dashboard popup and inline card must surface the error rather than showing stale or success-shaped output.
- Admin capacity feedback distinguishes group fullness from marker exhaustion; it identifies 16 groups and 512 token slots as separate limits. Only permanent removal frees retained capacity.
- Guest redemption keeps the existing public failure shape at invitation or marker exhaustion, with no usage increment or new session. Already registered sessions are unaffected.

## Marker metadata

On `GET /api/v1/admin/devices`, add `marker: { "color_id": 0, "mark_id": 0 }` for a device with a retained token, or `marker: null` for a legacy device with no token. Both IDs are integers from the [marker catalog](marker-catalog.md). Render the same catalog marker for grouped and unmatched device tiles. Do not expose raw tokens, token hashes, or marker slots in these fields.

`GET /api/v1/session` returns the same `marker` for the requesting device, shown to the guest as a greeting above the search box.

On `GET /api/v1/player/state`, `GET /api/v1/player/queue` and state snapshots on `/api/v1/playback/ws`, add the same optional `marker` object to each attributed queue item. Omit it for an unknown or ambiguously matched item, a missing device record, and after a proxy restart until new additions are matched. Preserve existing queue visibility gating. No originating device ID, name, key, credential or hash is added to guest queue output.

Use the common queue projection across REST and WebSocket. After attribution changes, publish a fresh state snapshot even when Music Assistant sent a queue event before the match completed. External additions, rejected commands, and timeouts must not be assigned a marker by a delayed guess. If a simultaneous external addition is indistinguishable, the marker remains best-effort rather than authoritative.
