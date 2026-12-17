import asyncio
import json
import threading
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from app import core
from app.auth.session import COOKIE_NAME
from app.services import music_assistant
from app.services.access_tokens import (
    generate_device_key,
    generate_token,
    hash_token,
    redemption_limiter,
)
from app.services.invitations import PRIVILEGES
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed


@pytest.fixture(autouse=True)
def _migrated_database(monkeypatch):
    # In production start.sh migrates once before the applications start; tests do it here.
    monkeypatch.setenv("GUESTPLAYER_SCHEMA_WAIT_SECONDS", "1")
    core.run_migrations()


@pytest.fixture(autouse=True)
def _reset_limiter():
    from app.services.ma_proxy import ma_proxy

    limiters = (redemption_limiter, ma_proxy.search_limiter, ma_proxy.action_limiter)
    for limiter in limiters:
        limiter.reset()
    yield
    for limiter in limiters:
        limiter.reset()


def create_invitation_row(db, privileges=(), usage_limit=1, start_offset=-60, end_offset=3600):
    now = datetime.now(UTC)
    invitation_id = str(uuid4())
    token = generate_token()
    db.execute(
        "INSERT INTO invitations(id, token, start_at, end_at, usage_count, usage_limit, active, created_at) "
        "VALUES(?,?,?,?,0,?,1,?)",
        (invitation_id, hash_token(token), (now + timedelta(seconds=start_offset)).isoformat(),
         (now + timedelta(seconds=end_offset)).isoformat(), usage_limit, now.isoformat()),
    )
    db.executemany("INSERT INTO invitation_privileges VALUES(?,?)",
                   [(invitation_id, privilege) for privilege in privileges])
    return invitation_id, token


@pytest.fixture
def issue_access():
    """Create an invitation and device directly and return (cookie headers, device id, invitation id)."""

    def issue(privileges=(), **invitation_options):
        core.run_migrations()
        with core.connect() as db:
            invitation_id, _ = create_invitation_row(db, privileges, **invitation_options)
            token = generate_token()
            device_id = str(uuid4())
            now = datetime.now(UTC).isoformat()
            db.execute(
                "INSERT INTO devices(id, name, key, invitation_id, active, created_at, token_hash, "
                "token_issued_at) VALUES(?,?,?,?,1,?,?,?)",
                (device_id, "Test browser", generate_device_key(), invitation_id, now,
                 hash_token(token), now),
            )
        return {"Cookie": f"{COOKIE_NAME}={token}", "Origin": "http://testserver"}, device_id, invitation_id

    return issue


@pytest.fixture
def make_invitation():
    def make(privileges=(), **options):
        core.run_migrations()
        with core.connect() as db:
            return create_invitation_row(db, privileges, **options)

    return make


@pytest.fixture
def player_headers(issue_access):
    return issue_access(PRIVILEGES)[0]


class FakeMusicAssistant:
    """In-process MA WebSocket server running on its own loop thread."""

    TOKEN = "fake-ma-token"

    def __init__(self) -> None:
        self.commands: list[tuple[str, dict]] = []
        self.fail_commands: set[str] = set()
        self.players = [{"player_id": "p1", "display_name": "Kitchen", "available": True,
                         "playback_state": "paused", "volume_level": 30, "volume_muted": False}]
        self.queue = {"queue_id": "p1", "elapsed_time": 5, "current_item": {
            "name": "Song", "duration": 200,
            "media_item": {"artists": [{"name": "Artist"}], "album": {"name": "Album"}}}}
        self.items = [
            {"queue_item_id": "a", "name": "One", "duration": 100, "media_item": {"artists": [{"name": "X"}]}},
            {"queue_item_id": "b", "name": "Two", "duration": 120, "media_item": {"artists": [{"name": "Y"}]}},
        ]
        self.port = 0
        self._clients: set = set()
        self._loop = asyncio.new_event_loop()
        self._server = None
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def _call(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result(10)

    async def _handler(self, ws) -> None:
        self._clients.add(ws)
        try:
            await ws.send(json.dumps({"server_version": "2.7", "schema_version": 30}))
            async for raw in ws:
                message = json.loads(raw)
                await ws.send(json.dumps(self._reply(message)))
        except ConnectionClosed:
            pass
        finally:
            self._clients.discard(ws)

    def _reply(self, message: dict) -> dict:
        command, args, mid = message["command"], message.get("args", {}), message["message_id"]
        if command == "auth":
            if args.get("token") != self.TOKEN:
                return {"message_id": mid, "error_code": 20, "details": "invalid token"}
            return {"message_id": mid, "result": {"authenticated": True}}
        self.commands.append((command, args))
        if command in self.fail_commands:
            return {"message_id": mid, "error_code": 1, "details": "boom"}
        offset = args.get("offset", 0)
        limit = args.get("limit", 500)
        results = {
            "players/all": self.players,
            "player_queues/get": self.queue,
            "player_queues/items": self.items[offset:offset + limit],
            "music/search": {"tracks": [{"uri": "library://track/1", "name": "Found",
                                         "artists": [{"name": "Z"}]}],
                             "albums": [], "playlists": []},
        }
        return {"message_id": mid, "result": results.get(command)}

    def start(self) -> None:
        self._thread.start()
        self._call(self._serve())

    async def _serve(self) -> None:
        self._server = await serve(self._handler, "127.0.0.1", self.port)
        self.port = self._server.sockets[0].getsockname()[1]

    def push(self, event: str, data=None, object_id: str | None = None) -> None:
        async def send() -> None:
            payload = json.dumps({"event": event, "object_id": object_id, "data": data})
            for ws in list(self._clients):
                await ws.send(payload)

        self._call(send())

    def outage(self) -> None:
        async def down() -> None:
            self._server.close()
            for ws in list(self._clients):
                await ws.close()
            await self._server.wait_closed()

        self._call(down())

    def restart(self) -> None:
        self._call(self._serve())

    def stop(self) -> None:
        if self._server is not None:
            self.outage()
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(5)

    def commands_named(self, name: str) -> list[dict]:
        return [args for command, args in self.commands if command == name]


def wait_until(predicate, timeout: float = 5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise AssertionError("condition not reached in time")


@pytest.fixture
def fake_ma(monkeypatch):
    server = FakeMusicAssistant()
    server.start()
    monkeypatch.setenv("GUESTPLAYER_MA_URL", server.url)
    monkeypatch.setenv("GUESTPLAYER_MA_TOKEN", FakeMusicAssistant.TOKEN)
    monkeypatch.setattr(music_assistant, "INITIAL_DELAY", 0.1)
    monkeypatch.setattr(music_assistant, "MAX_DELAY", 0.4)
    monkeypatch.setattr(music_assistant, "AUTH_FAILED_DELAY", 0.3)
    yield server
    server.stop()


def connected_state(client, headers):
    """Wait until the proxy reports a connected MA and return the state body."""
    return wait_until(lambda: (
        (state := client.get("/api/v1/player/state", headers=headers).json())["connection"]["status"]
        == "connected" and state["player"] and state) or None)
