# Contract: Add-on options

```yaml
# config.yaml
options:
  ma_url: ""
  ma_token: ""
schema:
  ma_url: url?
  ma_token: password?
```

| Option | Required | Meaning |
|--------|----------|---------|
| `ma_url` | yes (for MA features) | Music Assistant base URL, e.g. `http://homeassistant.local:8095` |
| `ma_token` | yes (for MA features) | Long-lived MA token; treated as a secret |

Exported to the backend as `GUESTPLAYER_MA_URL` and `GUESTPLAYER_MA_TOKEN`. If either is empty the connection
status is `unconfigured` and every action/info request behaves as denied (no-op / empty).
