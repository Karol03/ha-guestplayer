"""Compatibility check for trusted ingress identity and group headers."""

import http.client
import json
import os
import re
import sys

MIN_SUPERVISOR_VERSION = (2026, 10, 4)


def supports_admin_ingress() -> bool:
    token = os.getenv("SUPERVISOR_TOKEN")
    if not token:
        return False

    connection = http.client.HTTPConnection("supervisor", timeout=3)
    try:
        connection.request("GET", "/info", headers={"Authorization": f"Bearer {token}"})
        response = connection.getresponse()
        if response.status != 200:
            return False
        version = json.load(response)["data"]["supervisor"]
        if not isinstance(version, str) or not re.fullmatch(r"[0-9]{4}\.[0-9]{1,2}\.[0-9]{1,4}", version):
            return False
        return tuple(map(int, version.split("."))) >= MIN_SUPERVISOR_VERSION
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
        return False
    finally:
        connection.close()


if __name__ == "__main__":
    if not supports_admin_ingress():
        minimum = ".".join(map(str, MIN_SUPERVISOR_VERSION))
        sys.exit(f"Admin ingress disabled: could not verify Home Assistant Supervisor {minimum} or newer.")
