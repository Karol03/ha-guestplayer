from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from app import core
from app.core import connect
from app.guest_app import app
from app.services.fast_invitations import create_fast_invitation
from fastapi import HTTPException
from fastapi.testclient import TestClient


def test_concurrent_redemptions_never_exceed_usage_limit(make_invitation) -> None:
    invitation_id, token = make_invitation(usage_limit=1)
    with TestClient(app, base_url="https://testserver") as client:
        def redeem(_):
            return client.post("/invitation", json={"token": token},
                               headers={"Origin": "https://testserver"}).status_code

        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(redeem, range(8)))
    assert statuses.count(204) == 1
    with connect() as db:
        assert db.execute("SELECT usage_count FROM invitations WHERE id=?", (invitation_id,)).fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM devices WHERE invitation_id=?", (invitation_id,)).fetchone()[0] == 1


def test_fast_generation_observes_overlapping_preset_disable(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "fast-preset.sqlite3")
    core.run_migrations()
    generator_started = Event()

    def trace(statement: str) -> None:
        if statement.startswith(("BEGIN IMMEDIATE", "SELECT fast_invitation")):
            generator_started.set()

    def generate() -> None:
        with connect() as db:
            db.set_trace_callback(trace)
            create_fast_invitation(db)

    with connect() as db:
        db.execute(
            "UPDATE configuration SET fast_invitation=? WHERE id=1",
            ('{"enabled":true,"settings":{"lifetime_minutes":15,"usage_limit":1,"privileges":["volume"]}}',),
        )
    with ThreadPoolExecutor(max_workers=1) as pool, connect() as writer:
        writer.execute(
            "UPDATE configuration SET fast_invitation=json_set(fast_invitation,'$.enabled',json('false')) WHERE id=1",
        )
        future = pool.submit(generate)
        assert generator_started.wait(timeout=3)
        writer.commit()
        with pytest.raises(HTTPException) as failure:
            future.result(timeout=3)
        assert failure.value.status_code == 409
        assert writer.execute("SELECT COUNT(*) FROM invitations").fetchone()[0] == 0
