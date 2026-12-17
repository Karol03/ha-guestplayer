import asyncio

from app.services import music_assistant
from app.services.music_assistant import (
    STATUS_AUTH_FAILED,
    STATUS_UNAVAILABLE,
    MusicAssistantClient,
    MusicAssistantOptions,
)


class RefusingConnector:
    def __call__(self, url):
        raise ConnectionRefusedError


def test_backoff_doubles_up_to_the_cap_with_bounded_jitter(monkeypatch) -> None:
    delays: list[float] = []
    real_sleep = asyncio.sleep

    async def fake_sleep(seconds: float) -> None:
        delays.append(seconds)
        if len(delays) >= 8:
            raise asyncio.CancelledError
        await real_sleep(0)

    monkeypatch.setattr(music_assistant.asyncio, "sleep", fake_sleep)

    async def scenario() -> None:
        client = MusicAssistantClient(MusicAssistantOptions("ws://x/ws", "t"), connector=RefusingConnector())
        client._task = asyncio.create_task(client._run())
        await asyncio.gather(client._task, return_exceptions=True)
        assert client.status == STATUS_UNAVAILABLE

    asyncio.run(scenario())
    bases = [1, 2, 4, 8, 16, 30, 30, 30]
    for delay, base in zip(delays, bases, strict=True):
        assert base <= delay <= base * 1.25


def test_auth_failure_retries_slowly(monkeypatch) -> None:
    delays: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        delays.append(seconds)
        raise asyncio.CancelledError

    monkeypatch.setattr(music_assistant.asyncio, "sleep", fake_sleep)

    class Rejecting:
        def __call__(self, url):
            return self

        async def __aenter__(self):
            from app.services.music_assistant import _AuthFailed

            raise _AuthFailed("rejected")

        async def __aexit__(self, *exc):
            return False

    async def scenario() -> None:
        client = MusicAssistantClient(MusicAssistantOptions("ws://x/ws", "t"), connector=Rejecting())
        task = asyncio.create_task(client._run())
        await asyncio.gather(task, return_exceptions=True)
        assert client.status == STATUS_AUTH_FAILED

    asyncio.run(scenario())
    assert 60 <= delays[0] <= 75
