"""Store the opt-in invitation auto-cleaning preference."""

revision = "0013"
down_revision = "0012"


def upgrade(connection) -> None:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(configuration)")}
    if "auto_cleaning" not in columns:
        connection.execute(
            """ALTER TABLE configuration ADD COLUMN auto_cleaning TEXT NOT NULL
            DEFAULT '{"enabled":false,"delay_minutes":null}'"""
        )


def downgrade(connection) -> None:
    connection.execute("ALTER TABLE configuration DROP COLUMN auto_cleaning")
