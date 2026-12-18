import pytest
from app.admin_app import app
from fastapi.testclient import TestClient

ADMIN = {
    "X-HA-Verified-User": "admin",
    "X-HA-Verified-Source": "supervisor",
    "X-HA-Verified-Groups": "system-admin",
}


def test_admin_is_denied_without_ingress_identity() -> None:
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/config").status_code == 401

def test_admin_requires_supervisor_source() -> None:
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/config", headers={"X-HA-Verified-User": "admin"}).status_code == 401


@pytest.mark.parametrize(("header", "value", "status"), [
    ("X-HA-Verified-User", None, 401),
    ("X-HA-Verified-User", "", 401),
    ("X-HA-Verified-User", " ", 401),
    ("X-HA-Verified-Groups", None, 403),
    ("X-HA-Verified-Groups", "", 403),
    ("X-HA-Verified-Groups", " , ", 403),
    ("X-HA-Verified-Groups", "system-users", 403),
])
def test_admin_requires_verified_id_and_admin_group(header, value, status) -> None:
    headers = ADMIN.copy()
    if value is None:
        del headers[header]
    else:
        headers[header] = value
    with TestClient(app) as client:
        assert client.get("/api/v1/admin/config", headers=headers).status_code == status


@pytest.mark.parametrize(("method", "path"), [
    ("PUT", "/config"),
    ("POST", "/backup"),
    ("POST", "/invitations"),
    ("POST", "/invitations/invitation-id/deactivate"),
    ("DELETE", "/invitations/invitation-id"),
    ("POST", "/devices/device-id/deactivate"),
])
def test_admin_mutations_require_csrf_header(method, path) -> None:
    with TestClient(app) as client:
        response = client.request(method, f"/api/v1/admin{path}", headers=ADMIN, json={})
    assert response.status_code == 403
    assert response.json()["error"]["message"] == "CSRF check failed"


def test_ingress_rejects_cross_origin_fetch_metadata_and_has_no_csrf_preflight() -> None:
    with TestClient(app) as client:
        response = client.put("/api/v1/admin/config", json={}, headers={
            **ADMIN,
            "X-GuestPlayer-CSRF": "1", "Sec-Fetch-Site": "same-site",
        })
        assert response.status_code == 403
        preflight = client.options("/api/v1/admin/config", headers={
            "Origin": "https://other.example", "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "X-GuestPlayer-CSRF",
        })
        assert "access-control-allow-origin" not in preflight.headers
