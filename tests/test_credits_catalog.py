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


def test_catalog_adapter_falls_back_to_public_get_song_when_private_payload_is_empty():
    calls = []

    class FakeApi:
        async def _get(self, *_args, **_kwargs):
            return {"data": []}

        async def get_song(self, song_id, *, include):
            calls.append((song_id, include))
            return {"data": [{"id": song_id, "attributes": {"name": "Fallback"}}]}

    result = asyncio.run(fetch_song_metadata(FakeApi(), "456"))
    assert result["attributes"]["name"] == "Fallback"
    assert calls == [("456", "albums,artists,composers,genres")]


def test_album_response_is_enriched_and_cached_when_embedded_relationship_is_sparse():
    calls = []

    class FakeApi:
        async def _get(self, *_args, **_kwargs):
            return {"data": [{
                "id": "123",
                "attributes": {"name": "Song"},
                "relationships": {"albums": {"data": [{"id": "88", "type": "albums", "attributes": {"name": "Album", "trackCount": None, "recordLabel": None, "upc": None, "copyright": None, "artistName": None}}]}},
            }]}

        async def get_album(self, album_id):
            calls.append(album_id)
            return {"data": [{"id": album_id, "attributes": {
                "trackCount": 10, "discCount": 1, "recordLabel": "Label",
                "upc": "123", "copyright": "Copyright", "artistName": "Artist",
            }}]}

    async def run():
        cache = {}
        first = await fetch_song_metadata(FakeApi(), "123", album_cache=cache)
        second = await fetch_song_metadata(FakeApi(), "124", album_cache=cache)
        return first, second

    first, second = asyncio.run(run())
    assert calls == ["88"]
    assert first["relationships"]["albums"]["data"][0]["attributes"]["recordLabel"] == "Label"
    assert second["relationships"]["albums"]["data"][0]["attributes"]["upc"] == "123"


def test_private_credits_endpoint_http_404_falls_back_to_public_catalog(monkeypatch):
    import gamdl_credits_refresh.catalog as catalog
    from gamdl_credits_refresh.catalog import fetch_song_metadata

    class FakeApiError(Exception):
        status_code = 404

    monkeypatch.setattr(catalog, "GamdlApiResponseError", FakeApiError)

    class FakeApi:
        async def _get(self, *_args, **_kwargs):
            raise FakeApiError("credits relationship unavailable")

        async def get_song(self, song_id, *, include):
            return {"data": [{"id": song_id, "attributes": {"name": "Public fallback"}}]}

    result = asyncio.run(fetch_song_metadata(FakeApi(), "999"))
    assert result["attributes"]["name"] == "Public fallback"
