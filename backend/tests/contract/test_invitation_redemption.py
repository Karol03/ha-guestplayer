import json
from unittest.mock import Mock

import pytest
from app import admin_app, core, guest_app
from app.api.v1 import invitation
from app.services.access_tokens import FailureLimiter, redemption_limiter
from fastapi.testclient import TestClient


def _redeem(client, token, headers=None):
    return client.post("/invitation", json={"token": token},
                       headers={"Origin": str(client.base_url).rstrip("/"), **(headers or {})})


def test_fast_invitations_obey_normal_redemption_rules(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "fast-preset.sqlite3")
    core.run_migrations()
    monkeypatch.setenv("GUESTPLAYER_PUBLIC_URL", "https://music.example")
    admin_headers = {
        "X-HA-Verified-User": "admin", "X-HA-Verified-Source": "supervisor",
        "X-HA-Verified-Groups": "system-admin", "X-GuestPlayer-CSRF": "1",
        "X-GuestPlayer-Expected-User": "admin",
    }
    with TestClient(admin_app.app, headers=admin_headers) as admin:
        assert admin.put("/api/v1/admin/config", json={
            "fast_invitation": {
                "enabled": True, "settings": {"lifetime_minutes": 5, "usage_limit": 1, "privileges": ["volume"]},
            },
        }).status_code == 200
        exhausted, revoked, expired = [
            admin.post("/api/v1/admin/invitations/fast", json={}).json() for _ in range(3)
        ]
        assert admin.post(
            f"/api/v1/admin/invitations/{revoked['invitation']['id']}/deactivate",
        ).status_code == 200
    with core.connect() as db:
        db.execute("UPDATE invitations SET end_at=? WHERE id=?",
                   ("2000-01-01T00:00:00+00:00", expired["invitation"]["id"]))
    with TestClient(guest_app.app, base_url="https://testserver") as guest:
        assert _redeem(guest, exhausted["token"]).status_code == 204
        guest.cookies.clear()
        for result in (exhausted, revoked, expired):
            assert _redeem(guest, result["token"]).status_code == 404
            assert not guest.cookies


def test_successful_redemption_sets_hardened_cookie_and_registers_device(make_invitation) -> None:
    invitation_id, token = make_invitation(["volume"])
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        response = _redeem(client, token, headers={"User-Agent": "TestAgent/1.0"})
        assert response.status_code == 204
        assert response.headers["cache-control"] == "no-store"
        cookie = response.headers["set-cookie"]
        for flag in ("HttpOnly", "Secure", "SameSite=lax", "Path=/", "Max-Age="):
            assert flag.lower() in cookie.lower()
        access = response.cookies["gp_access"]
        assert len(access) >= 86 and access not in response.text
    with core.connect() as db:
        device = db.execute(
            "SELECT name, token_hash FROM devices WHERE invitation_id=?", (invitation_id,)
        ).fetchone()
        assert device["name"] == "Unknown"
        assert device["token_hash"] and device["token_hash"] != access
        assert db.execute(
            "SELECT usage_count FROM invitations WHERE id=?", (invitation_id,)
        ).fetchone()[0] == 1


@pytest.mark.parametrize("model", ['"192.0.2.12"', '"Mozilla/5.0 (X11; Linux x86_64)"'])
def test_non_model_hint_is_not_stored_and_does_not_block_join(make_invitation, model) -> None:
    invitation_id, token = make_invitation(["volume"])
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        response = _redeem(client, token, headers={
            "Sec-CH-UA-Model": model,
            "Sec-CH-UA-Platform": '"Android"',
            "Sec-CH-UA": '"Google Chrome";v="131"',
        })
        assert response.status_code == 204
        assert client.get("/api/v1/session").status_code == 200
    with core.connect() as db:
        device = db.execute(
            "SELECT name, device_summary FROM devices WHERE invitation_id=?", (invitation_id,)
        ).fetchone()
        assert device["name"] == "Unknown"
        assert json.loads(device["device_summary"]) == {
            "model": None, "system": "Android", "system_version": None,
            "browser": "Chrome", "browser_version": "131",
        }


def test_all_invalid_cases_are_identical_404(make_invitation) -> None:
    cases = {
        "unknown": "does-not-exist",
        "not-started": make_invitation(start_offset=3600, end_offset=7200)[1],
        "expired": make_invitation(start_offset=-7200, end_offset=-3600)[1],
    }
    inactive_id, inactive = make_invitation()
    with core.connect() as db:
        db.execute("UPDATE invitations SET active=0 WHERE id=?", (inactive_id,))
    cases["inactive"] = inactive
    exhausted_id, exhausted = make_invitation(usage_limit=1)
    with core.connect() as db:
        db.execute("UPDATE invitations SET usage_count=1 WHERE id=?", (exhausted_id,))
    cases["exhausted"] = exhausted

    with core.connect() as db:
        before = db.execute("SELECT COUNT(*) FROM devices").fetchone()[0]
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        bodies = set()
        for token in cases.values():
            response = _redeem(client, token)
            assert response.status_code == 404
            assert "set-cookie" not in response.headers
            bodies.add(response.text)
        assert len(bodies) == 1
    with core.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM devices").fetchone()[0] == before


