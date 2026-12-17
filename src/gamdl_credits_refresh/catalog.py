"""Catalog-only access through Gamdl 4.x; this module never requests audio."""

from __future__ import annotations

from typing import Any

from . import LANGUAGE, STOREFRONT

try:
    from gamdl.api.exceptions import GamdlApiResponseError
except ImportError:  # test doubles and older custom installations
    GamdlApiResponseError = Exception  # type: ignore[misc,assignment]


class CatalogMetadataError(RuntimeError):
    """Apple Music returned an invalid or empty catalog metadata response."""


def _first_resource(payload: Any) -> dict[str, Any] | None:
    if not isinstance(payload, dict):
        return None
    data = payload.get("data")
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        return None
    return data[0]


async def fetch_song_metadata(
    api: Any, catalog_id: str, *, album_cache: dict[str, dict[str, Any] | None] | None = None
) -> dict[str, Any] | None:
    """Fetch one song and its nested View Credits relationship.

    Gamdl 4.x does not currently expose a dedicated public `get_credits`
    method. Its authenticated catalog client's `_get` transport is used with
    explicit US storefront / en-US locale parameters. This keeps Credits
    behavior stable even when the shared API client was initialized with the
    user's Gamdl locale for Lyrics Refresh.

    This is metadata-only. No MediaResolver, stream, asset URL, decryption,
    downloader, or audio endpoint is called. If the private credits relationship
    is rejected or absent, a second catalog-only request retrieves standard
    song attributes using the same explicit storefront and locale.
    """
    song_id = str(catalog_id)
    private_get = getattr(api, "_get", None)

    if callable(private_get):
        try:
            payload = await private_get(
                f"/v1/catalog/{STOREFRONT}/songs/{song_id}",
                operation="get_song_metadata_and_credits",
                params={
                    "include[songs]": "albums,artists,composers,genres,credits",
                    "l": LANGUAGE,
                },
            )
        except GamdlApiResponseError as exc:
            if getattr(exc, "status_code", None) not in {400, 404, 422}:
                raise
            payload = None

        resource = _first_resource(payload)
        if resource is None or not isinstance(resource.get("attributes"), dict):
            payload = await private_get(
                f"/v1/catalog/{STOREFRONT}/songs/{song_id}",
                operation="get_song_metadata_fallback",
                params={
                    "include[songs]": "albums,artists,composers,genres",
                    "l": LANGUAGE,
                },
            )
            resource = _first_resource(payload)
    else:
        # Compatibility fallback for API implementations that do not expose
        # Gamdl's authenticated transport. The supported Gamdl 4.x client does.
        public_get = getattr(api, "get_song", None)
        if not callable(public_get):
            raise CatalogMetadataError(
                "Gamdl API exposes neither its catalog transport nor get_song()."
            )
        payload = await public_get(
            song_id,
            include="albums,artists,composers,genres",
        )
        resource = _first_resource(payload)

    if resource is None:
        return None

    # Album relationships may be sparse. Complete label, UPC, copyright and
    # track/disc totals through the same US/en-US catalog transport only when needed.
    relationships = resource.get("relationships")
    album_relationship = relationships.get("albums") if isinstance(relationships, dict) else None
    album_data = album_relationship.get("data") if isinstance(album_relationship, dict) else None
    if isinstance(album_data, list) and album_data and isinstance(album_data[0], dict):
        embedded = album_data[0]
        album_id = embedded.get("id")
        embedded_attributes = embedded.get("attributes")
        embedded_attributes = embedded_attributes if isinstance(embedded_attributes, dict) else {}
        needed = {"trackCount", "recordLabel", "upc", "copyright", "artistName"}
        has_complete_album_fields = all(
            embedded_attributes.get(key) not in (None, "") for key in needed
        )
        if isinstance(album_id, str) and album_id and not has_complete_album_fields:
            cache = album_cache if album_cache is not None else {}
            if album_id not in cache:
                cache[album_id] = await fetch_album_metadata(api, album_id)
            fetched_album = cache.get(album_id)
            if isinstance(fetched_album, dict):
                fetched_attributes = fetched_album.get("attributes")
                if isinstance(fetched_attributes, dict):
                    merged_attributes = dict(fetched_attributes)
                    merged_attributes.update({
                        key: value
                        for key, value in embedded_attributes.items()
                        if value not in (None, "")
                    })
                    embedded["attributes"] = merged_attributes
    return resource


async def fetch_album_metadata(api: Any, album_id: str) -> dict[str, Any] | None:
    """Fetch album details with the same fixed Credits storefront and locale."""
    private_get = getattr(api, "_get", None)
    if callable(private_get):
        payload = await private_get(
            f"/v1/catalog/{STOREFRONT}/albums/{str(album_id)}",
            operation="get_album_metadata",
            params={"l": LANGUAGE},
        )
        return _first_resource(payload)

    # Compatibility path for API implementations without Gamdl's _get transport.
    getter = getattr(api, "get_album", None)
    if not callable(getter):
        return None
    payload = await getter(str(album_id))
    return _first_resource(payload)


class AppleMusicMetadataFetcher:
    """Callable catalog adapter with per-run album response caching."""

    def __init__(self, api: Any) -> None:
        self.api = api
        self._album_cache: dict[str, dict[str, Any] | None] = {}

    async def __call__(self, catalog_id: str) -> dict[str, Any] | None:
        return await fetch_song_metadata(
            self.api, catalog_id, album_cache=self._album_cache
        )
