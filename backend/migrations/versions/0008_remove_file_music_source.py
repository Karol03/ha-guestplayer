"""Remove the file:// music source: playback now goes only through Music Assistant."""

revision = "0008"
down_revision = "0007"


def upgrade(connection) -> None:
    connection.executescript(
        """
        DROP INDEX IF EXISTS idx_collection_search;
        DROP TABLE IF EXISTS collection;
        DROP TABLE IF EXISTS playback;
        DROP TABLE IF EXISTS source;
        DROP TABLE IF EXISTS refresh_state;
        """
    )
    columns = {row[1] for row in connection.execute("PRAGMA table_info(configuration)")}
    for column in ("guestplayer_hostname", "collection_refresh_interval"):
        if column in columns:
            connection.execute(f"ALTER TABLE configuration DROP COLUMN {column}")
