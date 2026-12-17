"""Contract checks for the shared Gamdl interfaces used by the unified CLI."""

from importlib.util import find_spec

import pytest

pytestmark = pytest.mark.skipif(find_spec("gamdl") is None, reason="Gamdl is not installed")


def test_one_apple_music_api_supports_both_workflows():
    from gamdl.api import AppleMusicApi
    from gamdl.download.tags import Tags
    from gamdl.media import MediaResolver
    from gamdl.muxer import Muxer
    from mutagen.mp4 import MP4, MP4FreeForm

    assert callable(AppleMusicApi.from_cookies)
    assert callable(AppleMusicApi.create)
    assert callable(AppleMusicApi.from_wrapper)
    assert callable(AppleMusicApi._get)
    assert callable(AppleMusicApi.get_song)
    assert callable(AppleMusicApi.get_album)
    assert callable(MediaResolver.from_song)
    assert callable(Muxer.tag)
    assert "lyrics" in Tags.__dataclass_fields__
    assert MP4 is not None
    assert MP4FreeForm is not None
