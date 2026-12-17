"""Add indexes used by collection search and event pagination."""
revision = "0002"
down_revision = "0001"

def upgrade(connection) -> None:
    connection.executescript(
        "CREATE INDEX IF NOT EXISTS idx_collection_search ON collection(searchable_text);"
        "CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at);"
    )

def downgrade(connection) -> None:
    connection.executescript("DROP INDEX IF EXISTS idx_collection_search; DROP INDEX IF EXISTS idx_events_created;")
