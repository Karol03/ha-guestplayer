#!/bin/bash
set -e

cd /app
export PYTHONPATH=/app/backend:/app
export PYTHONUNBUFFERED=1
umask 0007

guest=(setpriv --reuid=guestplayer --regid=guestplayer --init-groups --no-new-privs)
admin=(setpriv --reuid=guestplayer-admin --regid=guestplayer-admin --init-groups --no-new-privs)
without_ma=(env -u GUESTPLAYER_MA_URL -u GUESTPLAYER_MA_TOKEN -u GUESTPLAYER_MA_PLAYER_ID)

require_regular_file() {
    if [ -L "$1" ] || { [ -e "$1" ] && [ ! -f "$1" ]; }; then
        printf 'Expected a regular file: %s\n' "$1" >&2
        exit 1
    fi
}

legacy_db=/data/guestplayer.sqlite3
state_dir=/data/guestplayer
default_db="$state_dir/guestplayer.sqlite3"
if [ "${GUESTPLAYER_DB:-$default_db}" = "$legacy_db" ]; then
    GUESTPLAYER_DB="$default_db"
fi
export GUESTPLAYER_DB="${GUESTPLAYER_DB:-$default_db}"

# Previous versions granted guestplayer write access to /data itself.
mkdir -p /data
if [ "$GUESTPLAYER_DB" = "$default_db" ] || [ "$(stat -c %G /data)" = guestplayer ]; then
    chmod g-w,o-w /data
    chgrp guestplayer-db /data
    chmod g+x /data
fi

# Home Assistant writes the add-on options to /data/options.json; export them for the backend.
OPTIONS_FILE="${GUESTPLAYER_OPTIONS_FILE:-/data/options.json}"
admin_only=1
if [ "$OPTIONS_FILE" = /data/options.json ]; then
    require_regular_file "$OPTIONS_FILE"
    if [ -f "$OPTIONS_FILE" ]; then
        chown root "$OPTIONS_FILE"
        chmod go-rwx "$OPTIONS_FILE"
    fi
fi
if [ -f "$OPTIONS_FILE" ]; then
    eval "$(python3 - "$OPTIONS_FILE" <<'PY'
import json, shlex, sys

from app.auth.admin_mode import admin_only_option

mapping = {
    "ma_url": "GUESTPLAYER_MA_URL",
    "ma_token": "GUESTPLAYER_MA_TOKEN",
    "ma_player_id": "GUESTPLAYER_MA_PLAYER_ID",
    "public_url": "GUESTPLAYER_PUBLIC_URL",
}
with open(sys.argv[1], encoding="utf-8") as handle:
    options = json.load(handle)
print(f"admin_only={int(admin_only_option(options))}")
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

if [ "$GUESTPLAYER_DB" = "$default_db" ]; then
    if [ -L "$state_dir" ]; then
        printf 'Expected a real SQLite state directory: %s\n' "$state_dir" >&2
        exit 1
    fi
    mkdir -p "$state_dir"
    chown root:guestplayer-db "$state_dir"
    chmod 2770 "$state_dir"
    for db_file in "$default_db"{,-wal,-shm,-journal}; do
        require_regular_file "$db_file"
    done

    require_regular_file "$legacy_db"
    if [ -f "$legacy_db" ] && [ ! -e "$default_db" ]; then
        # Move sidecars first: a restart before the final rename resumes the upgrade.
        for suffix in -wal -shm -journal ''; do
            source="$legacy_db$suffix"
            target="$default_db$suffix"
            require_regular_file "$source"
            if [ -e "$source" ]; then
                if [ -e "$target" ]; then
                    printf 'Cannot move SQLite state over an existing file: %s\n' "$target" >&2
                    exit 1
                fi
                mv -T -- "$source" "$target"
            fi
        done
    fi
    # SQLite derives sidecar modes from the database, so create it group-writable.
    if [ ! -e "$default_db" ]; then
        : > "$default_db"
    fi
    for db_file in "$default_db"{,-wal,-shm,-journal}; do
        if [ -e "$db_file" ]; then
            chown guestplayer:guestplayer-db "$db_file"
            chmod 0660 "$db_file"
        fi
    done
else
    # Custom paths use operator-managed directories; never change their ownership as root.
    env -u SUPERVISOR_TOKEN "${without_ma[@]}" "${guest[@]}" bash -ec '
        if [ ! -e "$GUESTPLAYER_DB" ]; then
            mkdir -p -- "$(dirname -- "$GUESTPLAYER_DB")"
            set -o noclobber
            : > "$GUESTPLAYER_DB"
        fi
    '
fi

# The Supervisor token is needed only for the dashboard card and the ingress compatibility check.
# The card step runs as root; its failure or a slow Home Assistant must not stop the add-on.
chmod 0700 /root
timeout 30 "${without_ma[@]}" python3 -m app.dashboard_card || true
admin_ingress_ready=0
if "${without_ma[@]}" "${admin[@]}" python3 -m app.auth.supervisor; then
    admin_ingress_ready=1
fi
unset SUPERVISOR_TOKEN

# Migrate once, before either application starts; the applications only wait for the schema.
"${without_ma[@]}" "${guest[@]}" python3 -c "from app.core import run_migrations; run_migrations()"

# nginx adds this key on the ingress listener only, so the guest app can tell dashboard requests
# from public ones. It is new on every start; only root can read the file.
dashboard_key="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
# The image ships an empty file with ordinary permissions, which umask would not change.
rm -f /etc/nginx/dashboard_key.conf
(umask 077; printf 'proxy_set_header X-GuestPlayer-Dashboard "%s";\n' "$dashboard_key" > /etc/nginx/dashboard_key.conf)

# Guest app: public player, invitations and the only Music Assistant connection.
# --no-access-log: nginx logs requests without query strings; --ws-max-size: oversized
# WebSocket messages are refused before they are buffered.
GUESTPLAYER_DASHBOARD_KEY="$dashboard_key" \
    GUESTPLAYER_ADMIN_INGRESS_READY="$admin_ingress_ready" GUESTPLAYER_ADMIN_ONLY="$admin_only" \
    "${guest[@]}" uvicorn app.guest_app:app --host 127.0.0.1 --port 9000 \
    --proxy-headers --forwarded-allow-ips 127.0.0.1 \
    --no-access-log --ws-max-size 16384 --limit-concurrency 320 &
PLAYER_PID=$!

# Admin app: HA ingress only; it never needs the Music Assistant credentials.
"${without_ma[@]}" GUESTPLAYER_ADMIN_INGRESS_READY="$admin_ingress_ready" GUESTPLAYER_ADMIN_ONLY="$admin_only" \
    "${admin[@]}" uvicorn app.admin_app:app --host 127.0.0.1 --port 9001 &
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

"${without_ma[@]}" nginx -g 'daemon off;' &
NGINX_PID=$!

trap 'kill "$PLAYER_PID" "$ADMIN_PID" "$NGINX_PID" 2>/dev/null || true' EXIT
trap 'exit 0' TERM INT

wait -n
