"""Add per-device access token storage."""

revision = "0004"
down_revision = "0003"


def upgrade(connection) -> None:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(devices)")}
    for column in ("token_hash", "token_issued_at", "last_seen_at"):
        if column not in columns:
            connection.execute(f"ALTER TABLE devices ADD COLUMN {column} TEXT")
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_devices_token_hash ON devices(token_hash)"
    )


def downgrade(connection) -> None:
    connection.execute("DROP INDEX IF EXISTS idx_devices_token_hash")
