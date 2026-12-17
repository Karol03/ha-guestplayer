"""Initial SQLite schema."""
revision = "0001"
down_revision = None


def upgrade(connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS collection (
          id TEXT PRIMARY KEY, kind TEXT NOT NULL, parent_id TEXT,
          title TEXT NOT NULL, searchable_text TEXT NOT NULL,
          duration_seconds INTEGER, source_reference TEXT NOT NULL,
          availability TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS playback (
          id INTEGER PRIMARY KEY CHECK (id = 1), track_id TEXT,
          status TEXT NOT NULL, position_seconds REAL NOT NULL,
          position_at TEXT NOT NULL, volume REAL NOT NULL, queue TEXT NOT NULL,
          revision INTEGER NOT NULL, error_code TEXT, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS source (
          id INTEGER PRIMARY KEY CHECK (id = 1), location TEXT NOT NULL,
          credentials_reference TEXT NOT NULL, enabled INTEGER NOT NULL,
          last_validated_at TEXT, validation_status TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS configuration (
          id INTEGER PRIMARY KEY CHECK (id = 1), allowed_admin_ids TEXT NOT NULL,
          public_player_enabled INTEGER NOT NULL, guestplayer_hostname TEXT NOT NULL,
          collection_refresh_interval INTEGER NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS refresh_state (
          id INTEGER PRIMARY KEY CHECK (id = 1), status TEXT NOT NULL,
          last_result TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT NOT NULL,
          severity TEXT NOT NULL, message TEXT NOT NULL, details TEXT, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS schema_version (
          id INTEGER PRIMARY KEY CHECK (id = 1), version INTEGER NOT NULL
        );
        INSERT OR IGNORE INTO playback
          (id, status, position_seconds, position_at, volume, queue, revision, updated_at)
          VALUES (1, 'stopped', 0, '1970-01-01T00:00:00+00:00', 1, '', 0, datetime('now'));
        INSERT OR IGNORE INTO configuration
          (id, allowed_admin_ids, public_player_enabled, guestplayer_hostname,
           collection_refresh_interval, updated_at)
          VALUES (1, '[]', 1, 'guestplayer.local', 3600, datetime('now'));
        INSERT OR IGNORE INTO refresh_state(id, status, last_result, updated_at)
          VALUES (1, 'idle', 'not_run', datetime('now'));
        """
    )


def downgrade(connection) -> None:
    connection.executescript(
        "DROP TABLE IF EXISTS events; DROP TABLE IF EXISTS refresh_state; "
        "DROP TABLE IF EXISTS configuration; DROP TABLE IF EXISTS source; "
        "DROP TABLE IF EXISTS playback; DROP TABLE IF EXISTS collection;"
    )
