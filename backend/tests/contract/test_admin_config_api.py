import pytest
from app.admin_app import app
from fastapi.testclient import TestClient


def test_admin_is_denied_without_ingress_identity() -> None:
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/config").status_code == 401

def test_admin_requires_supervisor_source() -> None:
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/config", headers={"X-HA-Verified-User": "admin"}).status_code == 401


@pytest.mark.parametrize(("method", "path"), [
    ("PUT", "/config"),
    ("POST", "/backup"),
    ("POST", "/invitations"),
    ("POST", "/invitations/invitation-id/deactivate"),
    ("POST", "/devices/device-id/deactivate"),
])
def test_admin_mutations_require_csrf_header(method, path) -> None:
    ingress = {"X-HA-Verified-User": "admin", "X-HA-Verified-Source": "supervisor"}
    with TestClient(app) as client:
        response = client.request(method, f"/api/v1/admin{path}", headers=ingress, json={})
    assert response.status_code == 403
    assert response.json()["error"]["message"] == "CSRF check failed"


def test_ingress_rejects_cross_origin_fetch_metadata_and_has_no_csrf_preflight() -> None:
    with TestClient(app) as client:
        response = client.put("/api/v1/admin/config", json={}, headers={
            "X-HA-Verified-User": "admin", "X-HA-Verified-Source": "supervisor",
            "X-GuestPlayer-CSRF": "1", "Sec-Fetch-Site": "same-site",
        })
        assert response.status_code == 403
        preflight = client.options("/api/v1/admin/config", headers={
            "Origin": "https://other.example", "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "X-GuestPlayer-CSRF",
        })
        assert "access-control-allow-origin" not in preflight.headers
