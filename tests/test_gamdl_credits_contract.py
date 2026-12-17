"""Smoke-test the stable Gamdl 4.x interfaces used by Credits Refresh."""

from importlib.util import find_spec

import pytest

pytestmark = pytest.mark.skipif(find_spec("gamdl") is None, reason="Gamdl is not installed")


def test_gamdl_exposes_catalog_only_apis_and_native_mp4_reader():
    from gamdl import _native
    from gamdl.api import AppleMusicApi, WrapperApi

    assert callable(AppleMusicApi.from_cookies)
    assert callable(AppleMusicApi.from_wrapper)
    assert callable(AppleMusicApi.create)
    assert callable(AppleMusicApi.get_song)
    assert callable(AppleMusicApi.get_album)
    assert callable(AppleMusicApi._get)
    assert callable(WrapperApi.create)
    assert callable(_native.read_mp4_organize_tags)
