"""Thin adapters over the documented Gamdl 4.x Python API."""

from __future__ import annotations

from pathlib import Path
from typing import Any


class AppleMusicLyricsFetcher:
    """Resolve catalog IDs to lazy Song objects and fetch lyrics only."""

    def __init__(self, api: Any) -> None:
        from gamdl.media import MediaResolver

        self._resolver = MediaResolver(api)

    async def __call__(self, catalog_id: str) -> Any | None:
        async for song in self._resolver.from_song(catalog_id):
            # Song.get_lyrics() requests TTML from Apple's catalog lyrics
            # endpoint. It does not select or fetch an audio/video stream.
            return await song.get_lyrics()
        return None


class GamdlMp4TagWriter:
    """Write only the ©lyr MP4 atom via Gamdl's native metadata writer."""

    def __init__(self) -> None:
        from gamdl.muxer import Muxer

        self._muxer = Muxer()

    def __call__(self, path: Path, lrc: str) -> None:
        from gamdl.download.tags import Tags

        # All fields except lyrics remain None; Gamdl's muxer preserves existing
        # atoms for fields that are not supplied. No audio remux/transcode occurs.
        self._muxer.tag(path, tags=Tags(lyrics=lrc))
