import asyncio
import json
import threading
import zlib
from http import HTTPStatus
from itertools import count
from struct import pack

from websockets.asyncio.server import serve
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Response


def _pixel_png(rgb: bytes) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return pack(">I", len(data)) + kind + data + pack(">I", zlib.crc32(kind + data))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\0" + rgb)) + chunk(b"IEND", b""))


RED_ART = _pixel_png(b"\xff\x00\x00")
BLUE_ART = _pixel_png(b"\x00\x00\xff")
ARTWORK_TRACK_URI = "library://track/artwork-red"


def _artwork_metadata(proxy_id: str) -> dict:
    return {"images": [{"type": "thumb", "proxy_id": proxy_id, "path": "/private/artwork"}]}


def _provider_artwork_results() -> dict:
    spotify = {"provider_instance": "private-spotify-instance", "provider_domain": "spotify"}
    youtube = {"provider_instance": "private-video-instance", "provider_domain": "ytmusic"}
    podcast = {"provider_instance": "private-other-instance", "provider_domain": "podcast"}
    available = {"metadata": _artwork_metadata("red-art")}
    available["metadata"]["images"][0]["provider"] = "tidal"

    return {
        "tracks": [
            {"name": "Shared Provider Title", "uri": ARTWORK_TRACK_URI, **available,
             "provider": "spotify", "provider_mappings": [youtube]},
            {"name": "Shared Provider Title", **available, "provider": "private-video-instance",
             "provider_mappings": [spotify, youtube]},
            {"name": "Saved Streaming", **available, "provider": "library", "provider_mappings": [
                spotify, {**spotify, "provider_instance": "second-spotify-instance"}, None,
            ]},
            {"name": "Local Files", **available, "provider": "library",
             "provider_mappings": [{"provider_instance": "files", "provider_domain": "filesystem_local"}]},
            {"name": "Ambiguous Provider", **available, "provider": "library",
             "provider_mappings": [spotify, podcast]},
            {"name": "Unsupported Provider", **available, "provider": "private-other-instance",
             "provider_mappings": [spotify, podcast]},
            {"name": "Malformed Provider", **available, "provider_mappings": [{}, {"provider_domain": []}]},
            {"name": "Unmatched Provider", **available, "provider": "private-video-instance-extra",
             "provider_mappings": [youtube]},
            {"name": "Missing Artwork", "provider": "tidal"},
        ],
        "artists": [{"name": "Apple Artist", "provider": "apple_music", **available}],
        "playlists": [{"name": "Tidal Playlist", "provider": "tidal", **available}],
        "albums": [{"name": "Album", "provider": "spotify", **available}],
    }


