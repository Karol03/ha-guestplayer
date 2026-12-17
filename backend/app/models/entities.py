from dataclasses import dataclass
from typing import Literal

CollectionKind = Literal["artist", "album", "track"]
PlaybackStatus = Literal["stopped", "playing", "paused", "error"]

@dataclass(frozen=True)
class MusicCollectionItem:
    id: str
    kind: CollectionKind
    title: str
    availability: Literal["available", "missing", "unsupported"] = "available"

@dataclass(frozen=True)
class PlaybackSession:
    revision: int
    status: PlaybackStatus
    track_id: str | None
    position_seconds: float
    volume: float
