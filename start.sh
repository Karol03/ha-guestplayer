#!/bin/bash
set -e

cd /app
export PYTHONPATH=/app/backend:/app
export PYTHONUNBUFFERED=1

# Home Assistant writes the add-on options to /data/options.json; export them for the backend.
OPTIONS_FILE="${GUESTPLAYER_OPTIONS_FILE:-/data/options.json}"
if [ -f "$OPTIONS_FILE" ]; then
    eval "$(python3 - "$OPTIONS_FILE" <<'PY'
import json, shlex, sys
mapping = {
    "ma_url": "GUESTPLAYER_MA_URL",
    "ma_token": "GUESTPLAYER_MA_TOKEN",
    "ma_player_id": "GUESTPLAYER_MA_PLAYER_ID",
    "public_url": "GUESTPLAYER_PUBLIC_URL",
}
with open(sys.argv[1], encoding="utf-8") as handle:
    options = json.load(handle)
for key, env in mapping.items():
    value = options.get(key)
    if isinstance(value, str) and value.strip():
        print(f"export {env}={shlex.quote(value.strip())}")

# Reverse proxies in front of the public port (e.g. 172.30.32.1 or a tunnel): nginx takes the
# guest's address from X-Forwarded-For only when the request comes from one of them, so the
# redemption rate limit counts guests and not the proxy.
import ipaddress
networks = []
for raw in options.get("trusted_proxies") or []:
    try:
        networks.append(ipaddress.ip_network(str(raw).strip(), strict=False))
    except ValueError:
        print("echo 'ignoring invalid trusted_proxies entry' >&2")
realip = [f"set_real_ip_from {network};" for network in networks]
if realip:
    realip += ["real_ip_header X-Forwarded-For;", "real_ip_recursive on;"]
with open("/etc/nginx/realip.conf", "w", encoding="utf-8") as handle:
    handle.write("\n".join(realip) + "\n")
# Peers whose X-Forwarded-Proto nginx believes.
with open("/etc/nginx/trusted_geo.conf", "w", encoding="utf-8") as handle:
    handle.write("".join(f"{network} 1;\n" for network in networks))
PY
)"
fi

backend=(setpriv --reuid=guestplayer --regid=guestplayer --init-groups --no-new-privs)
if [ "${GUESTPLAYER_DB:-/data/guestplayer.sqlite3}" = /data/guestplayer.sqlite3 ]; then
    # SQLite needs directory write access for WAL files; the sticky bit protects root-owned options.
    mkdir -p /data
    chgrp guestplayer /data
    chmod g+rwx,+t /data
    for db_file in /data/guestplayer.sqlite3{,-wal,-shm,-journal}; do
        if [ -e "$db_file" ]; then
            chown --no-dereference guestplayer:guestplayer "$db_file"
        fi
    done
fi

# Migrate once, before either application starts; the applications only wait for the schema.
"${backend[@]}" python3 -c "from app.core import run_migrations; run_migrations()"

# Guest app: public player, invitations and the only Music Assistant connection.
# --no-access-log: nginx logs requests without query strings; --ws-max-size: oversized
# WebSocket messages are refused before they are buffered.
"${backend[@]}" uvicorn app.guest_app:app --host 127.0.0.1 --port 9000 \
    --proxy-headers --forwarded-allow-ips 127.0.0.1 \
    --no-access-log --ws-max-size 16384 --limit-concurrency 320 &
PLAYER_PID=$!

# Admin app: HA ingress only; it never needs the Music Assistant credentials.
admin_ingress_ready=0
if "${backend[@]}" python3 -m app.auth.supervisor; then
    admin_ingress_ready=1
fi
env -u GUESTPLAYER_MA_URL -u GUESTPLAYER_MA_TOKEN -u GUESTPLAYER_MA_PLAYER_ID \
    GUESTPLAYER_ADMIN_INGRESS_READY="$admin_ingress_ready" \
    "${backend[@]}" uvicorn app.admin_app:app --host 127.0.0.1 --port 9001 &
ADMIN_PID=$!

# Open the ports only once both applications answer, so nobody gets 502 during startup.
python3 - <<'PY'
import sys, time, urllib.error, urllib.request
deadline = time.monotonic() + 60
for url in ("http://127.0.0.1:9000/api/v1/health", "http://127.0.0.1:9001/api/v1/admin/health"):
    while True:
        try:
            urllib.request.urlopen(url, timeout=2)
            break
        except urllib.error.HTTPError:
            break  # an HTTP error from the protected admin endpoint also means it is up
        except OSError:
            if time.monotonic() > deadline:
                sys.exit(f"backend did not start: {url}")
            time.sleep(0.5)
PY

nginx -g 'daemon off;' &
NGINX_PID=$!

trap 'kill "$PLAYER_PID" "$ADMIN_PID" "$NGINX_PID" 2>/dev/null || true' EXIT
trap 'exit 0' TERM INT

wait -n
