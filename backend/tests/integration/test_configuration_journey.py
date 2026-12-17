from app.admin_app import app
from app.core import connect
from fastapi.testclient import TestClient


def test_admin_configuration_round_trip() -> None:
    with connect() as db:
        db.execute("UPDATE configuration SET allowed_admin_ids='admin' WHERE id=1")
    with TestClient(app) as client:
        headers = {"X-HA-Verified-User": "admin", "X-HA-Verified-Source": "supervisor",
                   "X-HA-Verified-Groups": "system-admin",
                   "X-GuestPlayer-CSRF": "1", "Sec-Fetch-Site": "same-origin",
                   "Origin": "https://ha.example:8123"}
        saved = client.put("/api/v1/admin/config", headers=headers,
                           json={"public_player_enabled": False, "allowed_admin_ids": ["admin"]})
        assert saved.status_code == 200
        config = client.get("/api/v1/admin/config", headers=headers).json()["configuration"]
        assert config == {"public_player_enabled": False, "allowed_admin_ids": ["admin"]}
        client.put("/api/v1/admin/config", headers=headers, json={"public_player_enabled": True})
