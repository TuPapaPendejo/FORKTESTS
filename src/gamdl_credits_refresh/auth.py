"""Authentication adapter reusing the existing Gamdl 4.x configuration."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from . import LANGUAGE, STOREFRONT


class AuthenticationConfigurationError(RuntimeError):
    """Gamdl authentication is not configured or cannot be read."""


def default_config_file() -> Path:
    """Return the exact default config path used by Gamdl 4.x."""
    from gamdl.cli.config.models import config_path

    configured = os.environ.get("GAMDL_CONFIG")
    return Path(configured).expanduser() if configured else config_path()


async def create_apple_music_api(config_file: Path | None = None) -> Any:
    """Create a Gamdl AppleMusicApi pinned to US storefront / English locale.

    The locale and storefront are intentional project policy. `us` is the
    ISO-3166 alpha-2 storefront identifier; `en-US` is the language tag. They
    are different parameters and must not be interchanged.
    """
    from gamdl.api import AppleMusicApi, WrapperApi
    from gamdl.cli.config.loader import load_config

    path = Path(config_file).expanduser() if config_file else default_config_file()
    settings = load_config(path)
    auth = settings.auth
    mode = auth.mode
    common = {"storefront": STOREFRONT, "language": LANGUAGE}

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
        "Run 'gamdl auth' once. Supported modes: cookies, wrapper, media-user-token."
    )
