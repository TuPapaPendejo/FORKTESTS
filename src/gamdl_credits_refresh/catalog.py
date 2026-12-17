"""Catalog-only access through Gamdl 4.x; this module never requests audio."""

from __future__ import annotations

import re
from typing import Any

from . import LANGUAGE, STOREFRONT

try:
    from gamdl.api.exceptions import GamdlApiResponseError
except ImportError:  # test doubles and older custom installations
    GamdlApiResponseError = Exception  # type: ignore[misc,assignment]


_RETRYABLE_CATALOG_STATUSES = {400, 404, 422}


class CatalogMetadataError(RuntimeError):
    """Apple Music returned an invalid or inaccessible catalog resource."""


def _first_resource(payload: Any) -> dict[str, Any] | None:
    if not isinstance(payload, dict):
        return None
    data = payload.get("data")
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        return None
    return data[0]


def _valid_storefront(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    candidate = value.strip().lower()
    if len(candidate) != 2 or not candidate.isascii() or not candidate.isalpha():
        return None
    return candidate


def _account_storefront(api: Any) -> str | None:
    """Return Gamdl's detected/configured account storefront when it differs from US."""
    storefront = _valid_storefront(getattr(api, "storefront", None))
    return storefront if storefront and storefront != STOREFRONT else None


def _account_language(api: Any) -> str:
    language = getattr(api, "language", None)
    return language.strip() if isinstance(language, str) and language.strip() else LANGUAGE


def _raise_catalog_error(
    exc: Exception, *, operation: str, storefront: str, catalog_id: str
) -> CatalogMetadataError:
    status = getattr(exc, "status_code", None)
    status_text = f"HTTP {status}" if status is not None else "an API response error"
    return CatalogMetadataError(
        f"Apple Music {operation} failed for catalog ID {catalog_id} "
        f"in storefront '{storefront}' ({status_text})."
    )


async def _fetch_song_in_storefront(
    api: Any,
    catalog_id: str,
    *,
    storefront: str,
    language: str,
) -> dict[str, Any] | None:
    """Fetch one song with View Credits, then fall back to standard song fields.

    A missing resource (HTTP 404) or an unsupported private credits include
    (HTTP 400/422) is represented as None so the caller can try another
    storefront. Authentication, rate-limit and transport failures propagate
    with the operation and storefront identified.
    """
    private_get = getattr(api, "_get", None)
    if callable(private_get):
        song_path = f"/v1/catalog/{storefront}/songs/{catalog_id}"
        try:
            payload = await private_get(
                song_path,
                operation="get_song_metadata_and_credits",
                params={
                    "include[songs]": "albums,artists,composers,genres,credits",
                    "l": language,
                },
            )
        except GamdlApiResponseError as exc:
            if getattr(exc, "status_code", None) not in _RETRYABLE_CATALOG_STATUSES:
                raise _raise_catalog_error(
                    exc,
                    operation="song metadata and credits lookup",
                    storefront=storefront,
                    catalog_id=catalog_id,
                ) from exc
            payload = None

        resource = _first_resource(payload)
        if resource is not None and isinstance(resource.get("attributes"), dict):
            return resource

        try:
            payload = await private_get(
                song_path,
                operation="get_song_metadata_fallback",
                params={
                    "include[songs]": "albums,artists,composers,genres",
                    "l": language,
                },
            )
        except GamdlApiResponseError as exc:
            if getattr(exc, "status_code", None) in _RETRYABLE_CATALOG_STATUSES:
                return None
            raise _raise_catalog_error(
                exc,
                operation="standard song metadata fallback",
                storefront=storefront,
                catalog_id=catalog_id,
            ) from exc
        resource = _first_resource(payload)
        return (
            resource
            if resource is not None and isinstance(resource.get("attributes"), dict)
            else None
        )

    # Compatibility with API implementations that only expose public methods.
    # Gamdl 4.x itself exposes _get; public get_song() uses api.storefront.
    if _valid_storefront(getattr(api, "storefront", None)) != storefront:
        return None
    public_get = getattr(api, "get_song", None)
    if not callable(public_get):
        raise CatalogMetadataError(
            "Gamdl API exposes neither its catalog transport nor get_song()."
        )
    try:
        payload = await public_get(
            catalog_id,
            include="albums,artists,composers,genres",
        )
    except GamdlApiResponseError as exc:
        if getattr(exc, "status_code", None) in _RETRYABLE_CATALOG_STATUSES:
            return None
        raise _raise_catalog_error(
            exc,
            operation="public song metadata lookup",
            storefront=storefront,
            catalog_id=catalog_id,
        ) from exc
    resource = _first_resource(payload)
    return (
        resource
        if resource is not None and isinstance(resource.get("attributes"), dict)
        else None
    )


async def _fetch_equivalent_song(
    api: Any,
    catalog_id: str,
    *,
    storefront: str,
    language: str,
) -> dict[str, Any] | None:
    """Resolve a song ID to its equivalent catalog resource in another region."""
    private_get = getattr(api, "_get", None)
    if not callable(private_get):
        return None
    try:
        payload = await private_get(
            f"/v1/catalog/{storefront}/songs",
            operation="get_equivalent_song_by_id",
            params={"filter[equivalents]": catalog_id, "l": language},
        )
    except GamdlApiResponseError as exc:
        if getattr(exc, "status_code", None) in _RETRYABLE_CATALOG_STATUSES:
            return None
        raise _raise_catalog_error(
            exc,
            operation="equivalent song lookup",
            storefront=storefront,
            catalog_id=catalog_id,
        ) from exc
    return _first_resource(payload)


async def fetch_song_metadata(
    api: Any, catalog_id: str, *, album_cache: dict[str, dict[str, Any] | None] | None = None
) -> dict[str, Any] | None:
    """Fetch a song and View Credits, retrying an equivalent account-storefront resource.

    Credits intentionally queries the US catalog first with English localization.
    If the song is not available there, Apple's documented filter[equivalents]
    endpoint resolves the equivalent song in Gamdl's detected/configured account
    storefront. The original M4A catalog ID is retained in the returned resource
    so writing metadata never silently replaces the file's source cnID.
    """
    source_id = str(catalog_id)
    storefront = STOREFRONT
    language = LANGUAGE
    resource = await _fetch_song_in_storefront(
        api, source_id, storefront=storefront, language=language
    )

    if resource is None:
        account_storefront = _account_storefront(api)
        if account_storefront is not None:
            account_language = _account_language(api)
            # First try the same identifier directly; many song IDs are shared
            # across storefronts even when their availability differs.
            resource = await _fetch_song_in_storefront(
                api,
                source_id,
                storefront=account_storefront,
                language=account_language,
            )
            if resource is None:
                equivalent = await _fetch_equivalent_song(
                    api,
                    source_id,
                    storefront=account_storefront,
                    language=account_language,
                )
                if equivalent is not None:
                    equivalent_id = equivalent.get("id")
                    if isinstance(equivalent_id, str) and equivalent_id.strip():
                        detailed = await _fetch_song_in_storefront(
                            api,
                            equivalent_id,
                            storefront=account_storefront,
                            language=account_language,
                        )
                        resource = detailed if detailed is not None else equivalent

            if resource is not None:
                # Preserve the cnID that identified the file; the resource
                # attributes/relationships may come from its regional equivalent.
                resource = dict(resource)
                resource["id"] = source_id
                storefront = account_storefront
                language = account_language

    if resource is None:
        return None

    # Album relationships may be sparse. Album details are enrichment only:
    # a 404 on the album must not discard valid song metadata or View Credits.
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
            cache_key = f"{storefront}:{album_id}"
            if cache_key not in cache:
                cache[cache_key] = await fetch_album_metadata(
                    api,
                    album_id,
                    storefront=storefront,
                    language=language,
                )
            fetched_album = cache.get(cache_key)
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


async def fetch_album_metadata(
    api: Any,
    album_id: str,
    *,
    storefront: str = STOREFRONT,
    language: str = LANGUAGE,
) -> dict[str, Any] | None:
    """Fetch optional album enrichment without failing the parent song on HTTP 404."""
    private_get = getattr(api, "_get", None)
    if callable(private_get):
        try:
            payload = await private_get(
                f"/v1/catalog/{storefront}/albums/{str(album_id)}",
                operation="get_album_metadata",
                params={"l": language},
            )
        except GamdlApiResponseError as exc:
            if getattr(exc, "status_code", None) == 404:
                return None
            raise _raise_catalog_error(
                exc,
                operation="optional album metadata lookup",
                storefront=storefront,
                catalog_id=str(album_id),
            ) from exc
        return _first_resource(payload)

    if _valid_storefront(getattr(api, "storefront", None)) != storefront:
        return None
    getter = getattr(api, "get_album", None)
    if not callable(getter):
        return None
    try:
        payload = await getter(str(album_id))
    except GamdlApiResponseError as exc:
        if getattr(exc, "status_code", None) == 404:
            return None
        raise _raise_catalog_error(
            exc,
            operation="optional album metadata lookup",
            storefront=storefront,
            catalog_id=str(album_id),
        ) from exc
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