def test_full_marker_pool_rejects_new_device_without_affecting_existing_session(make_invitation) -> None:
    invitation_id, token = make_invitation(["volume"], usage_limit=2)
    _, expired = make_invitation(start_offset=-120, end_offset=-60)
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        first = _redeem(client, token)
        assert first.status_code == 204
        cookie = {"Cookie": f"gp_access={first.cookies['gp_access']}"}
        with core.connect() as db:
            taken = db.execute("SELECT marker_slot FROM devices WHERE invitation_id=?", (invitation_id,)).fetchone()[0]
            db.executemany(
                "INSERT INTO devices(id,name,key,active,created_at,token_hash,marker_slot) "
                "VALUES(?1,?1,?1,0,'now',?1,?2)",
                [(f"fixture-device-{slot}", slot) for slot in range(512) if slot != taken],
            )
        client.cookies.clear()
        denied = _redeem(client, token)
        generic = _redeem(client, expired)
        assert denied.status_code == generic.status_code == 404
        assert denied.text == generic.text
        assert "set-cookie" not in denied.headers

        assert client.get("/api/v1/session", headers=cookie).status_code == 200
        reopened = _redeem(client, token, headers=cookie)
        assert reopened.status_code == 204 and "set-cookie" not in reopened.headers

    with core.connect() as db:
        assert db.execute("SELECT usage_count FROM invitations WHERE id=?", (invitation_id,)).fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM devices WHERE invitation_id=?", (invitation_id,)).fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM devices").fetchone()[0] == 512


def test_malformed_tokens_skip_database_and_still_count_as_failures(make_invitation, monkeypatch) -> None:
    _, valid = make_invitation()
    connect = Mock()
    monkeypatch.setattr(invitation, "connect", connect)
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        for _ in range(redemption_limiter.max_failures):
            assert _redeem(client, "wrong").status_code == 404
        limited = _redeem(client, valid)
        assert limited.status_code == 404
        assert int(limited.headers["retry-after"]) >= 1
        assert "set-cookie" not in limited.headers
    connect.assert_not_called()


def test_reserved_budget_blocks_redemption_before_database(make_invitation, monkeypatch) -> None:
    _, valid = make_invitation()
    limiter = FailureLimiter(max_failures=1)
    connect = Mock()
    monkeypatch.setattr(invitation, "redemption_limiter", limiter)
    monkeypatch.setattr(invitation, "connect", connect)
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        with limiter.reserve("testclient"):
            blocked = _redeem(client, valid)
        assert blocked.status_code == 404
        assert int(blocked.headers["retry-after"]) >= 1
        assert "set-cookie" not in blocked.headers
    connect.assert_not_called()


def test_database_exception_releases_redemption_reservation(make_invitation, monkeypatch) -> None:
    _, valid = make_invitation()
    connect = Mock(side_effect=RuntimeError("database unavailable"))
    monkeypatch.setattr(invitation, "connect", connect)
    monkeypatch.setattr(invitation, "redemption_limiter", FailureLimiter(max_failures=1))
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        with pytest.raises(RuntimeError, match="database unavailable"):
            _redeem(client, valid)
        response = _redeem(client, "wrong")
        assert response.status_code == 404
        assert "retry-after" not in response.headers
    connect.assert_called_once()


def test_redeeming_again_with_valid_cookie_does_not_consume_use(make_invitation) -> None:
    invitation_id, token = make_invitation(usage_limit=2)
    other_id, other = make_invitation()
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        first = _redeem(client, token, headers={"Sec-CH-UA-Model": '"Pixel 8"'})
        cookie = {"Cookie": f"gp_access={first.cookies['gp_access']}"}
        with core.connect() as db:
            initial = db.execute(
                "SELECT created_at, device_summary FROM devices WHERE invitation_id=?", (invitation_id,)
            ).fetchone()
        again = _redeem(client, token, headers={**cookie, "Sec-CH-UA-Model": '"Other model"'})
        assert again.status_code == 204 and "set-cookie" not in again.headers
        different = _redeem(client, other, headers=cookie)
        assert different.status_code == 204 and "set-cookie" in different.headers
    with core.connect() as db:
        rows = db.execute(
            "SELECT name, created_at, device_summary FROM devices WHERE invitation_id=?", (invitation_id,)
        ).fetchall()
        assert [tuple(row) for row in rows] == [("Pixel 8", *initial)]
        assert db.execute("SELECT usage_count FROM invitations WHERE id=?", (invitation_id,)).fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM devices WHERE invitation_id=?", (other_id,)).fetchone()[0] == 1


