from app.admin_app import app
from app.core import connect
from fastapi.testclient import TestClient


def test_health_and_events_are_ingress_protected() -> None:
    with connect() as db:
        db.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1", ('["admin"]',))
    with TestClient(app) as client:
        headers = {
            "X-HA-Verified-User": "admin",
            "X-HA-Verified-Source": "supervisor",
            "X-HA-Verified-Groups": "system-admin",
        }
        assert client.get("/api/v1/admin/health", headers=headers).status_code == 200
        assert client.get("/api/v1/admin/events", headers=headers).status_code == 200
