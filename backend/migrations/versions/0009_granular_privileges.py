"""Migrate existing invitation grants to the granular privilege model."""

revision = "0009"
down_revision = "0008"


def upgrade(connection) -> None:
    if not connection.in_transaction:
        connection.execute("BEGIN")
    connection.execute("ALTER TABLE invitation_privileges RENAME TO invitation_privileges_old")
    connection.execute(
        """
        CREATE TABLE invitation_privileges (
          invitation_id TEXT NOT NULL REFERENCES invitations(id) ON DELETE CASCADE,
          privilege TEXT NOT NULL CHECK (
            privilege IN (
              'playback_control', 'track_navigation', 'seek', 'volume', 'search',
              'queue_add', 'queue_visibility', 'queue_edit', 'queue_clear'
            )
          ),
          PRIMARY KEY (invitation_id, privilege)
        )
        """
    )
    connection.execute(
        """
        WITH replacements(old, new) AS (VALUES
          ('stop', 'playback_control'),
          ('forward', 'track_navigation'), ('forward', 'seek'),
          ('volume', 'volume'),
          ('queuing', 'search'), ('queuing', 'queue_add'),
          ('queue_visibility', 'queue_visibility'),
          ('queue_operations', 'queue_edit'), ('queue_operations', 'queue_clear')
        )
        INSERT INTO invitation_privileges (invitation_id, privilege)
        SELECT invitation_id, new FROM invitation_privileges_old
        JOIN replacements ON privilege = old
        """
    )
    connection.execute("DROP TABLE invitation_privileges_old")
    connection.execute(
        "CREATE INDEX idx_invitation_privileges_invitation ON invitation_privileges(invitation_id)"
    )
