import asyncio
import logging

import pytest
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


def test_wrong_token_is_auth_failed_and_never_logged(fake_ma, caplog) -> None:
    caplog.set_level(logging.DEBUG)

    async def scenario(client):
        await until(lambda: client.status == STATUS_AUTH_FAILED)

    run_client(fake_ma, "wrong-token-value", scenario)
    app_logs = " ".join(r.getMessage() for r in caplog.records if r.name.startswith("guestplayer"))
    wire_logs = " ".join(r.getMessage() for r in caplog.records if r.name.endswith(".client"))
    assert "wrong-token-value" not in app_logs + wire_logs
