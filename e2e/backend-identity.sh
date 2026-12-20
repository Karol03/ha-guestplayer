#!/bin/bash
set -eu

# Run in a disposable add-on container with --network none --add-host supervisor:127.0.0.1.
python3 - "${1:-fresh}" <<'PY'
import grp
import json
import os
import pwd
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

mode = sys.argv[1]
assert mode in {"fresh", "upgrade", "custom"}
data = Path("/data")
legacy = data / "guestplayer.sqlite3"
db = data / "guestplayer/guestplayer.sqlite3"
options = data / "options.json"
assert not any(path.exists() for path in (legacy, db.parent, options)), "Use an empty disposable /data"
data.mkdir(exist_ok=True)
options.write_text(json.dumps({"ma_token": "fixture-ma-token"}))
options.chmod(0o644)
env = dict(os.environ, SUPERVISOR_TOKEN="fixture-supervisor-token")
env.pop("GUESTPLAYER_DB", None)
if mode == "upgrade":
    os.chown(data, 0, grp.getgrnam("guestplayer").gr_gid)
    data.chmod(0o1775)
    # Leave a committed row in the old WAL without closing the final connection.
    subprocess.run([sys.executable, "-c", """
import os, sqlite3, sys
os.environ["GUESTPLAYER_DB"] = sys.argv[1]
from app.core import run_migrations
run_migrations()
db = sqlite3.connect(sys.argv[1])
db.execute('PRAGMA journal_mode=WAL')
db.execute("UPDATE configuration SET allowed_admin_ids='[\\"legacy-admin\\"]' WHERE id=1")
db.execute('CREATE TABLE isolation_probe (writer TEXT)')
db.execute("INSERT INTO isolation_probe VALUES ('legacy')")
db.commit()
os._exit(0)
""", str(legacy)], env=dict(env, PYTHONPATH="/app/backend:/app"), check=True)
    assert Path(f"{legacy}-wal").stat().st_size > 0
elif mode == "custom":
    db = Path("/tmp/isolation-custom/custom.sqlite3")
    db.parent.mkdir()
    os.chown(db.parent, 0, grp.getgrnam("guestplayer-db").gr_gid)
    db.parent.chmod(0o2770)
    env["GUESTPLAYER_DB"] = str(db)


class Supervisor(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/info" or self.headers.get("Authorization") != "Bearer fixture-supervisor-token":
            self.send_error(403)
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"data":{"supervisor":"2026.10.4"}}')

    def log_message(self, *_):
        pass


# Only the fixture's listener address changes; exercise the image's ingress headers and gate.
nginx = Path("/etc/nginx/nginx.conf")
config = nginx.read_text()
assert "allow 172.30.32.2;" in config
nginx.write_text(config.replace("allow 172.30.32.2;", "allow 127.0.0.1;"))
with HTTPServer(("127.0.0.1", 80), Supervisor) as supervisor:
    threading.Thread(target=supervisor.serve_forever, daemon=True).start()

    def status(port, path, headers=None):
        try:
            with urlopen(Request(f"http://127.0.0.1:{port}{path}", headers=headers or {}), timeout=2) as response:
                return response.status
        except HTTPError as error:
            return error.code

    def verify(restart):
        startup = subprocess.Popen(["/bin/bash", "/app/start.sh"], env=env)
        try:
            for _ in range(120):
                assert startup.poll() is None, "Startup exited before the guest listener was ready"
                try:
                    if status(8000, "/api/v1/health") == 200:
                        break
                except OSError:
                    pass
                time.sleep(0.5)
            else:
                raise AssertionError("GuestPlayer did not start")

            roles = {b"app.guest_app:app": "guestplayer", b"app.admin_app:app": "guestplayer-admin"}
            pids = {}
            for process in Path("/proc").glob("[0-9]*"):
                try:
                    args = (process / "cmdline").read_bytes().split(b"\0")
                    if len(args) < 3 or not args[1].endswith(b"/uvicorn") or args[2] not in roles:
                        continue
                    fields = dict(line.split(":", 1) for line in (process / "status").read_text().splitlines())
                except FileNotFoundError:
                    continue
                account = pwd.getpwnam(roles[args[2]])
                assert int(fields["Uid"].split()[1]) == account.pw_uid != 0
                assert int(fields["Gid"].split()[1]) == account.pw_gid != 0
                assert fields["NoNewPrivs"].strip() == "1"
                pids[account.pw_name] = process.name
            assert pids.keys() == set(roles.values())
            assert len({pwd.getpwnam(name).pw_uid for name in pids}) == 2
            assert len({pwd.getpwnam(name).pw_gid for name in pids}) == 2

            for role, pid in pids.items():
                subprocess.run([
                    "setpriv", f"--reuid={role}", f"--regid={role}", "--init-groups",
                    sys.executable, "-c", """
import os, sqlite3, sys
from pathlib import Path
pid, role, db, restart = sys.argv[1:]
keys = {entry.split(b"=", 1)[0] for entry in Path(f"/proc/{pid}/environ").read_bytes().split(b"\\0")}
assert b"SUPERVISOR_TOKEN" not in keys
assert (b"GUESTPLAYER_MA_TOKEN" in keys) == (role == "guestplayer")
assert (b"GUESTPLAYER_DASHBOARD_KEY" in keys) == (role == "guestplayer")
assert not os.access("/etc/nginx/dashboard_key.conf", os.R_OK)
assert not os.access("/root", os.X_OK)
if role == "guestplayer-admin":
    assert not any(key.startswith(b"GUESTPLAYER_MA_") for key in keys)
assert not os.access("/data/options.json", os.R_OK)
assert not os.access("/data", os.W_OK)
with sqlite3.connect(db) as connection:
    connection.execute("CREATE TABLE IF NOT EXISTS isolation_probe (writer TEXT)")
    connection.execute("INSERT INTO isolation_probe VALUES (?)", (role + restart,))
""", pid, role, str(db), str(restart),
                ], check=True)

            assert status(8000, "/api/v1/admin/health") == 404
            assert status(8000, "/api/v1/dashboard/state") == 404
            assert status(8001, "/api/v1/dashboard/state") == 401
            assert status(8001, "/api/v1/admin/health") in {401, 403}
            with sqlite3.connect(db) as connection:
                if mode == "upgrade" and not restart:
                    admins = connection.execute("SELECT allowed_admin_ids FROM configuration WHERE id=1").fetchone()
                    assert json.loads(admins[0]) == ["legacy-admin"]
                connection.execute("UPDATE configuration SET allowed_admin_ids='[]' WHERE id=1")
                writers = {row[0] for row in connection.execute("SELECT writer FROM isolation_probe")}
            headers = {"X-Remote-User-Id": "fixture-admin", "X-Remote-User-Groups": "system-admin"}
            assert status(8001, "/api/v1/admin/health", headers) == 200
            assert status(8001, "/api/v1/dashboard/state", headers) == 200
            assert status(8000, "/api/v1/dashboard/state", headers) == 404
            assert not legacy.exists()
            expected = {role + str(run) for role in pids for run in range(restart + 1)}
            assert writers == (expected | ({"legacy"} if mode == "upgrade" else set()))
        finally:
            startup.terminate()
            startup.wait(timeout=10)
        for port in (8000, 8001, 9000, 9001):
            for _ in range(100):
                with socket.socket() as probe:
                    if probe.connect_ex(("127.0.0.1", port)) != 0:
                        break
                time.sleep(0.05)
            else:
                raise AssertionError(f"Listener {port} did not stop")

    verify(0)
    verify(1)
    supervisor.shutdown()
print(f"Backend isolation and SQLite persistence verified: {mode}")
PY
