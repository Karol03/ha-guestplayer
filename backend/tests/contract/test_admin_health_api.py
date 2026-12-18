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


def test_delegated_panel_health_does_not_grant_maintenance(monkeypatch) -> None:
    monkeypatch.setenv("GUESTPLAYER_ADMIN_ONLY", "0")
    with connect() as db:
        db.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1", ('["admin"]',))
    with TestClient(app) as client:
        for group in ("system-users", "system-admin"):
            headers = {
                "X-HA-Verified-User": "member",
                "X-HA-Verified-Source": "supervisor",
                "X-HA-Verified-Groups": group,
                "X-GuestPlayer-CSRF": "1",
            }
            assert client.get("/api/v1/admin/health", headers=headers).status_code == 200
            assert client.get("/api/v1/admin/events", headers=headers).status_code == 403
            assert client.post("/api/v1/admin/backup", headers=headers).status_code == 403
