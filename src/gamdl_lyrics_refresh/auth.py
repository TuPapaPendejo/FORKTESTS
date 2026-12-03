"""Reuse the existing Gamdl YAML authentication configuration."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any


class AuthenticationConfigurationError(RuntimeError):
    """The local Gamdl authentication settings are missing or incomplete."""


def default_config_file() -> Path:
    """Return the same default path used by the Gamdl 4.x CLI."""
    from gamdl.cli.config.models import config_path

    configured = os.environ.get("GAMDL_CONFIG")
    return Path(configured).expanduser() if configured else config_path()


async def create_apple_music_api(config_file: Path | None = None) -> Any:
    """Create an AppleMusicApi from the user's existing Gamdl config.

    Supported Gamdl authentication modes are cookies, Wrapper v2, and a direct
    media-user-token. Secrets are read from the config/cookies file and are
    never printed or written by this project.
    """
    from gamdl.api import AppleMusicApi, WrapperApi
    from gamdl.cli.config.loader import load_config

    config_path = Path(config_file).expanduser() if config_file else default_config_file()
    settings = load_config(config_path)
    auth = settings.auth
    mode = auth.mode
    common = {"storefront": auth.storefront, "language": auth.language}

    if mode == "cookies":
        cookies = Path(auth.cookies_path).expanduser()
        if not cookies.is_file():
            raise AuthenticationConfigurationError(
                f"Gamdl cookies file was not found: {cookies}. Run 'gamdl auth' or correct auth.cookies_path."
            )
        return await AppleMusicApi.from_cookies(str(cookies), **common)

    if mode == "media-user-token":
        if not auth.media_user_token:
            raise AuthenticationConfigurationError(
                "Gamdl auth.mode is media-user-token, but auth.media_user_token is empty. Run 'gamdl auth'."
            )
        return await AppleMusicApi.create(
            media_user_token=auth.media_user_token,
            **common,
        )

    if mode == "wrapper":
        wrapper = await WrapperApi.create(base_url=auth.wrapper_url)
        try:
            return await AppleMusicApi.from_wrapper(wrapper, **common)
        finally:
            await wrapper.aclose()

    raise AuthenticationConfigurationError(
        "No supported Apple Music authentication is configured in Gamdl. "
        "Run 'gamdl auth' once, then retry. Supported modes: cookies, wrapper, media-user-token."
    )
