"""Install the dashboard player card in Home Assistant.

start.sh runs this once, as root, before the applications start: only this step can reach the Home
Assistant configuration directory and API. A failure is reported and never stops the add-on.
"""

from __future__ import annotations

import hashlib
import http.client
import itertools
import json
import os
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

CARD = "guestplayer-player-card.js"
SOURCE = Path("/app/frontend/dashboard") / CARD
# Mounted below /root (config.yaml), which the unprivileged application users cannot enter.
HOME_ASSISTANT_CONFIG = Path("/root/homeassistant")
WEBSOCKET_URL = "ws://supervisor/core/websocket"
TIMEOUT_SECONDS = 5


class InstallError(Exception):
    pass


def addon_slug(token: str) -> str:
    connection = http.client.HTTPConnection("supervisor", timeout=TIMEOUT_SECONDS)
    try:
        connection.request("GET", "/addons/self/info", headers={"Authorization": f"Bearer {token}"})
        response = connection.getresponse()
        if response.status != 200:
            raise InstallError(f"Supervisor answered {response.status} to the add-on information request")
        slug = json.load(response)["data"]["slug"]
    except (http.client.HTTPException, ValueError, KeyError, TypeError) as exc:
        raise InstallError("Supervisor returned no add-on slug") from exc
    finally:
        connection.close()
    if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", slug):
        raise InstallError("Supervisor returned an invalid add-on slug")
    return slug


def copy_card(source: Path, config: Path) -> bool:
    """Copy the card to www/guestplayer. Return whether www is new, so not served before a restart."""
    if not config.is_dir():
        raise InstallError("the Home Assistant configuration directory is not mounted")
    www = config / "www"
    new_www = not www.is_dir()
    directory = www / "guestplayer"
    directory.mkdir(parents=True, exist_ok=True)
    content = source.read_bytes()
    target = directory / CARD
    if not target.is_file() or target.read_bytes() != content:
        # Replaced in one step, so a browser never loads half a file.
        temporary = directory / f".{CARD}.tmp"
        temporary.write_bytes(content)
        temporary.chmod(0o644)
        temporary.replace(target)
    return new_www


def resource_url(source: Path, slug: str) -> str:
    # The card reads its add-on from this address; the version makes browsers load a new release.
    version = hashlib.sha256(source.read_bytes()).hexdigest()[:12]
    return f"/local/guestplayer/{CARD}?{urlencode({'addon': slug, 'v': version})}"


def _is_card(resource: dict[str, Any]) -> bool:
    path = urlsplit(str(resource.get("url", ""))).path
    return path.startswith("/local/") and path.rsplit("/", 1)[-1] == CARD


def register_resource(url: str, token: str, websocket_url: str = WEBSOCKET_URL) -> None:
    """Point the card's dashboard resource to url, creating it when there is none."""
    with connect(websocket_url, open_timeout=TIMEOUT_SECONDS, close_timeout=1, proxy=None, max_size=None) as socket:
        def receive() -> dict[str, Any]:
            return json.loads(socket.recv(timeout=TIMEOUT_SECONDS))

        ids = itertools.count(1)

        def call(command: str, **data: Any) -> Any:
            message_id = next(ids)
            socket.send(json.dumps({"id": message_id, "type": command, **data}))
            while (reply := receive()).get("id") != message_id:
                pass
            if not reply.get("success"):
                code = (reply.get("error") or {}).get("code")
                if code == "unknown_command":
                    raise InstallError("dashboard resources are managed in YAML")
                raise InstallError(f"Home Assistant refused {command}: {code}")
            return reply.get("result")

        receive()  # auth_required
        socket.send(json.dumps({"type": "auth", "access_token": token}))
        if receive().get("type") != "auth_ok":
            raise InstallError("Home Assistant refused the add-on's connection")
        # Safe mode hides existing resources; creating one now would leave a duplicate.
        if call("get_config").get("safe_mode"):
            raise InstallError("Home Assistant is in safe mode")
        # Includes a copy installed by hand earlier. Two versions on one page would compete.
        existing = [resource for resource in call("lovelace/resources") if _is_card(resource)]
        if not existing:
            call("lovelace/resources/create", res_type="module", url=url)
        for resource in existing:
            if resource.get("url") == url and resource.get("type") == "module":
                continue
            if "id" not in resource:
                raise InstallError("dashboard resources are managed in YAML")
            call("lovelace/resources/update", resource_id=resource["id"], res_type="module", url=url)


def install() -> None:
    token = os.getenv("SUPERVISOR_TOKEN")
    if not token:
        raise InstallError("no Supervisor token")
    new_www = copy_card(SOURCE, HOME_ASSISTANT_CONFIG)
    if new_www:
        print("Created the Home Assistant www directory. Restart Home Assistant once to load the dashboard card.",
              flush=True)
    url = resource_url(SOURCE, addon_slug(token))
    try:
        register_resource(url, token)
    except (InstallError, OSError, ValueError, WebSocketException) as exc:
        raise InstallError(f"{exc or type(exc).__name__}; add {url} as a JavaScript module resource by hand") from exc


if __name__ == "__main__":
    try:
        install()
    except (InstallError, OSError) as exc:
        sys.exit(f"Dashboard card not installed: {exc}")
    print("Dashboard card installed.")
