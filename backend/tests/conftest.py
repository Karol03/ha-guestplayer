import base64
import secrets
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from app import core
from app.auth.session import COOKIE_NAME
from app.services import music_assistant
from app.services.access_tokens import (
    generate_device_key,
    generate_token,
    hash_token,
    redemption_limiter,
)
from app.services.invitations import PRIVILEGES
from fake_music_assistant import FakeMusicAssistant


@pytest.fixture(autouse=True)
def no_action_cooldown(request, monkeypatch):
    """Most tests send actions back to back; tests marked action_cooldown keep the real pause."""
    if "action_cooldown" not in request.keywords:
        monkeypatch.setattr("app.services.ma_proxy.ACTION_COOLDOWN_SECONDS", 0.0)


@pytest.fixture(autouse=True)
def _migrated_database(monkeypatch, tmp_path):
    # In production start.sh migrates once before the applications start; tests do it here.
    monkeypatch.setenv("GUESTPLAYER_SCHEMA_WAIT_SECONDS", "1")
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "pytest-default.sqlite3")
    core.run_migrations()


@pytest.fixture(autouse=True)
def _reset_limiter():
    from app.services.ma_proxy import ma_proxy

    limiters = (redemption_limiter, ma_proxy.search_limiter, ma_proxy.action_limiter)
    for limiter in limiters:
        limiter.reset()
    yield
    for limiter in limiters:
        limiter.reset()


def create_invitation_row(db, privileges=(), usage_limit=1, start_offset=-60, end_offset=3600):
    now = datetime.now(UTC)
    invitation_id = str(uuid4())
    token = base64.b64encode(secrets.token_bytes(64)).decode("ascii")
    db.execute(
        "INSERT INTO invitations(id, token, start_at, end_at, usage_count, usage_limit, active, created_at) "
        "VALUES(?,?,?,?,0,?,1,?)",
        (invitation_id, hash_token(token), (now + timedelta(seconds=start_offset)).isoformat(),
         (now + timedelta(seconds=end_offset)).isoformat(), usage_limit, now.isoformat()),
    )
    db.executemany("INSERT INTO invitation_privileges VALUES(?,?)",
                   [(invitation_id, privilege) for privilege in privileges])
    return invitation_id, token


@pytest.fixture
def issue_access():
    """Create an invitation and device directly and return (cookie headers, device id, invitation id)."""

    def issue(privileges=(), **invitation_options):
        core.run_migrations()
        with core.connect() as db:
            invitation_id, _ = create_invitation_row(db, privileges, **invitation_options)
            token = generate_token()
            device_id = str(uuid4())
            now = datetime.now(UTC).isoformat()
            # Sequential slots keep expected markers predictable; redemption picks them at random.
            slot = db.execute("SELECT COALESCE(MAX(marker_slot), -1) + 1 FROM devices").fetchone()[0]
            db.execute(
                "INSERT INTO devices(id, name, key, invitation_id, active, created_at, token_hash, "
                "token_issued_at, marker_slot) VALUES(?,?,?,?,1,?,?,?,?)",
                (device_id, "Test browser", generate_device_key(), invitation_id, now,
                 hash_token(token), now, slot),
            )
        return {"Cookie": f"{COOKIE_NAME}={token}", "Origin": "http://testserver"}, device_id, invitation_id

    return issue


@pytest.fixture
def make_invitation():
    def make(privileges=(), **options):
        core.run_migrations()
        with core.connect() as db:
            return create_invitation_row(db, privileges, **options)

    return make


@pytest.fixture
def player_headers(issue_access):
    return issue_access(PRIVILEGES)[0]


def wait_until(predicate, timeout: float = 5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise AssertionError("condition not reached in time")


@pytest.fixture
def fake_ma(monkeypatch):
    server = FakeMusicAssistant()
    server.start()
    monkeypatch.setenv("GUESTPLAYER_MA_URL", server.url)
    monkeypatch.setenv("GUESTPLAYER_MA_TOKEN", FakeMusicAssistant.TOKEN)
    monkeypatch.setattr(music_assistant, "INITIAL_DELAY", 0.1)
    monkeypatch.setattr(music_assistant, "MAX_DELAY", 0.4)
    monkeypatch.setattr(music_assistant, "AUTH_FAILED_DELAY", 0.3)
    yield server
    server.stop()


def connected_state(client, headers):
    """Wait until the proxy reports a connected MA and return the state body."""
    return wait_until(lambda: (
        (state := client.get("/api/v1/player/state", headers=headers).json())["connection"]["status"]
        == "connected" and state["player"] and state) or None)