class FakeMusicAssistant:
    """In-process MA WebSocket server running on its own loop thread."""

    TOKEN = "fake-ma-token"

    def __init__(self) -> None:
        self.commands: list[tuple[str, dict]] = []
        self.fail_commands: set[str] = set()
        self.artwork_requests: list[str] = []
        self.players = [{"player_id": "p1", "display_name": "Kitchen", "available": True,
                         "playback_state": "paused", "volume_level": 30, "volume_muted": False}]
        self.queue = {"queue_id": "p1", "elapsed_time": 5, "current_item": {
            "name": "Song", "duration": 200,
            "media_item": {"artists": [{"name": "Artist"}], "album": {"name": "Album"}}}}
        self.items = [
            {"queue_item_id": "a", "name": "One", "duration": 100, "media_item": {"artists": [{"name": "X"}]}},
            {"queue_item_id": "b", "name": "Two", "duration": 120, "media_item": {"artists": [{"name": "Y"}]}},
        ]
        self.added_ids = count(1)
        self.album_tracks = [{"uri": "library://track/3"}]
        self.playlist_tracks = [{"uri": "library://track/4"}, {"uri": "library://track/5"}]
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
                await self._handle_command(ws, json.loads(raw))
        except ConnectionClosed:
            pass
        finally:
            self._clients.discard(ws)

    async def _handle_command(self, ws, message: dict) -> None:
        await ws.send(json.dumps(self._reply(message)))

    def _reply(self, message: dict) -> dict:
        command, args, mid = message["command"], message.get("args", {}), message["message_id"]
        if command == "auth":
            if args.get("token") != self.TOKEN:
                return {"message_id": mid, "error_code": 20, "details": "invalid token"}
            return {"message_id": mid, "result": {"authenticated": True}}
        self.commands.append((command, args))
        if command in self.fail_commands:
            return {"message_id": mid, "error_code": 1, "details": "boom"}
        if command == "music/search":
            query = args["search_query"]
            if query == "search failure":
                return {"message_id": mid, "error_code": 1, "details": "upstream search rejected"}
            if query == "provider artwork":
                return {"message_id": mid, "result": _provider_artwork_results()}
            artist = {"uri": "library://artist/2", "name": "Shared Name"}
            album = {"uri": "library://album/3", "name": "Standalone Album"}
            categorized = {
                "mixed search": {
                    "tracks": [{"uri": "library://track/2", "name": "Shared Name"}],
                    "artists": [artist],
                    "albums": [album],
                    "playlists": [{"uri": "library://playlist/4", "name": "Guest Mix"}],
                },
                "artist only": {"artists": [artist]},
                "album only": {"albums": [album]},
                "no match": {},
                "artwork search": {
                    "tracks": [
                        {"uri": ARTWORK_TRACK_URI, "name": "Shared Artwork",
                         "metadata": _artwork_metadata("red-art")},
                        {"uri": "library://track/3", "name": "Shared Artwork",
                         "album": {"metadata": _artwork_metadata("blue-art")}},
                        {"uri": "library://track/4", "name": "Missing Artwork"},
                        {"uri": "library://track/5", "name": "Unsupported Artwork",
                         "metadata": _artwork_metadata("/private/artwork")},
                    ],
                    "artists": [{**artist, "metadata": _artwork_metadata("blue-art")}],
                    "albums": [{**album, "metadata": _artwork_metadata("red-art")}],
                    "playlists": [{"uri": "library://playlist/4", "name": "Guest Mix",
                                   "metadata": _artwork_metadata("red-art")}],
                },
                "artwork errors": {
                    "tracks": [
                        {"name": name, "metadata": _artwork_metadata(name)}
                        for name in ("missing", "redirect", "invalid-raster", "oversized", "delayed")
                    ],
                },
            }
            if query in categorized:
                return {"message_id": mid, "result": categorized[query]}
        if command == "player_queues/play_media":
            media = args["media"] if isinstance(args["media"], list) else [args["media"]]
            offset = ((self.queue.get("current_index") or 0) + 1
                  if args["option"] == "next" else len(self.items))
            self.items[offset:offset] = [self._make_added_item(uri) for uri in media]
            self.queue["items_last_updated"] = self.queue.get("items_last_updated", 0) + 1
        elif command == "player_queues/delete_item":
            self.items = [item for item in self.items if item["queue_item_id"] != args["item_id_or_index"]]
        elif command == "player_queues/clear":
            self.items.clear()
            self.queue["current_index"] = None
        offset = args.get("offset", 0)
        limit = args.get("limit", 500)
        results = {
            "players/all": self.players,
            "player_queues/get": {**self.queue, "items": len(self.items)},
            "player_queues/items": self.items[offset:offset + limit],
            "music/albums/album_tracks": self.album_tracks,
            "music/playlists/playlist_tracks": self.playlist_tracks,
            "music/search": {"tracks": [{"uri": "library://track/1", "name": "Found",
                                         "artists": [{"name": "Z"}]}],
                             "albums": [], "playlists": []},
        }
        return {"message_id": mid, "result": results.get(command)}

    def _make_added_item(self, uri: str) -> dict:
        return {"queue_item_id": f"added-{next(self.added_ids)}", "name": "Found", "uri": uri}

    def start(self) -> None:
        self._thread.start()
        self._call(self._serve())

    async def _serve(self) -> None:
        self._server = await serve(
            self._handler, "127.0.0.1", self.port, process_request=self._artwork_response,
        )
        self.port = self._server.sockets[0].getsockname()[1]

    async def _artwork_response(self, connection, request) -> Response | None:
        if not request.path.startswith("/imageproxy/"):
            return None
        self.artwork_requests.append(request.path)
        path, _, query = request.path.partition("?")
        proxy_id = path.removeprefix("/imageproxy/")
        if query != "size=80&fmt=jpeg":
            return connection.respond(HTTPStatus.BAD_REQUEST, "Unexpected rendition")
        if proxy_id == "redirect":
            response = connection.respond(HTTPStatus.FOUND, "Redirect")
            response.headers["Location"] = "/imageproxy/red-art?size=80&fmt=jpeg"
            return response
        if proxy_id == "delayed":
            await asyncio.sleep(0.5)
        body = {
            "red-art": RED_ART, "blue-art": BLUE_ART, "invalid-raster": b"not an image",
            "delayed": RED_ART,
        }.get(proxy_id)
        if proxy_id == "oversized":
            body = RED_ART + bytes(256 * 1024)
        if body is None:
            return connection.respond(HTTPStatus.NOT_FOUND, "Missing")
        return Response(200, "OK", Headers({
            "Content-Type": "image/png", "Content-Length": str(len(body)), "Connection": "close",
        }), body)

    async def _broadcast(self, event: str, data=None, object_id: str | None = None) -> None:
        payload = json.dumps({"event": event, "object_id": object_id, "data": data})
        for ws in list(self._clients):
            await ws.send(payload)

    def push(self, event: str, data=None, object_id: str | None = None) -> None:
        self._call(self._broadcast(event, data, object_id))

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