@pytest.mark.parametrize("public_url", ["http://music.example", "https://music.example"])
def test_http_invitation_requests_are_rejected_without_consuming_a_use(
    make_invitation, monkeypatch, public_url
) -> None:
    monkeypatch.setenv("GUESTPLAYER_PUBLIC_URL", public_url)
    invitation_id, token = make_invitation(usage_limit=1)
    with TestClient(guest_app.app, base_url="http://testserver") as client:
        headers = {"X-Forwarded-Proto": "https"}
        for response in (
            client.get("/invitation", headers=headers),
            client.get("/invitation", params={"token": token}, headers=headers),
            _redeem(client, token, headers=headers),
        ):
            assert response.status_code == 404
            assert "set-cookie" not in response.headers
    with core.connect() as db:
        assert db.execute("SELECT usage_count FROM invitations WHERE id=?", (invitation_id,)).fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM devices WHERE invitation_id=?", (invitation_id,)).fetchone()[0] == 0


def test_invitation_token_is_stored_only_as_hash(make_invitation) -> None:
    invitation_id, token = make_invitation()
    with core.connect() as db:
        stored = db.execute("SELECT token FROM invitations WHERE id=?", (invitation_id,)).fetchone()[0]
    assert stored != token and len(stored) == 64


def test_disabled_public_player_refuses_tokens_and_redemption(issue_access, make_invitation) -> None:
    headers = issue_access()[0]
    _, token = make_invitation()
    with core.connect() as db:
        db.execute("UPDATE configuration SET public_player_enabled=0 WHERE id=1")
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        assert client.get("/api/v1/session", headers=headers).status_code == 401
        assert _redeem(client, token).status_code == 404
    with core.connect() as db:
        db.execute("UPDATE configuration SET public_player_enabled=1 WHERE id=1")


def test_fragment_link_page_never_needs_the_token_in_the_url(make_invitation) -> None:
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        page = client.get("/invitation")
        assert page.status_code == 200
        assert "location.hash" in page.text
        assert page.headers["referrer-policy"] == "same-origin"
        policies = page.headers.get_list("content-security-policy")
        assert len(policies) == 1
        assert "script-src 'sha256-" in policies[0]
        assert "frame-ancestors 'none'" in policies[0]
        assert page.headers["cache-control"] == "no-store"
        assert set(page.headers["accept-ch"].split(", ")) == {
            "Sec-CH-UA-Model", "Sec-CH-UA-Platform-Version", "Sec-CH-UA-Full-Version-List",
        }
        assert "critical-ch" not in page.headers
        assert "set-cookie" not in page.headers


def test_fragment_link_redeems_by_post(make_invitation) -> None:
    invitation_id, token = make_invitation(["volume"])
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        redeemed = _redeem(client, token)
        assert redeemed.status_code == 204
        cookie = redeemed.headers["set-cookie"]
        for part in ("gp_access=", "HttpOnly", "Secure", "SameSite=lax"):
            assert part in cookie
        assert client.get("/api/v1/session").status_code == 200
        again = _redeem(client, token)
        assert again.status_code == 204  # same invitation on the same device: no second use
        assert _redeem(client, "does-not-exist").status_code == 404
    with core.connect() as db:
        assert db.execute("SELECT usage_count FROM invitations WHERE id=?",
                          (invitation_id,)).fetchone()[0] == 1


@pytest.mark.parametrize("headers", [{}, {"Origin": "https://evil.example"}, {"Origin": "null"}])
def test_fragment_redemption_requires_an_allowed_origin(make_invitation, headers) -> None:
    invitation_id, token = make_invitation()
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        response = client.post("/invitation", json={"token": token}, headers=headers)
        assert response.status_code == 404
        assert "set-cookie" not in response.headers
    with core.connect() as db:
        assert db.execute("SELECT usage_count FROM invitations WHERE id=?", (invitation_id,)).fetchone()[0] == 0


def test_query_token_is_rejected_without_redeeming(make_invitation) -> None:
    invitation_id, token = make_invitation()
    with TestClient(guest_app.app, base_url="https://testserver") as client:
        response = client.get("/invitation", params={"token": token}, follow_redirects=False)
        assert response.status_code == 404
        assert "set-cookie" not in response.headers
        assert "location" not in response.headers
        assert token not in response.text
    with core.connect() as db:
        assert db.execute("SELECT usage_count FROM invitations WHERE id=?", (invitation_id,)).fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM devices WHERE invitation_id=?", (invitation_id,)).fetchone()[0] == 0
