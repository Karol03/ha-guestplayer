from pathlib import Path

from app.core import DB_PATH, connect, run_migrations
from app.db.backup import backup_database, restore_database


def test_sqlite_persistence_uses_wal_and_foreign_keys() -> None:
    run_migrations()
    with connect() as db:
        assert db.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_sqlite_backup_and_restore(tmp_path: Path) -> None:
    run_migrations()
    backup = tmp_path / "guestplayer.backup.sqlite3"
    restored = tmp_path / "guestplayer.restored.sqlite3"
    backup_database(DB_PATH, backup)
    restore_database(backup, restored)
    with restored.open("rb") as database:
        assert database.read(16) == b"SQLite format 3\x00"
