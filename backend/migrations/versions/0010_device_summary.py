"""Store normalized details for newly invited devices."""

revision = "0010"
down_revision = "0009"


def upgrade(connection) -> None:
    if not connection.in_transaction:
        connection.execute("BEGIN")
    connection.execute("ALTER TABLE devices ADD COLUMN device_summary TEXT")
