from app.admin_app import app as admin_app
from app.core import connect
from app.guest_app import app
from conftest import connected_state, wait_until
from fastapi.testclient import TestClient


def status(client, headers) -> str:
    return client.get("/api/v1/player/state", headers=headers).json()["connection"]["status"]


def test_outage_and_recovery_without_backend_restart(fake_ma, issue_access) -> None:
    headers = issue_access(["playback_control"])[0]
    with TestClient(app) as client:
        connected_state(client, headers)
        fake_ma.outage()
        wait_until(lambda: status(client, headers) == "unavailable")
        down = client.post("/api/v1/player/actions", headers=headers, json={"action": "pause"}).json()
        assert (down["applied"], down["status"]) == (False, "unavailable")
        assert client.get("/api/v1/player/state", headers=headers).json()["player"] is None

        fake_ma.restart()
        state = connected_state(client, headers)
        assert state["connection"]["last_synced_at"]
        assert client.post("/api/v1/player/actions", headers=headers, json={"action": "pause"}).json()["applied"]


def test_unconfigured_behaves_as_denied(monkeypatch, issue_access) -> None:
    monkeypatch.setenv("GUESTPLAYER_MA_URL", "")
    monkeypatch.setenv("GUESTPLAYER_MA_TOKEN", "")
    headers = issue_access(["playback_control", "queue_visibility", "search"])[0]
    with TestClient(app) as client:
        assert status(client, headers) == "unconfigured"
        body = client.post("/api/v1/player/actions", headers=headers, json={"action": "pause"}).json()
        assert body == {"applied": False, "status": "ok"}
        assert client.get("/api/v1/player/queue", headers=headers).json() == {"items": []}
    # The admin app never connects to Music Assistant; it shows the status the guest app stored.
    with connect() as db:
        db.execute("UPDATE configuration SET allowed_admin_ids='[]' WHERE id=1")
    with TestClient(admin_app) as admin:
        health = admin.get("/api/v1/admin/health", headers={
            "x-ha-verified-user": "x",
            "x-ha-verified-source": "supervisor",
            "x-ha-verified-groups": "system-admin",
        })
        assert health.status_code == 200
        assert health.json()["music_assistant"]["status"] == "unconfigured"


def test_wrong_token_reports_auth_failed(fake_ma, issue_access, monkeypatch) -> None:
    monkeypatch.setenv("GUESTPLAYER_MA_TOKEN", "bad-token")
    headers = issue_access(["playback_control"])[0]
    with TestClient(app) as client:
        wait_until(lambda: status(client, headers) == "auth_failed")
        assert "bad-token" not in client.get("/api/v1/player/state", headers=headers).text
