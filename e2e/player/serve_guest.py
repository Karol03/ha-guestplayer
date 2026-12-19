import os

import uvicorn
from fake_music_assistant import ARTWORK_TRACK_URI, FakeMusicAssistant

QUERY = "Zażółć gęślą jaźń + & %"
URI = "library://track/polish-fixture"
ARTIST = {"name": "Łąki Łan"}
QUEUE_ITEM_ID = "utwór-ł"


class PlayerMusicAssistant(FakeMusicAssistant):
    def _reply(self, message: dict) -> dict:
        response = super()._reply(message)
        if message["command"] == "music/search" and message["args"]["search_query"] == QUERY:
            response["result"]["tracks"] = [
                {"uri": URI, "name": "Żółty liść", "artists": [ARTIST]}
            ]
        return response

    async def _handle_command(self, ws, message: dict) -> None:
        command, args = message["command"], message.get("args", {})
        if command == "music/search" and args.get("search_query") == QUERY:
            items = [item for item in self.items if item["queue_item_id"] != QUEUE_ITEM_ID]
            if items != self.items:
                self.items = items
                await self._broadcast("queue_items_updated", object_id="p1")
        await super()._handle_command(ws, message)
        if command == "player_queues/play_media" and args.get("media") in (URI, ARTWORK_TRACK_URI):
            await self._broadcast("queue_items_updated", object_id="p1")

    def _make_added_item(self, uri: str) -> dict:
        if uri == URI:
            return {"queue_item_id": QUEUE_ITEM_ID, "name": "Gęślą przez Łódź", "uri": uri,
                    "media_item": {"artists": [ARTIST]}}
        item = super()._make_added_item(uri)
        if uri == ARTWORK_TRACK_URI:
            item["name"] = "Shared Artwork"
        return item

if __name__ == "__main__":
    fake = PlayerMusicAssistant()
    fake.start()
    try:
        os.environ.update(GUESTPLAYER_MA_URL=fake.url, GUESTPLAYER_MA_TOKEN=fake.TOKEN,
                          GUESTPLAYER_MA_PLAYER_ID="p1")
        uvicorn.run("app.guest_app:app", host="127.0.0.1", port=8000)
    finally:
        fake.stop()
