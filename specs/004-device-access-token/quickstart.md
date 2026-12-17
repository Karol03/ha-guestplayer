# Quickstart: Validate Device Access Token

Prerequisites: Python 3.12 with `pip install -e backend[test]`, Node deps installed (`npm install`), a created invitation (admin UI or `POST /api/v1/admin/invitations`). Run behind HTTPS (or `localhost`) so `Secure` cookies are accepted.

## Automated

```powershell
cd backend; python -m pytest tests -q
cd ..; npx vitest run; npx tsc --noEmit; ruff check backend
npx playwright test e2e/player
```

## Manual scenarios (see [contract](./contracts/access-token.md))

1. `curl -i https://host/` → 404 page.
2. `curl -i -c jar.txt "https://host/invitation?token=<valid>"` → 303, cookie has `HttpOnly; Secure; SameSite=Strict`, token ~86 chars (64 bytes); admin devices list shows a device named after the User-Agent, usage +1.
3. `curl -b jar.txt https://host/api/v1/session` → 200 with privileges; without cookie → 401.
4. Command outside privileges → 403; inside → 200.
5. Invalid, expired, exhausted or deactivated invitation → identical 404, no cookie, no usage change.
6. Fire concurrent redemptions with one use left → exactly one 303.
7. Deactivate device (then separately invitation) in admin → next request with the cookie is refused within 5 s.
8. Repeated bad tokens from one IP → rate limited.
9. Inspect DB and logs: only `token_hash` stored; no plaintext tokens logged.
