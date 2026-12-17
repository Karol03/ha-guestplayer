"""Add administrator device and invitation management tables."""

revision = "0003"
down_revision = "0002"


def upgrade(connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS invitations (
          id TEXT PRIMARY KEY,
          token TEXT NOT NULL UNIQUE,
          start_at TEXT NOT NULL,
          end_at TEXT NOT NULL,
          usage_count INTEGER NOT NULL DEFAULT 0 CHECK (usage_count >= 0),
          usage_limit INTEGER NOT NULL CHECK (usage_limit BETWEEN 1 AND 16),
          active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
          deactivated_at TEXT,
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS devices (
          id TEXT PRIMARY KEY,
          name TEXT NOT NULL,
          key TEXT NOT NULL UNIQUE,
          invitation_id TEXT REFERENCES invitations(id),
          active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
          created_at TEXT NOT NULL,
          deactivated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS invitation_privileges (
          invitation_id TEXT NOT NULL REFERENCES invitations(id) ON DELETE CASCADE,
          privilege TEXT NOT NULL CHECK (
            privilege IN (
              'stop', 'forward', 'volume', 'queuing',
              'queue_visibility', 'queue_operations'
            )
          ),
          PRIMARY KEY (invitation_id, privilege)
        );
        CREATE INDEX IF NOT EXISTS idx_devices_invitation ON devices(invitation_id);
        CREATE INDEX IF NOT EXISTS idx_devices_active ON devices(active);
        CREATE INDEX IF NOT EXISTS idx_invitations_active ON invitations(active);
        CREATE INDEX IF NOT EXISTS idx_invitation_privileges_invitation
          ON invitation_privileges(invitation_id);
        """
    )


def downgrade(connection) -> None:
    connection.executescript(
        "DROP TABLE IF EXISTS invitation_privileges; "
        "DROP TABLE IF EXISTS devices; "
        "DROP TABLE IF EXISTS invitations;"
    )
