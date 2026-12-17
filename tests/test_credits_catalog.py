from __future__ import annotations

import asyncio

from gamdl_credits_refresh import LANGUAGE, STOREFRONT
from gamdl_credits_refresh.catalog import fetch_song_metadata


def test_storefront_and_language_are_distinct_and_pinned():
    assert STOREFRONT == "us"
    assert LANGUAGE == "en-US"


def test_catalog_adapter_uses_credits_relationship_and_no_stream_endpoints():
    calls = []

    class FakeApi:
        storefront = "us"

        async def _get(self, path, *, operation, params):
            calls.append((path, operation, params))
            return {"data": [{"id": "123", "attributes": {"name": "Song"}, "relationships": {"credits": {"data": []}}}]}

    result = asyncio.run(fetch_song_metadata(FakeApi(), "123"))
    assert result["id"] == "123"
    assert calls == [(
        "/v1/catalog/us/songs/123",
        "get_song_metadata_and_credits",
        {"include[songs]": "albums,artists,composers,genres,credits", "l": "en-US"},
    )]


def test_catalog_fallback_keeps_credits_storefront_and_locale():
    calls = []

    class FakeApi:
        storefront = "mx"

        async def _get(self, path, *, operation, params):
            calls.append((path, operation, params))
            if operation == "get_song_metadata_and_credits":
                return {"data": []}
            return {"data": [{"id": "456", "attributes": {"name": "US fallback"}}]}

        async def get_song(self, *_args, **_kwargs):
            raise AssertionError("Fallback must not use the client's configured storefront")

    result = asyncio.run(fetch_song_metadata(FakeApi(), "456"))
    assert result["attributes"]["name"] == "US fallback"
    assert calls == [
        (
            "/v1/catalog/us/songs/456",
            "get_song_metadata_and_credits",
            {"include[songs]": "albums,artists,composers,genres,credits", "l": "en-US"},
        ),
        (
            "/v1/catalog/us/songs/456",
            "get_song_metadata_fallback",
            {"include[songs]": "albums,artists,composers,genres", "l": "en-US"},
        ),
    ]


def test_album_response_is_enriched_and_cached_with_credits_locale():
    calls = []

    class FakeApi:
        storefront = "mx"

        async def _get(self, path, *, operation, params):
            calls.append((path, operation, params))
            if "/songs/" in path:
                return {"data": [{
                    "id": "123",
                    "attributes": {"name": "Song"},
                    "relationships": {"albums": {"data": [{"id": "88", "type": "albums", "attributes": {"name": "Album", "trackCount": None, "recordLabel": None, "upc": None, "copyright": None, "artistName": None}}]}},
                }]}
            return {"data": [{"id": "88", "attributes": {
                "trackCount": 10, "discCount": 1, "recordLabel": "Label",
                "upc": "123", "copyright": "Copyright", "artistName": "Artist",
            }}]}

        async def get_album(self, *_args, **_kwargs):
            raise AssertionError("Album fallback must retain US/en-US Credits policy")

    async def run():
        cache = {}
        first = await fetch_song_metadata(FakeApi(), "123", album_cache=cache)
        second = await fetch_song_metadata(FakeApi(), "124", album_cache=cache)
        return first, second

    first, second = asyncio.run(run())
    assert [call[0] for call in calls] == [
        "/v1/catalog/us/songs/123",
        "/v1/catalog/us/albums/88",
        "/v1/catalog/us/songs/124",
    ]
    assert all(call[2]["l"] == "en-US" for call in calls)
    assert first["relationships"]["albums"]["data"][0]["attributes"]["recordLabel"] == "Label"
    assert second["relationships"]["albums"]["data"][0]["attributes"]["upc"] == "123"


def test_private_credits_endpoint_http_404_falls_back_to_us_public_catalog(monkeypatch):
    import gamdl_credits_refresh.catalog as catalog

    class FakeApiError(Exception):
        status_code = 404

    monkeypatch.setattr(catalog, "GamdlApiResponseError", FakeApiError)

    calls = []

    class FakeApi:
        storefront = "mx"

        async def _get(self, path, *, operation, params):
            calls.append((path, operation, params))
            if operation == "get_song_metadata_and_credits":
                raise FakeApiError("credits relationship unavailable")
            return {"data": [{"id": "999", "attributes": {"name": "Public fallback"}}]}

        async def get_song(self, *_args, **_kwargs):
            raise AssertionError("Fallback must not use the client's configured storefront")

    result = asyncio.run(catalog.fetch_song_metadata(FakeApi(), "999"))
    assert result["attributes"]["name"] == "Public fallback"
    assert calls[1] == (
        "/v1/catalog/us/songs/999",
        "get_song_metadata_fallback",
        {"include[songs]": "albums,artists,composers,genres", "l": "en-US"},
    )
