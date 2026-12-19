"""Widen invitation allowances and assign unique markers to retained tokens."""

revision = "0015"
down_revision = "0014"
rebuilds_foreign_key_parent = True


def preflight(connection) -> None:
    if "token_hash" not in {row[1] for row in connection.execute("PRAGMA table_info(devices)")}:
        return
    count = connection.execute("SELECT COUNT(token_hash) FROM devices").fetchone()[0]
    if count > 512:
        raise RuntimeError(
            f"Cannot upgrade with {count} retained access tokens (maximum 512). "
            "Return to the previous GuestPlayer release and use invitation removal or cleanup "
            "to reduce the retained token count, then retry. No records were removed."
        )


def upgrade(connection) -> None:
    preflight(connection)
    connection.execute("""
        CREATE TABLE invitations_new (
          id TEXT PRIMARY KEY,
          token TEXT NOT NULL UNIQUE,
          start_at TEXT NOT NULL,
          end_at TEXT NOT NULL,
          usage_count INTEGER NOT NULL DEFAULT 0 CHECK (usage_count >= 0),
          usage_limit INTEGER NOT NULL CHECK (usage_limit BETWEEN 1 AND 32),
          active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
          deactivated_at TEXT,
          created_at TEXT NOT NULL,
          source TEXT NOT NULL DEFAULT 'unknown' CHECK (source IN ('addon', 'dashboard', 'unknown'))
        )
    """)
    connection.execute("""
        INSERT INTO invitations_new (id, token, start_at, end_at, usage_count, usage_limit,
                                     active, deactivated_at, created_at, source)
        SELECT id, token, start_at, end_at, usage_count, usage_limit, active,
               deactivated_at, created_at, source FROM invitations
    """)
    connection.execute("DROP TABLE invitations")
    connection.execute("ALTER TABLE invitations_new RENAME TO invitations")
    connection.execute("CREATE INDEX idx_invitations_active ON invitations(active)")
    connection.execute(
        "ALTER TABLE devices ADD COLUMN marker_slot INTEGER "
        "CHECK (marker_slot IS NULL OR (typeof(marker_slot) = 'integer' AND marker_slot BETWEEN 0 AND 511))"
    )
    devices = connection.execute(
        "SELECT id FROM devices WHERE token_hash IS NOT NULL ORDER BY created_at, id"
    ).fetchall()
    connection.executemany("UPDATE devices SET marker_slot=? WHERE id=?",
                           [(slot, row[0]) for slot, row in enumerate(devices)])
    connection.execute("CREATE UNIQUE INDEX idx_devices_marker_slot ON devices(marker_slot)")
    for event, operation in (("insert", "INSERT"), ("update", "UPDATE OF token_hash, marker_slot")):
        connection.execute(f"""
            CREATE TRIGGER devices_marker_{event} BEFORE {operation} ON devices
            WHEN (NEW.token_hash IS NULL) != (NEW.marker_slot IS NULL)
            BEGIN SELECT RAISE(ABORT, 'access token and marker must be assigned together'); END
        """)
