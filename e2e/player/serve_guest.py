import os

import uvicorn
from fake_music_assistant import FakeMusicAssistant

QUERY = "Zażółć gęślą jaźń + & %"
URI = "library://track/polish-fixture"
ARTIST = {"name": "Łąki Łan"}
QUEUE_ITEM_ID = "utwór-ł"


class PlayerMusicAssistant(FakeMusicAssistant):
    def _reply(self, message: dict) -> dict:
        response = super()._reply(message)
        if message["command"] == "music/search":
            matches = message["args"]["search_query"] == QUERY
            response["result"]["tracks"] = [
                {"uri": URI, "name": "Żółty liść", "artists": [ARTIST]}
            ] if matches else []
        return response

    async def _handle_command(self, ws, message: dict) -> None:
        command, args = message["command"], message.get("args", {})
        if command == "music/search" and args.get("search_query") == QUERY:
            await self._set_polish_item(queued=False)
        await super()._handle_command(ws, message)
        if command == "player_queues/play_media" and args.get("media") == URI:
            await self._set_polish_item(queued=True)

    async def _set_polish_item(self, *, queued: bool) -> None:
        items = [item for item in self.items if item["queue_item_id"] != QUEUE_ITEM_ID]
        if queued:
            items.append({"queue_item_id": QUEUE_ITEM_ID, "name": "Gęślą przez Łódź",
                          "media_item": {"artists": [ARTIST]}})
        if items != self.items:
            self.items = items
            await self._broadcast("queue_items_updated", object_id="p1")


if __name__ == "__main__":
    fake = PlayerMusicAssistant()
    fake.start()
    try:
        os.environ.update(GUESTPLAYER_MA_URL=fake.url, GUESTPLAYER_MA_TOKEN=fake.TOKEN,
                          GUESTPLAYER_MA_PLAYER_ID="p1")
        uvicorn.run("app.guest_app:app", host="127.0.0.1", port=8000)
    finally:
        fake.stop()
