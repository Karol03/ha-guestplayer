"""Store invitation tokens as SHA-256 hashes, like device access tokens."""

import hashlib

revision = "0007"
down_revision = "0006"


def upgrade(connection) -> None:
    rows = connection.execute("SELECT id, token FROM invitations").fetchall()
    for row in rows:
        digest = hashlib.sha256(row[1].encode("utf-8")).hexdigest()
        connection.execute("UPDATE invitations SET token=? WHERE id=?", (digest, row[0]))
