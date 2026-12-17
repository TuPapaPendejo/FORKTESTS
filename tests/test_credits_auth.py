from __future__ import annotations

import asyncio
import sys
from types import ModuleType, SimpleNamespace

from gamdl_credits_refresh.auth import create_apple_music_api


def test_auth_always_uses_us_storefront_and_en_us_locale(tmp_path, monkeypatch):
    calls = []

    class FakeAppleMusicApi:
        @classmethod
        async def create(cls, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(aclose=lambda: None)

    class FakeWrapperApi:
        pass

    class FakeConfigLoader:
        @staticmethod
        def load_config(_path):
            return SimpleNamespace(auth=SimpleNamespace(
                mode="media-user-token",
                media_user_token="secret-token",
            ))

    modules = {
        "gamdl": ModuleType("gamdl"),
        "gamdl.api": ModuleType("gamdl.api"),
        "gamdl.cli": ModuleType("gamdl.cli"),
        "gamdl.cli.config": ModuleType("gamdl.cli.config"),
        "gamdl.cli.config.loader": ModuleType("gamdl.cli.config.loader"),
        "gamdl.cli.config.models": ModuleType("gamdl.cli.config.models"),
    }
    modules["gamdl.api"].AppleMusicApi = FakeAppleMusicApi
    modules["gamdl.api"].WrapperApi = FakeWrapperApi
    modules["gamdl.cli.config.loader"].load_config = FakeConfigLoader.load_config
    modules["gamdl.cli.config.models"].config_path = lambda: tmp_path / "config.yml"
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)

    api = asyncio.run(create_apple_music_api(tmp_path / "config.yml"))
    assert api is not None
    assert calls == [{
        "media_user_token": "secret-token",
        "storefront": "us",
        "language": "en-US",
    }]
