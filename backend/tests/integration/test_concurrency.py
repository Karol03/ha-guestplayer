from concurrent.futures import ThreadPoolExecutor

from app.core import connect
from app.guest_app import app
from fastapi.testclient import TestClient


def test_concurrent_redemptions_never_exceed_usage_limit(make_invitation) -> None:
    invitation_id, token = make_invitation(usage_limit=1)
    with TestClient(app, base_url="https://testserver") as client:
        def redeem(_):
            return client.post("/invitation", json={"token": token},
                               headers={"Origin": "https://testserver"}).status_code

        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(redeem, range(8)))
    assert statuses.count(204) == 1
    with connect() as db:
        assert db.execute("SELECT usage_count FROM invitations WHERE id=?", (invitation_id,)).fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM devices WHERE invitation_id=?", (invitation_id,)).fetchone()[0] == 1
