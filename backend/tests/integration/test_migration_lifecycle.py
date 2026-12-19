import json
from pathlib import Path

import pytest
from app import core
from conftest import create_invitation_row


def test_fresh_database_applies_numbered_migrations_and_restart(tmp_path: Path, monkeypatch) -> None:
    database = tmp_path / "guestplayer.sqlite3"
    monkeypatch.setattr(core, "DB_PATH", database)

    core.run_migrations()
    with core.connect() as db:
        assert db.execute("SELECT version FROM schema_version WHERE id=1").fetchone()[0] == len(core.MIGRATIONS)
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert not tables & {"collection", "playback", "source", "refresh_state"}
        columns = {row[1] for row in db.execute("PRAGMA table_info(configuration)")}
        assert "guestplayer_hostname" not in columns and "public_player_enabled" in columns
        assert "device_summary" in {row[1] for row in db.execute("PRAGMA table_info(devices)")}
        assert db.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_devices_token_hash'"
        ).fetchone()[0] == "idx_devices_token_hash"

    core.run_migrations()
    with core.connect() as db:
        assert db.execute("SELECT version FROM schema_version WHERE id=1").fetchone()[0] == len(core.MIGRATIONS)


def test_fast_invitation_upgrade_defaults_disabled_and_retains_saved_settings(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    with monkeypatch.context() as legacy:
        legacy.setattr(core, "MIGRATIONS", core.MIGRATIONS[:11])
        core.run_migrations()
    core.run_migrations()
    preset = {"enabled": True, "settings": {"lifetime_minutes": 15, "usage_limit": 1, "privileges": ["volume"]}}
    with core.connect() as db:
        assert json.loads(db.execute("SELECT fast_invitation FROM configuration WHERE id=1").fetchone()[0]) == {
            "enabled": False, "settings": None,
        }
        db.execute("UPDATE configuration SET fast_invitation=? WHERE id=1", (json.dumps(preset),))
    core.run_migrations()
    with core.connect() as db:
        assert json.loads(db.execute("SELECT fast_invitation FROM configuration WHERE id=1").fetchone()[0]) == preset


@pytest.mark.parametrize("upgrade", [False, True])
def test_auto_cleaning_migration_defaults_off(tmp_path, monkeypatch, upgrade) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    if upgrade:
        with monkeypatch.context() as legacy:
            legacy.setattr(core, "MIGRATIONS", core.MIGRATIONS[:12])
            core.run_migrations()
        with core.connect() as db:
            invitation_id, _ = create_invitation_row(db)
            db.execute("UPDATE configuration SET public_player_enabled=0 WHERE id=1")

    core.run_migrations()
    with core.connect() as db:
        config = db.execute("SELECT public_player_enabled, auto_cleaning FROM configuration WHERE id=1").fetchone()
        assert json.loads(config["auto_cleaning"]) == {
            "enabled": False, "delay_minutes": None, "dashboard_delay_minutes": None,
        }
        if upgrade:
            assert config["public_player_enabled"] == 0
            assert tuple(db.execute("SELECT id, source FROM invitations").fetchone()) == (invitation_id, "unknown")


@pytest.mark.parametrize("enabled", [False, True])
def test_dashboard_delay_upgrade_initializes_only_when_enabled(tmp_path, monkeypatch, enabled) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    previous = {"enabled": enabled, "delay_minutes": 15}
    with monkeypatch.context() as legacy:
        legacy.setattr(core, "MIGRATIONS", core.MIGRATIONS[:13])
        core.run_migrations()
        with core.connect() as db:
            db.execute("UPDATE configuration SET auto_cleaning=? WHERE id=1", (json.dumps(previous),))

    core.run_migrations()
    with core.connect() as db:
        assert json.loads(db.execute("SELECT auto_cleaning FROM configuration").fetchone()[0]) == {
            **previous, "dashboard_delay_minutes": 15 if enabled else None,
        }
        db.execute("UPDATE configuration SET auto_cleaning=json_set(auto_cleaning,'$.dashboard_delay_minutes',5)")

    core.run_migrations()
    with core.connect() as db:
        assert json.loads(db.execute("SELECT auto_cleaning FROM configuration").fetchone()[0]) == {
            **previous, "dashboard_delay_minutes": 5,
        }


def test_migration_0004_keeps_legacy_devices_without_token(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    with monkeypatch.context() as legacy:
        legacy.setattr(core, "MIGRATIONS", core.MIGRATIONS[:3])
        core.run_migrations()
        with core.connect() as db:
            db.execute("INSERT INTO devices(id,name,key,active,created_at) VALUES('d','Old','k',1,'now')")

    core.run_migrations()
    with core.connect() as db:
        row = db.execute("SELECT name, token_hash FROM devices WHERE id='d'").fetchone()
        assert (row["name"], row["token_hash"]) == ("Old", None)


@pytest.mark.parametrize("overflow", [False, True])
def test_marker_upgrade_preserves_legacy_data(tmp_path, monkeypatch, overflow) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    with monkeypatch.context() as legacy:
        legacy.setattr(core, "MIGRATIONS", core.MIGRATIONS[:14])
        core.run_migrations()
    with core.connect() as db:
        db.execute("PRAGMA foreign_keys=OFF")
        invitation, _ = create_invitation_row(db, ["volume"])
        rows = [("a", invitation, 1, "token-a"), ("b", "missing", 0, "token-b"), ("c", None, 0, None)]
        if overflow:
            rows.extend((f"x{i}", None, 0, f"token-{i}") for i in range(511))
        db.executemany(
            "INSERT INTO devices(id,name,key,created_at,invitation_id,active,token_hash) "
            "VALUES(?1,?1,?1,'now',?2,?3,?4)", rows,
        )
    if overflow:
        with pytest.raises(RuntimeError, match=r"513.*512"):
            core.run_migrations()
        with core.connect() as db:
            assert db.execute("SELECT COUNT(*) FROM devices").fetchone()[0] == 514
            assert "marker_slot" not in {row[1] for row in db.execute("PRAGMA table_info(devices)")}
        assert core.schema_version() == 14
        return
    core.run_migrations()
    with core.connect() as db:
        assert [tuple(row) for row in db.execute(
            "SELECT id, invitation_id, active, token_hash, marker_slot FROM devices ORDER BY id"
        )] == [("a", invitation, 1, "token-a", 0), ("b", "missing", 0, "token-b", 1), ("c", None, 0, None, None)]
        assert [row["table"] for row in db.execute("PRAGMA foreign_key_check")] == ["devices"]
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert db.execute("SELECT privilege FROM invitation_privileges WHERE invitation_id=?", (invitation,)).fetchone()[0] == "volume"
        db.execute("UPDATE invitations SET usage_limit=32 WHERE id=?", (invitation,))


def test_migration_0005_widens_a_legacy_privilege_check(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    monkeypatch.setattr(core, "MIGRATIONS", core.MIGRATIONS[:5])
    core.run_migrations()
    with core.connect() as db:
        db.executescript(
            "DROP TABLE invitation_privileges; "
            "CREATE TABLE invitation_privileges (invitation_id TEXT NOT NULL, "
            "privilege TEXT NOT NULL CHECK (privilege IN ('stop','forward','volume')), "
            "PRIMARY KEY (invitation_id, privilege));"
            "INSERT INTO invitations(id,token,start_at,end_at,usage_limit,created_at) "
            "VALUES('i','t','2020-01-01','2030-01-01',1,'now');"
            "INSERT INTO invitation_privileges VALUES('i','stop'); "
            "UPDATE schema_version SET version=4;"
        )

    core.run_migrations()
    with core.connect() as db:
        db.execute("INSERT INTO invitation_privileges VALUES('i','queue_operations')")
        rows = db.execute("SELECT privilege FROM invitation_privileges ORDER BY privilege").fetchall()
        assert [r[0] for r in rows] == ["queue_operations", "stop"]


def test_migration_0007_hashes_stored_invitation_tokens(tmp_path: Path, monkeypatch) -> None:
    import hashlib

    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    monkeypatch.setattr(core, "MIGRATIONS", core.MIGRATIONS[:7])
    core.run_migrations()
    with core.connect() as db:
        db.execute("INSERT INTO invitations(id,token,start_at,end_at,usage_limit,created_at) "
                   "VALUES('i','raw-token','2026-01-01','2027-01-01',1,'now')")
        db.execute("UPDATE schema_version SET version=6")
    core.run_migrations()
    with core.connect() as db:
        stored = db.execute("SELECT token FROM invitations WHERE id='i'").fetchone()[0]
    assert stored == hashlib.sha256(b"raw-token").hexdigest()


def test_migration_0009_updates_existing_invitations_and_devices(tmp_path: Path, monkeypatch) -> None:
    from app.auth.session import identify
    from app.services.access_tokens import generate_token, hash_token
    from conftest import create_invitation_row

    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    token = generate_token()
    with monkeypatch.context() as legacy:
        legacy.setattr(core, "MIGRATIONS", core.MIGRATIONS[:8])
        core.run_migrations()
        with core.connect() as db:
            invitation_id, _ = create_invitation_row(db, ["stop", "forward", "queuing", "queue_operations"])
            read_only, _ = create_invitation_row(db, ["volume", "queue_visibility"])
            db.execute(
                "INSERT INTO devices(id,name,key,invitation_id,active,created_at,token_hash) "
                "VALUES('d','Guest','key',?,1,'now',?)", (invitation_id, hash_token(token))
            )

    core.run_migrations()
    with core.connect() as db:
        assert {row[0] for row in db.execute(
            "SELECT privilege FROM invitation_privileges WHERE invitation_id=?", (read_only,)
        )} == {"volume", "queue_visibility"}
    device = identify(token)
    assert device is not None
    assert set(device["privileges"]) == {
        "playback_control", "track_navigation", "seek", "search", "queue_add", "queue_edit", "queue_clear",
    }


def test_migration_0010_preserves_existing_invited_device(tmp_path: Path, monkeypatch) -> None:
    from app.auth.session import identify
    from app.services.access_tokens import generate_token, hash_token
    from conftest import create_invitation_row

    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    stamp = "2026-12-17T09:05:00+00:00"
    token = generate_token()
    with monkeypatch.context() as legacy:
        legacy.setattr(core, "MIGRATIONS", core.MIGRATIONS[:9])
        core.run_migrations()
        with core.connect() as db:
            invitation_id, _ = create_invitation_row(db, ["volume"])
            db.execute(
                "INSERT INTO devices(id,name,key,invitation_id,active,created_at,token_hash) "
                "VALUES('d','Guest','key',?,1,?,?)",
                (invitation_id, stamp, hash_token(token)),
            )

    core.run_migrations()
    with core.connect() as db:
        row = db.execute(
            "SELECT name, key, invitation_id, created_at, device_summary FROM devices WHERE id='d'"
        ).fetchone()
        assert tuple(row) == ("Guest", "key", invitation_id, stamp, None)
    device = identify(token)
    assert device is not None and device["device_id"] == "d"


@pytest.mark.parametrize(("legacy_value", "ids"), [
    ("admin", ["admin"]),
    ("admin, second-id", ["admin", "second-id"]),
    ('["admin"]', ["admin"]),
    ("[]", []),
    ("", None),
    ("admin,", None),
    ("{}", None),
    ("123", None),
])
def test_migration_0011_only_converts_unambiguous_legacy_admin_ids(tmp_path, monkeypatch, legacy_value, ids) -> None:
    monkeypatch.setattr(core, "DB_PATH", tmp_path / "guestplayer.sqlite3")
    with monkeypatch.context() as legacy:
        legacy.setattr(core, "MIGRATIONS", core.MIGRATIONS[:10])
        core.run_migrations()
        with core.connect() as db:
            db.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1", (legacy_value,))

    core.run_migrations()
    with core.connect() as db:
        raw = db.execute("SELECT allowed_admin_ids FROM configuration WHERE id=1").fetchone()[0]
    if ids is None:
        assert raw == legacy_value
    else:
        assert json.loads(raw) == ids
