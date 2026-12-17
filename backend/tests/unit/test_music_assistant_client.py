import asyncio
import logging

import pytest
from app.services.ma_proxy import MusicAssistantProxy
from app.services.music_assistant import (
    STATUS_AUTH_FAILED,
    STATUS_CONNECTED,
    MusicAssistantClient,
    MusicAssistantOptions,
    normalize_ws_url,
)
from conftest import FakeMusicAssistant


@pytest.mark.parametrize(("raw", "expected"), [
    ("http://ma.local:8095", "ws://ma.local:8095/ws"),
    ("https://ma.local/", "wss://ma.local/ws"),
    ("ws://ma.local:8095/ws", "ws://ma.local:8095/ws"),
    ("ftp://ma.local", None),
    ("not a url", None),
])
def test_url_normalization(raw, expected) -> None:
    assert normalize_ws_url(raw) == expected


def test_options_never_expose_the_token(monkeypatch) -> None:
    monkeypatch.setenv("GUESTPLAYER_MA_URL", "http://ma.local:8095")
    monkeypatch.setenv("GUESTPLAYER_MA_TOKEN", "super-secret")
    options = MusicAssistantOptions.from_env()
    assert options.configured
    assert "super-secret" not in repr(options)
    monkeypatch.setenv("GUESTPLAYER_MA_TOKEN", "")
    assert not MusicAssistantOptions.from_env().configured


def run_client(fake: FakeMusicAssistant, token: str, scenario):
    async def main():
        client = MusicAssistantClient(MusicAssistantOptions(f"ws://127.0.0.1:{fake.port}/ws", token))
        await client.start()
        try:
            return await scenario(client)
        finally:
            await client.stop()

    return asyncio.run(main())


async def until(predicate, timeout: float = 5.0) -> None:
    for _ in range(int(timeout / 0.05)):
        if predicate():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("condition not reached in time")


def test_handshake_authenticates_and_matches_responses(fake_ma) -> None:
    async def scenario(client):
        await until(lambda: client.status == STATUS_CONNECTED)
        return await client.request("players/all")

    assert run_client(fake_ma, FakeMusicAssistant.TOKEN, scenario)[0]["player_id"] == "p1"


def test_queue_time_event_publishes_playback_progress(fake_ma) -> None:
    async def scenario(client):
        proxy = MusicAssistantProxy()
        await proxy.start(client=client)
        snapshots = []
        proxy.subscribe(snapshots.append, lambda: {"privileges": []})
        await until(lambda: proxy.status == STATUS_CONNECTED)
        snapshots.clear()

        fake_ma.push("queue_time_updated", 6, "p1")
        await until(lambda: proxy.queue_state.get("elapsed_time") == 6)
        assert [snapshot["track"]["position_seconds"] for snapshot in snapshots] == [6]

    run_client(fake_ma, FakeMusicAssistant.TOKEN, scenario)


def test_event_overflow_preserves_replies_and_resyncs_on_same_connection(fake_ma, caplog) -> None:
    async def scenario(client):
        proxy = MusicAssistantProxy()
        await proxy.start(client=client)
        handle_event, handle_status = client.on_event, client.on_status
        handling = asyncio.Event()
        resume = asyncio.Event()
        statuses = []
        seen = []

        async def on_status(status):
            statuses.append(status)
            await handle_status(status)

        async def on_event(message):
            seen.append(message["object_id"])
            if message["object_id"] == "p1":
                handling.set()
                await resume.wait()
            await handle_event(message)

        client.on_status, client.on_event = on_status, on_event
        await until(lambda: proxy.queue_items)
        fake_ma.push("queue_time_updated", 1, "p1")
        await asyncio.wait_for(handling.wait(), 2)

        for index in range(257):
            fake_ma.push("queue_time_updated", index, f"queue-{index}")
        fake_ma.players[0]["volume_level"] = 50
        fake_ma.queue["elapsed_time"] = 100
        fake_ma.items = [{"queue_item_id": "new", "name": "New"}]
        fake_ma.fail_commands.add("player_queues/items")
        try:
            players = await client.request("players/all", timeout=2)
            assert players[0]["volume_level"] == 50
            assert proxy.player["volume_level"] == 30
        finally:
            resume.set()

        await until(lambda: any("event resync failed" in message for message in caplog.messages))
        assert proxy.player["volume_level"] == 30
        assert proxy.queue_items[0]["queue_item_id"] == "a"
        fake_ma.fail_commands.remove("player_queues/items")
        await until(lambda: proxy.player and proxy.player["volume_level"] == 50)
        assert proxy.queue_state["elapsed_time"] == 100
        assert proxy.queue_items == fake_ma.items
        fake_ma.push("queue_time_updated", 2, "fresh")
        await until(lambda: "fresh" in seen)
        assert seen == ["p1", "fresh"]
        assert statuses == [STATUS_CONNECTED]

    run_client(fake_ma, FakeMusicAssistant.TOKEN, scenario)


def test_repeated_queue_events_keep_latest_value_in_receive_order(fake_ma) -> None:
    async def scenario(client):
        handling = asyncio.Event()
        resume = asyncio.Event()
        seen = []

        async def on_event(message):
            if message["event"] == "queue_added":
                handling.set()
                await resume.wait()
            else:
                seen.append((message["event"], message["object_id"], message["data"]))

        client.on_event = on_event
        await until(lambda: client.status == STATUS_CONNECTED)
        fake_ma.push("queue_added", None, "p1")
        await asyncio.wait_for(handling.wait(), 2)
        for value in range(256):
            fake_ma.push("queue_time_updated", value, "p1")
        fake_ma.push("queue_time_updated", 8, "p2")
        fake_ma.push("queue_updated", {"queue_id": "p1", "elapsed_time": 300}, "p1")
        fake_ma.push("queue_time_updated", 301, "p1")
        fake_ma.push("player_removed", None, "end")
        try:
            await client.request("players/all", timeout=2)
        finally:
            resume.set()

        await until(lambda: any(object_id == "end" for _, object_id, _ in seen))
        assert seen == [
            ("queue_time_updated", "p2", 8),
            ("queue_updated", "p1", {"queue_id": "p1", "elapsed_time": 300}),
            ("queue_time_updated", "p1", 301),
            ("player_removed", "end", None),
        ]

    run_client(fake_ma, FakeMusicAssistant.TOKEN, scenario)


def test_wrong_token_is_auth_failed_and_never_logged(fake_ma, caplog) -> None:
    caplog.set_level(logging.DEBUG)

    async def scenario(client):
        await until(lambda: client.status == STATUS_AUTH_FAILED)

    run_client(fake_ma, "wrong-token-value", scenario)
    app_logs = " ".join(r.getMessage() for r in caplog.records if r.name.startswith("guestplayer"))
    wire_logs = " ".join(r.getMessage() for r in caplog.records if r.name.endswith(".client"))
    assert "wrong-token-value" not in app_logs + wire_logs
