import http.client
import re
import shutil
import socket
import subprocess
import threading
import time
import unittest
from contextlib import ExitStack, closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import ClassVar

NGINX = shutil.which("nginx")
CONFIG = Path(__file__).resolve().parents[3] / "rootfs/etc/nginx/nginx.conf"


class Upstream(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    requests: ClassVar[list] = []

    def do_GET(self):
        self.requests.append((self.path, self.headers))
        if self.headers.get("Upgrade") == "websocket":
            self.send_response(101)
            self.send_header("Upgrade", "websocket")
            self.send_header("Connection", "Upgrade")
        elif self.path == "/invitation":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Security-Policy", "script-src 'sha256-test'; frame-ancestors 'none'")
            self.send_header("Content-Length", "0")
        else:
            self.send_response(204)
        self.end_headers()

    do_POST = do_GET

    def log_message(self, *_):
        pass


@unittest.skipUnless(NGINX, "requires a local Nginx binary with the real IP module")
class TestPublicLimits(unittest.TestCase):
    def start_proxy(self, rates=(), connections=(), *, allow_admin=True):
        stack = ExitStack()
        self.addCleanup(stack.close)
        directory = Path(stack.enter_context(TemporaryDirectory()))
        realip = directory / "realip.conf"
        realip.write_text("set_real_ip_from 127.0.0.2;\nreal_ip_header X-Forwarded-For;\n")
        trusted = directory / "trusted_geo.conf"
        trusted.write_text("127.0.0.2 1;\n")
        dashboard_key = directory / "dashboard_key.conf"
        dashboard_key.write_text('proxy_set_header X-GuestPlayer-Dashboard "fixture-key";\n')
        Upstream.requests = []
        upstream = stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), Upstream))
        thread = threading.Thread(target=upstream.serve_forever, daemon=True)
        thread.start()
        stack.callback(upstream.shutdown)
        with closing(socket.socket()) as guest, closing(socket.socket()) as admin:
            guest.bind(("127.0.0.1", 0))
            admin.bind(("127.0.0.1", 0))
            self.guest_port = guest.getsockname()[1]
            self.admin_port = admin.getsockname()[1]

        config = CONFIG.read_text()
        config = (config.replace("listen 8000;", f"listen 127.0.0.1:{self.guest_port};")
                  .replace("listen 8001;", f"listen 127.0.0.1:{self.admin_port};")
                  .replace("allow 172.30.32.2;", "allow 127.0.0.1;" if allow_admin else "deny 127.0.0.1;")
                  .replace("/etc/nginx/realip.conf", str(realip))
                  .replace("/etc/nginx/trusted_geo.conf", str(trusted))
                  .replace("/etc/nginx/dashboard_key.conf", str(dashboard_key))
                  .replace("/dev/stdout", str(directory / "access.log")))
        config = re.sub(r"127\.0\.0\.1:900[01]", f"127.0.0.1:{upstream.server_port}", config)
        for zone in rates:
            config = re.sub(rf"(zone={zone}:1m rate=)\d+r/s;", r"\g<1>1r/m;", config)
            config = re.sub(rf"(limit_req zone={zone}) +burst=\d+ +nodelay;", r"\1;", config)
        for zone, limit in connections:
            config = re.sub(rf"(limit_conn {zone}) \d+;", rf"\g<1> {limit};", config)
        config_file = directory / "nginx.conf"
        config_file.write_text(config)
        command = [NGINX, "-p", str(directory), "-c", str(config_file), "-g",
                   f"daemon off; master_process off; pid {directory / 'nginx.pid'};"]
        stderr = stack.enter_context((directory / "stderr.log").open("w+"))
        process = subprocess.Popen(command, stderr=stderr)

        def stop():
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)

        stack.callback(stop)
        for _ in range(100):
            try:
                with socket.create_connection(("127.0.0.1", self.guest_port), timeout=0.1):
                    return
            except OSError:
                if process.poll() is not None:
                    break
                time.sleep(0.02)
        stderr.seek(0)
        self.fail(f"Nginx did not start: {stderr.read()}")

    def request(self, path, *, client=None, trusted=True, admin=False, upgrade=False, include_headers=False):
        source = "127.0.0.2" if client and trusted else "127.0.0.1"
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.admin_port if admin else self.guest_port,
            source_address=(source, 0), timeout=2,
        )
        headers = {"X-Forwarded-For": client} if client else {}
        if upgrade:
            headers.update({"Upgrade": "websocket", "Connection": "Upgrade"})
        with closing(connection):
            connection.request("GET", path, headers=headers)
            response = connection.getresponse()
            status = response.status
            response_headers = response.headers
            response.close()
            if status == 101:
                tunnel, connection.sock = connection.sock, None
                self.addCleanup(tunnel.close)
                return status, tunnel
            return (status, response_headers) if include_headers else status

    def test_security_headers_on_both_listeners_and_local_errors(self):
        self.start_proxy(rates=("guest_read",))
        fallback = ["default-src 'none'; frame-ancestors 'none'"]
        for path, admin, expected_status, expected_csp in (
            ("/invitation", False, 200, ["script-src 'sha256-test'; frame-ancestors 'none'"]),
            ("/api/v1/session", False, 204, []),
            ("/api/v1/session", False, 429, fallback),
            ("/admin/", False, 404, fallback),
            ("/api/v1/dashboard/state", False, 404, fallback),
            ("/api/v1/admin/health", True, 204, []),
        ):
            with self.subTest(path=path, expected_status=expected_status):
                status, headers = self.request(path, admin=admin, include_headers=True)
                self.assertEqual(status, expected_status)
                self.assertEqual(headers.get_all("X-Content-Type-Options"), ["nosniff"])
                self.assertEqual(headers.get_all("Content-Security-Policy", []), expected_csp)

    def test_security_headers_on_ingress_denial(self):
        self.start_proxy(allow_admin=False)
        status, headers = self.request("/admin/", admin=True, include_headers=True)
        self.assertEqual(status, 403)
        self.assertEqual(headers.get_all("X-Content-Type-Options"), ["nosniff"])
        self.assertEqual(headers.get_all("Content-Security-Policy"), ["default-src 'none'; frame-ancestors 'none'"])

    def test_only_ingress_reaches_the_dashboard_api_with_its_key(self):
        self.start_proxy()
        for path in ("/api/v1/dashboard/state", "//api/v1/dashboard/state", "/api/v1/%64ashboard/state",
                     "/api/v1/x/../dashboard/state"):
            with self.subTest(path=path):
                self.assertEqual(self.request(path), 404)
        self.assertEqual(Upstream.requests, [])
        self.assertEqual(self.request("/api/v1/session"), 204)
        self.assertNotIn("X-GuestPlayer-Dashboard", Upstream.requests[-1][1])
        self.assertEqual(self.request("//api/v1/dashboard/search?q=a%20b", admin=True), 204)
        path, headers = Upstream.requests[-1]
        self.assertEqual(path, "/api/v1/dashboard/search?q=a%20b")
        self.assertEqual(headers.get_all("X-GuestPlayer-Dashboard"), ["fixture-key"])

    def test_per_ip_budget_uses_only_trusted_forwarded_addresses(self):
        self.start_proxy(rates=("guest_http_ip",))
        self.assertEqual(self.request("/api/v1/player/search?q=test"), 204)
        self.assertEqual(self.request("/api/v1/session", client="192.0.2.1", trusted=False), 429)
        self.assertEqual(self.request("/api/v1/player/search", client="192.0.2.2"), 204)

    def test_endpoint_budget_does_not_limit_other_paths(self):
        self.start_proxy(rates=("guest_search",))
        self.assertEqual(self.request("/api/v1/player/search?q=first"), 204)
        self.assertEqual(self.request("/api/v1/player/search?q=second"), 429)
        self.assertEqual(self.request("/api/v1/session"), 204)

    def test_total_rate_budget_spans_endpoints_but_not_ingress(self):
        self.start_proxy(rates=("guest_http_total",))
        self.assertEqual(self.request("/api/v1/player/search"), 204)
        self.assertEqual(self.request("/api/v1/session", client="192.0.2.2"), 429)
        self.assertEqual(self.request("/api/v1/admin/health", admin=True), 204)

    def test_connection_budgets_and_upgrade_slot_reuse(self):
        self.start_proxy(connections=(("guest_conn_total", 3), ("guest_conn_ip", 2)))
        path = "/api/v1/playback/ws"
        status, first = self.request(path, upgrade=True)
        self.assertEqual(status, 101)
        self.assertEqual(self.request("/api/v1/session"), 204)
        status, _ = self.request(path, upgrade=True)
        self.assertEqual(status, 101)
        self.assertEqual(self.request("/api/v1/session"), 429)
        status, _ = self.request(path, upgrade=True, client="192.0.2.2")
        self.assertEqual(status, 101)
        self.assertEqual(self.request("/api/v1/session", client="192.0.2.3"), 429)
        self.assertEqual(self.request("/api/v1/admin/health", admin=True), 204)
        first.close()
        for _ in range(20):
            if self.request("/api/v1/session") == 204:
                break
            time.sleep(0.02)
        else:
            self.fail("closed WebSocket did not release its connection slot")


if __name__ == "__main__":
    unittest.main()
