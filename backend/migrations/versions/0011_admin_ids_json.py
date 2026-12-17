"""Convert unambiguous legacy administrator IDs to JSON."""

import json
import re

revision = "0011"
down_revision = "0010"


def upgrade(connection) -> None:
    row = connection.execute("SELECT allowed_admin_ids FROM configuration WHERE id=1").fetchone()
    if row is None or not isinstance(row[0], str):
        return
    raw = row[0]
    try:
        json.loads(raw)
    except json.JSONDecodeError:
        pass
    except (ValueError, RecursionError):
        return
    else:
        # Already JSON, or ambiguous as a legacy identifier (e.g. a number).
        return
    ids = [part.strip() for part in raw.split(",")]
    if all(re.fullmatch(r"[A-Za-z0-9_-]+", value) for value in ids):
        connection.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1", (json.dumps(ids),))
