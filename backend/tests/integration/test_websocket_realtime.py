import asyncio

from app.guest_app import Hub


class SlowClient:
    def __init__(self) -> None:
        self.closed_code: int | None = None

    async def close(self, code: int) -> None:
        self.closed_code = code


def test_slow_client_is_closed_when_bounded_queue_overflows() -> None:
    async def scenario() -> None:
        hub = Hub()
        client = SlowClient()
        await hub.register(client)  # type: ignore[arg-type]
        for index in range(17):
            await hub.enqueue(client, {"type": "result", "id": index})  # type: ignore[arg-type]
        assert client.closed_code == 1013
        assert client not in hub.clients

    asyncio.run(scenario())


def test_full_state_replaces_a_stale_backlog() -> None:
    async def scenario() -> None:
        hub = Hub()
        client = SlowClient()
        queue = await hub.register(client)  # type: ignore[arg-type]
        for index in range(40):
            hub.push_latest(client, {"type": "state", "index": index})  # type: ignore[arg-type]
        assert queue.qsize() == 16
        assert client.closed_code is None

    asyncio.run(scenario())
