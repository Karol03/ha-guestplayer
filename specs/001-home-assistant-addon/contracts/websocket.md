# WebSocket Contract

The backend exposes `GET /api/v1/playback/ws` on the player listener and the corresponding
ingress-relative path on the administrator listener. Connections require the same authorization
as the route used by the connecting client.

## Client messages

```json
{
  "type": "subscribe",
  "last_revision": 12
}
```

The client may send `subscribe` with the last revision it processed. The server sends a complete
snapshot when the client is behind or when `last_revision` is omitted.

## Server messages

```json
{
  "type": "playback.snapshot",
  "revision": 13,
  "state": {
    "track_id": "track-123",
    "status": "playing",
    "position_seconds": 18.5,
    "position_at": "2026-12-16T19:00:00Z",
    "volume": 0.8,
    "queue": ["track-123"],
    "error_code": null
  }
}
```

The server sends monotonically increasing revisions. Clients discard snapshots older than their
current revision and request a full snapshot after a detected gap. The server bounds each client's
outgoing queue and closes slow connections with a reconnectable error.

## Failure behavior

- `4001`: unauthorized or expired session.
- `4003`: authenticated but forbidden for the requested listener.
- `1013`: temporary service overload or unavailable state; clients reconnect with backoff.
- On reconnect, clients must fetch `/api/v1/playback` before issuing a mutating command.
