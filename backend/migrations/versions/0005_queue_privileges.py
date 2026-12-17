"""Ensure invitation_privileges accepts the queue privileges."""

revision = "0005"
down_revision = "0004"

NEW_PRIVILEGES = ("queuing", "queue_visibility", "queue_operations")


def upgrade(connection) -> None:
    row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='invitation_privileges'"
    ).fetchone()
    if row is None or "CHECK" not in (row[0] or "").upper():
        return
    if all(name in row[0] for name in NEW_PRIVILEGES):
        return
    connection.executescript(
        """
        ALTER TABLE invitation_privileges RENAME TO invitation_privileges_old;
        CREATE TABLE invitation_privileges (
          invitation_id TEXT NOT NULL REFERENCES invitations(id) ON DELETE CASCADE,
          privilege TEXT NOT NULL CHECK (
            privilege IN (
              'stop', 'forward', 'volume', 'queuing',
              'queue_visibility', 'queue_operations'
            )
          ),
          PRIMARY KEY (invitation_id, privilege)
        );
        INSERT INTO invitation_privileges SELECT invitation_id, privilege FROM invitation_privileges_old;
        DROP TABLE invitation_privileges_old;
        CREATE INDEX IF NOT EXISTS idx_invitation_privileges_invitation
          ON invitation_privileges(invitation_id);
        """
    )


def downgrade(connection) -> None:
    pass
