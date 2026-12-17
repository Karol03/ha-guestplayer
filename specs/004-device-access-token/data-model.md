# Data Model: Device Access Token

Migration `0004_device_access_tokens` (additive).

## Device (existing `devices`, extended)

| Field | Type | Notes |
|-------|------|-------|
| id | TEXT PK | existing |
| name | TEXT | now the sanitized `User-Agent` (1–64 chars) |
| key | TEXT UNIQUE | existing non-sensitive key shown in admin list; generated server-side (`secrets.token_hex(4)`-style short id) |
| invitation_id | TEXT FK | existing |
| token_hash | TEXT UNIQUE NULL | **new** SHA-256 hex of access token; NULL for legacy rows (never authenticates) |
| token_issued_at | TEXT | **new** ISO-8601 UTC |
| last_seen_at | TEXT NULL | **new**, optional, updated at most once per minute |
| active / created_at / deactivated_at | existing | |

Index: `idx_devices_token_hash` (unique).

## Invitation (existing, unchanged)

Validity = `active=1 AND start_at <= now < end_at AND usage_count < usage_limit` (usage limit only for redemption).

## Access Token (not a table)

Secret = 64 random bytes, `token_urlsafe(64)`. Exists in plaintext only in the Set-Cookie header. Valid iff its hash matches a device with `devices.active=1`, linked invitation `active=1` and `start_at <= now < end_at`.

## State transitions

`Invitation valid` --redeem--> `Device active (token issued)` --admin deactivate device / deactivate invitation / end_at passes--> `Access refused` (terminal; new invitation required).
