from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event

import pytest
from app import core
from app.core import connect
from app.guest_app import app
from app.services.access_tokens import redeem_invitation
from app.services.auto_cleaning import (
    AutoCleaningUpdate,
    clean_empty_invitations,
    save_auto_cleaning,
)
from app.services.device_summary import DeviceSummary
from app.services.fast_invitations import create_fast_invitation
from fastapi import HTTPException
from fastapi.testclient import TestClient


def test_concurrent_redemptions_never_exceed_usage_limit(make_invitation) -> None:
    invitation_id, token = make_invitation(usage_limit=1)
    with TestClient(app, base_url="https://testserver") as client:
        def redeem(_):
            request = client.build_request("POST", "/invitation", json={"token": token},
                                           headers={"Origin": "https://testserver"})
            request.headers.pop("cookie", None)
            return client.send(request).status_code

        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(redeem, range(8)))
    assert statuses.count(204) == 1
    with connect() as db:
        assert db.execute("SELECT usage_count FROM invitations WHERE id=?", (invitation_id,)).fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM devices WHERE invitation_id=?", (invitation_id,)).fetchone()[0] == 1


def test_marker_exhaustion_is_atomic_and_only_removal_releases_slot(make_invitation) -> None:
    invitation_id, token = make_invitation(usage_limit=3)
    with connect() as db:
        db.executemany(
            "INSERT INTO devices(id,name,key,active,created_at,token_hash,marker_slot) "
            "VALUES(?1,?1,?1,0,'now',?1,?2)", [(f"d{i}", i) for i in range(511)],
        )

    def redeem(_):
        with connect() as db:
            return redeem_invitation(db, token, DeviceSummary())

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sum(result is not None for result in pool.map(redeem, range(2))) == 1
    with connect() as db:
        assert db.execute("SELECT COUNT(DISTINCT marker_slot) FROM devices").fetchone()[0] == 512
        assert db.execute("SELECT usage_count FROM invitations WHERE id=?", (invitation_id,)).fetchone()[0] == 1
        db.execute("DELETE FROM devices WHERE id='d0'")
    assert redeem(None) is not None
    with connect() as db:
        assert db.execute("SELECT marker_slot FROM devices WHERE invitation_id=? AND marker_slot=0",
                          (invitation_id,)).fetchone()[0] == 0


def test_consecutive_tokens_get_distinct_colors_and_signs(make_invitation) -> None:
    _, token = make_invitation(usage_limit=16)
    with connect() as db:
        for _ in range(16):
            assert redeem_invitation(db, token, DeviceSummary()) is not None
        slots = [row[0] for row in db.execute("SELECT marker_slot FROM devices")]
    assert len({slot // 32 for slot in slots}) == 16
    assert len({slot % 32 for slot in slots}) == 16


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


@pytest.mark.parametrize("contender", ["join", "disable"])
@pytest.mark.parametrize("cleanup_first", [False, True])
def test_age_cleanup_serializes_with_join_and_disable(
    tmp_path, monkeypatch, make_invitation, contender, cleanup_first,
) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    invitation_id, token = make_invitation()
    current = datetime.now(UTC)
    with connect() as db:
        db.execute(
            """UPDATE configuration SET auto_cleaning=
            '{"enabled":true,"delay_minutes":5,"dashboard_delay_minutes":1}' WHERE id=1"""
        )
        db.execute("UPDATE invitations SET created_at=?, source='dashboard' WHERE id=?",
                   ((current - timedelta(minutes=2)).isoformat(), invitation_id))

    first_writing, second_started, release = Event(), Event(), Event()

    def run(operation: str, *, first: bool):
        def trace(sql: str) -> None:
            if first and sql == "COMMIT":
                first_writing.set()
                release.wait(timeout=5)
            elif not first and sql == "BEGIN IMMEDIATE":
                second_started.set()

        with connect() as db:
            db.set_trace_callback(trace)
            if operation == "cleanup":
                clean_empty_invitations(db, current)
            elif operation == "disable":
                save_auto_cleaning(db, AutoCleaningUpdate(enabled=False))
            else:
                return redeem_invitation(db, token, DeviceSummary(), current)

    first, second = ("cleanup", contender) if cleanup_first else (contender, "cleanup")
    with ThreadPoolExecutor(max_workers=2) as pool:
        first_result = pool.submit(run, first, first=True)
        try:
            assert first_writing.wait(timeout=3)
            second_result = pool.submit(run, second, first=False)
            assert second_started.wait(timeout=3)
        finally:
            release.set()
        results = {first: first_result.result(timeout=3), second: second_result.result(timeout=3)}

    if contender == "join":
        assert (results["join"] is not None) is not cleanup_first
    with connect() as db:
        remains = db.execute("SELECT 1 FROM invitations WHERE id=?", (invitation_id,)).fetchone()
        assert (remains is not None) is not cleanup_first
