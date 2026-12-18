import json

import pytest
from app import core
from app.admin_app import app
from fastapi.testclient import TestClient

HEADERS = {"X-HA-Verified-User": "admin", "X-HA-Verified-Source": "supervisor",
           "X-HA-Verified-Groups": "system-admin",
           "X-GuestPlayer-CSRF": "1", "Sec-Fetch-Site": "same-origin",
           "Origin": "https://ha.example:8123"}
CONFIG_URL = "/api/v1/admin/config"


@pytest.fixture
def admin_client(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    core.run_migrations()
    with TestClient(app) as client:
        yield client


def test_admin_configuration_round_trip(admin_client) -> None:
    saved = admin_client.put(CONFIG_URL, headers=HEADERS,
                             json={"public_player_enabled": False, "allowed_admin_ids": [" admin "]})
    assert saved.status_code == 200
    with core.connect() as db:
        raw = db.execute("SELECT allowed_admin_ids FROM configuration WHERE id=1").fetchone()[0]
    assert json.loads(raw) == ["admin"]
    config = admin_client.get(CONFIG_URL, headers=HEADERS).json()["configuration"]
    assert config == {
        "public_player_enabled": False, "allowed_admin_ids": ["admin"],
        "fast_invitation": {"enabled": False, "settings": None},
        "auto_cleaning": {"enabled": False, "delay_minutes": None, "dashboard_delay_minutes": None},
    }

    assert admin_client.put(CONFIG_URL, headers=HEADERS, json={"public_player_enabled": True}).status_code == 200
    assert admin_client.get(CONFIG_URL, headers=HEADERS).json()["configuration"] == {
        "public_player_enabled": True, "allowed_admin_ids": ["admin"],
        "fast_invitation": {"enabled": False, "settings": None},
        "auto_cleaning": {"enabled": False, "delay_minutes": None, "dashboard_delay_minutes": None},
    }

    assert admin_client.put(CONFIG_URL, headers=HEADERS, json={"allowed_admin_ids": []}).status_code == 200
    with core.connect() as db:
        assert json.loads(db.execute("SELECT allowed_admin_ids FROM configuration WHERE id=1").fetchone()[0]) == []


@pytest.mark.parametrize(("payload", "expected_admin_ids"), [
    ({"allowed_admin_ids": ["admin", "other"]}, ["admin", "other"]),
    ({"allowed_admin_ids": None}, ["admin"]),
    ({}, ["admin"]),
])
def test_partial_configuration_update_keeps_player_disabled(admin_client, payload, expected_admin_ids) -> None:
    saved = admin_client.put(CONFIG_URL, headers=HEADERS,
                             json={"public_player_enabled": False, "allowed_admin_ids": ["admin"]})
    assert saved.status_code == 200

    assert admin_client.put(CONFIG_URL, headers=HEADERS, json=payload).status_code == 200
    assert admin_client.get(CONFIG_URL, headers=HEADERS).json()["configuration"] == {
        "public_player_enabled": False, "allowed_admin_ids": expected_admin_ids,
        "fast_invitation": {"enabled": False, "settings": None},
        "auto_cleaning": {"enabled": False, "delay_minutes": None, "dashboard_delay_minutes": None},
    }


@pytest.mark.parametrize("invalid", [" ", "admin,other", 17])
def test_invalid_administrator_ids_do_not_change_configuration(admin_client, invalid) -> None:
    assert admin_client.put(CONFIG_URL, headers=HEADERS, json={"allowed_admin_ids": ["admin"]}).status_code == 200
    response = admin_client.put(CONFIG_URL, headers=HEADERS, json={
        "public_player_enabled": False, "allowed_admin_ids": ["admin", invalid],
    })
    assert response.status_code == 422
    assert admin_client.get(CONFIG_URL, headers=HEADERS).json()["configuration"] == {
        "public_player_enabled": True, "allowed_admin_ids": ["admin"],
        "fast_invitation": {"enabled": False, "settings": None},
        "auto_cleaning": {"enabled": False, "delay_minutes": None, "dashboard_delay_minutes": None},
    }
