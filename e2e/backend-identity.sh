#!/bin/bash
set -eu

/bin/bash /app/start.sh &
startup_pid=$!
trap 'kill "$startup_pid" 2>/dev/null || true; wait "$startup_pid" || true' EXIT

python3 - <<'PY'
import time
import urllib.request
from pathlib import Path

for _ in range(120):
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/api/v1/health", timeout=1):
            break
    except OSError:
        time.sleep(0.5)
else:
    raise SystemExit("GuestPlayer did not start")

expected = {b"app.guest_app:app", b"app.admin_app:app"}
uids = {}
for process in Path("/proc").glob("[0-9]*"):
    try:
        args = (process / "cmdline").read_bytes().split(b"\0")
        if len(args) < 3 or not args[1].endswith(b"/uvicorn") or args[2] not in expected:
            continue
        status = (process / "status").read_text()
    except FileNotFoundError:
        continue
    uids[args[2]] = next(line.split()[2] for line in status.splitlines() if line.startswith("Uid:"))

if uids.keys() != expected or "0" in uids.values():
    raise SystemExit(f"Expected both Uvicorn processes to run without root; effective UIDs: {uids}")
print(f"Uvicorn effective UIDs: {uids}")
PY
