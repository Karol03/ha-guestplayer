"""Record invitation source and initialize the dashboard cleanup delay."""

revision = "0014"
down_revision = "0013"


def upgrade(connection) -> None:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(invitations)")}
    if "source" not in columns:
        connection.execute(
            "ALTER TABLE invitations ADD COLUMN source TEXT NOT NULL DEFAULT 'unknown' "
            "CHECK (source IN ('addon', 'dashboard', 'unknown'))"
        )
    connection.execute(
        """
        UPDATE configuration
        SET auto_cleaning = json_set(auto_cleaning, '$.dashboard_delay_minutes',
            CASE WHEN json_type(auto_cleaning, '$.enabled') = 'true'
                AND json_type(auto_cleaning, '$.delay_minutes') = 'integer'
                AND json_extract(auto_cleaning, '$.delay_minutes') BETWEEN 1 AND 525600
            THEN json_extract(auto_cleaning, '$.delay_minutes') END)
        WHERE id=1 AND CASE WHEN json_valid(auto_cleaning)
            THEN json_type(auto_cleaning, '$.dashboard_delay_minutes') IS NULL END
        """
    )


def downgrade(connection) -> None:
    connection.execute("ALTER TABLE invitations DROP COLUMN source")
    connection.execute(
        "UPDATE configuration SET auto_cleaning=json_remove(auto_cleaning,'$.dashboard_delay_minutes') "
        "WHERE id=1 AND json_valid(auto_cleaning)"
    )
