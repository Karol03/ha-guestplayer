# Admin Invitation API Contract

All routes are under `/api/v1/admin`, require the existing Home Assistant supervisor-ingress administrator headers, and use the repository's standard `{ "error": { "code", "message", "details"? } }` error shape.

## GET `/devices`

Returns all registered devices.

```json
{
  "items": [
    {
      "id": "device-1",
      "name": "Living room",
      "key": "device-key",
      "invitation_id": "invitation-1",
      "active": true,
      "created_at": "2026-12-16T20:00:00+00:00"
    }
  ]
}
```

List responses do not expose invitation tokens.

## POST `/devices/{device_id}/deactivate`

Deactivates the selected device. The operation is idempotent.

Response:

```json
{ "status": "deactivated", "device_id": "device-1" }
```

## GET `/invitations`

Returns invitations without token values.

```json
{
  "items": [
    {
      "id": "invitation-1",
      "status": "active",
      "start_at": "2026-12-16T20:00:00+00:00",
      "end_at": "2027-01-16T20:00:00+00:00",
      "usage_count": 2,
      "usage_limit": 4,
      "privileges": ["volume", "queue_visibility"]
    }
  ]
}
```

## POST `/invitations`

Creates an invitation and returns the token exactly once in the successful response.

Request:

```json
{
  "start_at": "2026-12-16T21:00:00+00:00",
  "end_at": "2027-01-16T21:00:00+00:00",
  "usage_limit": 4,
  "privileges": ["volume", "queue_visibility"]
}
```

Response:

```json
{
  "invitation": {
    "id": "invitation-1",
    "status": "active",
    "start_at": "2026-12-16T21:00:00+00:00",
    "end_at": "2027-01-16T21:00:00+00:00",
    "usage_count": 0,
    "usage_limit": 4,
    "privileges": ["volume", "queue_visibility"]
  },
  "token": "<base64 token>"
}
```

Invalid dates, usage limits outside 1–16, unknown privileges, and persistence/generation failures return an error and do not create a successful result.

## POST `/invitations/{invitation_id}/deactivate`

Deactivates the selected active invitation. The operation is idempotent.

Response:

```json
{ "status": "deactivated", "invitation_id": "invitation-1" }
```
