"""Smoke-test the exact Gamdl 4.x interfaces this application relies on."""

from importlib.util import find_spec

import pytest

pytestmark = pytest.mark.skipif(find_spec("gamdl") is None, reason="Gamdl is not installed")


def test_gamdl_exposes_catalog_lyrics_and_native_mp4_tagging_interfaces():
    from gamdl import _native
    from gamdl.api import AppleMusicApi, WrapperApi
    from gamdl.download.tags import Tags
    from gamdl.media import MediaResolver
    from gamdl.media.song.lyrics import Lyrics, LyricsFormat
    from gamdl.muxer import Muxer

    assert callable(AppleMusicApi.from_cookies)
    assert callable(AppleMusicApi.from_wrapper)
    assert callable(WrapperApi.create)
    assert callable(MediaResolver.from_song)
    assert callable(Lyrics.from_ttml)
    assert LyricsFormat.LRC.value == "lrc"
    assert "lyrics" in Tags.__dataclass_fields__
    assert callable(Muxer.tag)
    assert callable(_native.read_mp4_organize_tags)
