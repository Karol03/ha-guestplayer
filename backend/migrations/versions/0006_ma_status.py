"""Music Assistant connection status shared from the guest app to the admin app."""

revision = "0006"
down_revision = "0005"


def upgrade(connection) -> None:
    connection.execute(
        "CREATE TABLE IF NOT EXISTS ma_status ("
        "id INTEGER PRIMARY KEY CHECK (id = 1), status TEXT NOT NULL, "
        "last_synced_at TEXT, updated_at TEXT NOT NULL)"
    )
