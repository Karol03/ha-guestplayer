"""Short-lived artwork offers for guest search results."""

import asyncio
import re
from collections import OrderedDict
from time import monotonic
from urllib.parse import urlsplit, urlunsplit

import httpx

OFFER_TTL_SECONDS = 600
MAX_OFFERS = 3000
MAX_IMAGE_BYTES = 256 * 1024
MAX_FETCHES = 16
FETCH_TIMEOUT_SECONDS = 3
_PROXY_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
_SIGNATURES = {"image/jpeg": b"\xff\xd8\xff", "image/png": b"\x89PNG\r\n\x1a\n"}


class ArtworkBusy(Exception):
    pass


def thumbnail_id(item: object) -> str | None:
    metadata = item.get("metadata") if isinstance(item, dict) else None
    images = metadata.get("images") if isinstance(metadata, dict) else None
    if not isinstance(images, list):
        return None
    for image in images:
        if isinstance(image, dict) and image.get("type") == "thumb":
            proxy_id = image.get("proxy_id")
            if isinstance(proxy_id, str) and _PROXY_ID.fullmatch(proxy_id):
                return proxy_id
    return None


class ArtworkOffers:
    def __init__(self) -> None:
        self._offers: OrderedDict[tuple[str, str], tuple[float, str]] = OrderedDict()
        self._active_fetches = 0

    def clear(self) -> None:
        self._offers.clear()

    def remember(self, device_id: str, result_id: str, proxy_id: str) -> bool:
        if not _PROXY_ID.fullmatch(proxy_id):
            return False
        now = monotonic()
        self._prune(now)
        key = (device_id, result_id)
        self._offers[key] = (now + OFFER_TTL_SECONDS, proxy_id)
        self._offers.move_to_end(key)
        while len(self._offers) > MAX_OFFERS:
            self._offers.popitem(last=False)
        return True

    async def fetch(
        self, device_id: str, result_id: str, ws_url: str | None,
    ) -> tuple[str, bytes] | None:
        self._prune(monotonic())
        offer = self._offers.get((device_id, result_id))
        if offer is None or ws_url is None:
            return None
        parts = urlsplit(ws_url)
        scheme = {"ws": "http", "wss": "https"}.get(parts.scheme)
        if scheme is None or not parts.hostname or parts.username is not None:
            return None
        path = f"{parts.path.removesuffix('/ws')}/imageproxy/{offer[1]}"
        url = urlunsplit((scheme, parts.netloc, path, "size=80&fmt=jpeg", ""))
        if self._active_fetches >= MAX_FETCHES:
            raise ArtworkBusy
        self._active_fetches += 1
        try:
            async with asyncio.timeout(FETCH_TIMEOUT_SECONDS):
                return await _fetch_raster(url)
        except (TimeoutError, httpx.RequestError, httpx.InvalidURL):
            return None
        finally:
            self._active_fetches -= 1

    def _prune(self, now: float) -> None:
        while self._offers and next(iter(self._offers.values()))[0] <= now:
            self._offers.popitem(last=False)


async def _fetch_raster(url: str) -> tuple[str, bytes] | None:
    async with (
        httpx.AsyncClient(follow_redirects=False, trust_env=False) as client,
        client.stream("GET", url, headers={"Accept-Encoding": "identity"}) as response,
    ):
        mime = response.headers.get("content-type", "").partition(";")[0].strip().lower()
        signature = _SIGNATURES.get(mime)
        if (response.status_code != 200 or signature is None
                or response.headers.get("content-encoding", "identity") != "identity"):
            return None
        data = bytearray()
        async for chunk in response.aiter_raw():
            if len(data) + len(chunk) > MAX_IMAGE_BYTES:
                return None
            data.extend(chunk)
        if data.startswith(signature):
            return mime, bytes(data)
        return None
