from __future__ import annotations

import asyncio

from gamdl_credits_refresh import LANGUAGE, STOREFRONT
from gamdl_credits_refresh.catalog import fetch_song_metadata


class FakeApiError(Exception):
    def __init__(self, status_code: int):
        super().__init__(f"HTTP {status_code}")
        self.status_code = status_code


def test_storefront_and_language_are_distinct_and_pinned():
    assert STOREFRONT == "us"
    assert LANGUAGE == "en-US"


def test_catalog_adapter_uses_credits_relationship_and_no_stream_endpoints():
    calls = []

    class FakeApi:
        storefront = "us"
        language = "en-US"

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
        language = "es-MX"

        async def _get(self, path, *, operation, params):
            calls.append((path, operation, params))
            if operation == "get_song_metadata_and_credits":
                return {"data": []}
            return {"data": [{"id": "456", "attributes": {"name": "US fallback"}}]}

        async def get_song(self, *_args, **_kwargs):
            raise AssertionError("Fallback must use the explicit Credits storefront")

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


def test_404_uses_account_storefront_equivalent_without_changing_source_catalog_id(monkeypatch):
    import gamdl_credits_refresh.catalog as catalog

    monkeypatch.setattr(catalog, "GamdlApiResponseError", FakeApiError)
    calls = []

    class FakeApi:
        storefront = "mx"
        language = "es-MX"

        async def _get(self, path, *, operation, params):
            calls.append((path, operation, params))
            if path in {"/v1/catalog/us/songs/123", "/v1/catalog/mx/songs/123"}:
                raise FakeApiError(404)
            if path == "/v1/catalog/mx/songs":
                return {"data": [{
                    "id": "mx-456",
                    "type": "songs",
                    "attributes": {"name": "Porque Te Vas", "artistName": "Jeanette"},
                }]}
            if path == "/v1/catalog/mx/songs/mx-456":
                return {"data": [{
                    "id": "mx-456",
                    "type": "songs",
                    "attributes": {"name": "Porque Te Vas", "artistName": "Jeanette"},
                    "relationships": {"credits": {"data": []}},
                }]}
            raise AssertionError(f"Unexpected catalog request: {path} ({operation})")

    result = asyncio.run(catalog.fetch_song_metadata(FakeApi(), "123"))

    assert result["id"] == "123"  # Keep the identifier originally read from the M4A.
    assert result["attributes"]["name"] == "Porque Te Vas"
    assert calls == [
        (
            "/v1/catalog/us/songs/123",
            "get_song_metadata_and_credits",
            {"include[songs]": "albums,artists,composers,genres,credits", "l": "en-US"},
        ),
        (
            "/v1/catalog/us/songs/123",
            "get_song_metadata_fallback",
            {"include[songs]": "albums,artists,composers,genres", "l": "en-US"},
        ),
        (
            "/v1/catalog/mx/songs/123",
            "get_song_metadata_and_credits",
            {"include[songs]": "albums,artists,composers,genres,credits", "l": "es-MX"},
        ),
        (
            "/v1/catalog/mx/songs/123",
            "get_song_metadata_fallback",
            {"include[songs]": "albums,artists,composers,genres", "l": "es-MX"},
        ),
        (
            "/v1/catalog/mx/songs",
            "get_equivalent_song_by_id",
            {"filter[equivalents]": "123", "l": "es-MX"},
        ),
        (
            "/v1/catalog/mx/songs/mx-456",
            "get_song_metadata_and_credits",
            {"include[songs]": "albums,artists,composers,genres,credits", "l": "es-MX"},
        ),
    ]


def test_unavailable_album_enrichment_does_not_fail_valid_song_metadata(monkeypatch):
    import gamdl_credits_refresh.catalog as catalog

    monkeypatch.setattr(catalog, "GamdlApiResponseError", FakeApiError)

    class FakeApi:
        storefront = "us"
        language = "en-US"

        async def _get(self, path, *, operation, params):
            if path == "/v1/catalog/us/songs/123":
                return {"data": [{
                    "id": "123",
                    "attributes": {"name": "Song"},
                    "relationships": {
                        "albums": {"data": [{
                            "id": "album-88",
                            "attributes": {"name": "Album", "trackCount": None},
                        }]}
                    },
                }]}
            if path == "/v1/catalog/us/albums/album-88":
                raise FakeApiError(404)
            raise AssertionError(f"Unexpected catalog request: {path} ({operation})")

    result = asyncio.run(catalog.fetch_song_metadata(FakeApi(), "123"))
    assert result is not None
    assert result["attributes"]["name"] == "Song"
    assert result["relationships"]["albums"]["data"][0]["id"] == "album-88"


def test_private_credits_endpoint_http_404_falls_back_to_standard_song_resource(monkeypatch):
    import gamdl_credits_refresh.catalog as catalog

    monkeypatch.setattr(catalog, "GamdlApiResponseError", FakeApiError)
    calls = []

    class FakeApi:
        storefront = "us"
        language = "en-US"

        async def _get(self, path, *, operation, params):
            calls.append((path, operation, params))
            if operation == "get_song_metadata_and_credits":
                raise FakeApiError(404)
            return {"data": [{"id": "999", "attributes": {"name": "Public fallback"}}]}

    result = asyncio.run(catalog.fetch_song_metadata(FakeApi(), "999"))
    assert result["attributes"]["name"] == "Public fallback"
    assert calls[1] == (
        "/v1/catalog/us/songs/999",
        "get_song_metadata_fallback",
        {"include[songs]": "albums,artists,composers,genres", "l": "en-US"},
    )


def test_equivalent_lookup_absence_is_not_reported_as_transport_failure(monkeypatch):
    import gamdl_credits_refresh.catalog as catalog

    monkeypatch.setattr(catalog, "GamdlApiResponseError", FakeApiError)

    class FakeApi:
        storefront = "us"
        language = "en-US"

        async def _get(self, _path, **_kwargs):
            raise FakeApiError(404)

    result = asyncio.run(catalog.fetch_song_metadata(FakeApi(), "not-in-us"))
    assert result is None


def test_album_response_is_enriched_and_cached_when_embedded_relationship_is_sparse():
    calls = []

    class FakeApi:
        storefront = "us"
        language = "en-US"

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
