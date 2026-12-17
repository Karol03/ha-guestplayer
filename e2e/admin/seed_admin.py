import os
import sys
from datetime import UTC, datetime, timedelta
from uuid import uuid4

sys.path.insert(0, os.path.abspath("."))
sys.path.insert(0, os.path.abspath("backend"))

from app import core as main
from app.services.access_tokens import hash_token
from app.services.invitations import PRIVILEGES

main.run_migrations()
with main.connect() as db:
    db.execute("UPDATE configuration SET allowed_admin_ids=? WHERE id=1", ('["admin"]',))
    db.execute("DELETE FROM devices")
    db.execute("DELETE FROM invitation_privileges")
    db.execute("DELETE FROM invitations")

    now = datetime.now(UTC)
    invitations = [
        ("e2e-active", "e2e-active-token", now - timedelta(minutes=5), now + timedelta(hours=2), 0, 4, 1),
        ("e2e-expired", "e2e-expired-token", now - timedelta(hours=2), now - timedelta(hours=1), 0, 4, 1),
        ("e2e-exhausted", "e2e-exhausted-token", now - timedelta(minutes=5), now + timedelta(hours=2), 1, 1, 1),
        ("e2e-manual", "e2e-manual-token", now - timedelta(minutes=5), now + timedelta(hours=2), 0, 4, 0),
        ("e2e-delete", "e2e-delete-token", now - timedelta(minutes=5), now + timedelta(hours=2), 1, 4, 1),
    ]
    for invitation_id, token, start, end, usage_count, usage_limit, active in invitations:
        db.execute(
            "INSERT INTO invitations(id, token, start_at, end_at, usage_count, usage_limit, active, deactivated_at, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (invitation_id, hash_token(token), start.isoformat(), end.isoformat(), usage_count, usage_limit,
             active, None if active else now.isoformat(), now.isoformat()),
        )
    db.executemany(
        "INSERT INTO invitation_privileges(invitation_id, privilege) VALUES(?, ?)",
        [("e2e-active", "volume"), ("e2e-delete", "seek")],
    )
    privilege_sets = {
        "e2e-full": PRIVILEGES,
        "e2e-noqueuing": ("playback_control", "track_navigation", "volume", "queue_visibility"),
        "e2e-noqueuevis": ("playback_control", "track_navigation", "volume", "search", "queue_add"),
    }
    for invitation_id, privileges in privilege_sets.items():
        db.execute(
            "INSERT INTO invitations(id, token, start_at, end_at, usage_count, usage_limit, active, deactivated_at, created_at) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (invitation_id, hash_token(f"{invitation_id}-token"), (now - timedelta(minutes=5)).isoformat(),
             (now + timedelta(hours=2)).isoformat(), 0, 4, 1, None, now.isoformat()),
        )
        db.executemany("INSERT INTO invitation_privileges(invitation_id, privilege) VALUES(?, ?)",
                       [(invitation_id, privilege) for privilege in privileges])
    now_iso = now.isoformat()
    db.executemany(
        "INSERT INTO devices(id, name, key, invitation_id, active, created_at, deactivated_at, "
        "token_hash, token_issued_at) VALUES(?,?,?,?,?,?,?,?,?)",
        [
            (str(uuid4()), "E2E Active Device", "e2e-active-device-key", "e2e-active", 1, now_iso, None,
             hash_token("e2e-active-device-token"), now_iso),
            (str(uuid4()), "E2E Player Volume Device", "e2e-player-volume-device-key", "e2e-active", 1,
             now_iso, None, hash_token("e2e-player-volume-device-token"), now_iso),
            (str(uuid4()), "E2E Deletion Device", "e2e-delete-device-key", "e2e-delete", 1, now_iso, None,
             hash_token("e2e-delete-device-token"), now_iso),
            (str(uuid4()), "E2E Exhausted Device", "e2e-exhausted-device-key", "e2e-exhausted", 1, now_iso, None,
             hash_token("e2e-exhausted-device-token"), now_iso),
            *[(str(uuid4()), f"{invitation_id} device", f"{invitation_id}-device-key", invitation_id, 1, now_iso, None,
               hash_token(f"{invitation_id}-device-token"), now_iso) for invitation_id in privilege_sets],
            (str(uuid4()), "E2E Inactive Device", "e2e-inactive-device-key", "e2e-active", 0, now_iso, now_iso,
             hash_token("e2e-inactive-device-token"), now_iso),
        ],
    )
