"""Store an opt-in fast invitation preset with the admin configuration."""

revision = "0012"
down_revision = "0011"


def upgrade(connection) -> None:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(configuration)")}
    if "fast_invitation" not in columns:
        connection.execute(
            """ALTER TABLE configuration ADD COLUMN fast_invitation TEXT NOT NULL
            DEFAULT '{"enabled":false,"settings":null}'"""
        )
