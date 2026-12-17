from app.admin_app import app
from fastapi.testclient import TestClient


def test_admin_is_denied_without_ingress_identity() -> None:
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/config").status_code == 401

def test_admin_requires_supervisor_source() -> None:
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/config", headers={"X-HA-Verified-User": "admin"}).status_code == 401
