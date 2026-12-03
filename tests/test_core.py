from __future__ import annotations

from pathlib import Path

import pytest

from gamdl_lyrics_refresh.core import read_catalog_id, refresh_directory, refresh_file, scan_m4a_files


class FakeNative:
    def __init__(self, tags=None, error=None):
        self.tags = tags or {}
        self.error = error

    def read_mp4_organize_tags(self, path: str):
        if self.error:
            raise self.error
        return self.tags


class FakeLyrics:
    def __init__(self, raw: str, *, synced: bool = True, lrc: str | None = None):
        self.source_ttml = raw
        self.is_synced = synced
        self._lrc = lrc or "[00:01.00]Test lyric"

    def to_ttml(self) -> str:
        return self.source_ttml

    def render(self, _format) -> str:
        if not self.is_synced:
            raise ValueError("not synchronized")
        return self._lrc


def fake_parser(raw: str) -> FakeLyrics:
    if "INVALID" in raw:
        raise ValueError("invalid TTML")
    return FakeLyrics(raw, synced="UNSYNCED" not in raw)


def fake_renderer(lyrics: FakeLyrics) -> str:
    return lyrics.render("lrc")


def test_scan_m4a_files_is_recursive_by_default_and_case_insensitive(tmp_path: Path):
    (tmp_path / "one.m4a").write_bytes(b"a")
    (tmp_path / "two.M4A").write_bytes(b"b")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "three.m4a").write_bytes(b"c")
    (sub / "ignore.mp3").write_bytes(b"d")

    assert scan_m4a_files(tmp_path) == [
        tmp_path / "one.m4a",
        tmp_path / "sub" / "three.m4a",
        tmp_path / "two.M4A",
    ]
    assert scan_m4a_files(tmp_path, recursive=False) == [
        tmp_path / "one.m4a",
        tmp_path / "two.M4A",
    ]


def test_read_catalog_id_uses_gamdl_title_id_without_truncating_large_ids(tmp_path: Path):
    audio = tmp_path / "track.m4a"
    audio.write_bytes(b"placeholder")
    native = FakeNative({"title_id": 6805195215})

    assert read_catalog_id(audio, native=native) == "6805195215"


def test_missing_catalog_id_does_not_request_or_write_anything(tmp_path: Path):
    audio = tmp_path / "track.m4a"
    audio.write_bytes(b"placeholder")
    calls = []
    tags = []

    async def fetch(_catalog_id):
        calls.append(_catalog_id)
        return FakeLyrics("<tt>lyrics</tt>")

    result = __import__("asyncio").run(
        refresh_file(
            audio,
            fetch_lyrics=fetch,
            tag_lyrics=lambda path, lyric: tags.append((path, lyric)),
            apply=True,
            native=FakeNative(),
            parse_ttml=fake_parser,
            render_lrc=fake_renderer,
        )
    )

    assert result.status == "missing_catalog_id"
    assert calls == []
    assert tags == []
    assert not audio.with_suffix(".ttml").exists()


def test_existing_synced_ttml_is_reused_and_embedded_without_network(tmp_path: Path):
    audio = tmp_path / "track.m4a"
    audio.write_bytes(b"placeholder")
    sidecar = audio.with_suffix(".ttml")
    sidecar.write_text("<tt>LOCAL TIMED</tt>", encoding="utf-8")
    calls = []
    tags = []

    async def fetch(_catalog_id):
        calls.append(_catalog_id)
        return FakeLyrics("<tt>REMOTE</tt>")

    result = __import__("asyncio").run(
        refresh_file(
            audio,
            fetch_lyrics=fetch,
            tag_lyrics=lambda path, lyric: tags.append((path, lyric)),
            apply=True,
            native=FakeNative({"title_id": "123456789"}),
            parse_ttml=fake_parser,
            render_lrc=fake_renderer,
        )
    )

    assert result.status == "updated"
    assert result.catalog_id == "123456789"
    assert calls == []
    assert tags == [(audio, "[00:01.00]Test lyric")]
    assert sidecar.read_text(encoding="utf-8") == "<tt>LOCAL TIMED</tt>"


def test_missing_ttml_is_saved_and_lrc_is_embedded(tmp_path: Path):
    audio = tmp_path / "track.m4a"
    audio.write_bytes(b"placeholder")
    calls = []
    tags = []

    async def fetch(catalog_id):
        calls.append(catalog_id)
        return FakeLyrics("<tt>REMOTE TIMED</tt>", lrc="[00:02.50]Remote lyric")

    result = __import__("asyncio").run(
        refresh_file(
            audio,
            fetch_lyrics=fetch,
            tag_lyrics=lambda path, lyric: tags.append((path, lyric)),
            apply=True,
            native=FakeNative({"title_id": "42"}),
            parse_ttml=fake_parser,
            render_lrc=fake_renderer,
        )
    )

    assert result.status == "updated"
    assert calls == ["42"]
    assert audio.with_suffix(".ttml").read_text(encoding="utf-8") == "<tt>REMOTE TIMED</tt>"
    assert tags == [(audio, "[00:02.50]Remote lyric")]


def test_dry_run_does_not_change_m4a_or_create_ttml(tmp_path: Path):
    audio = tmp_path / "track.m4a"
    original = b"audio bytes must remain unchanged"
    audio.write_bytes(original)
    tags = []

    async def fetch(_catalog_id):
        return FakeLyrics("<tt>REMOTE TIMED</tt>")

    result = __import__("asyncio").run(
        refresh_file(
            audio,
            fetch_lyrics=fetch,
            tag_lyrics=lambda path, lyric: tags.append((path, lyric)),
            apply=False,
            native=FakeNative({"title_id": "42"}),
            parse_ttml=fake_parser,
            render_lrc=fake_renderer,
        )
    )

    assert result.status == "planned"
    assert audio.read_bytes() == original
    assert not audio.with_suffix(".ttml").exists()
    assert tags == []


def test_unsynchronized_lyrics_can_be_archived_but_are_not_embedded(tmp_path: Path):
    audio = tmp_path / "track.m4a"
    audio.write_bytes(b"placeholder")
    tags = []

    async def fetch(_catalog_id):
        return FakeLyrics("<tt>UNSYNCED</tt>", synced=False)

    result = __import__("asyncio").run(
        refresh_file(
            audio,
            fetch_lyrics=fetch,
            tag_lyrics=lambda path, lyric: tags.append((path, lyric)),
            apply=True,
            native=FakeNative({"title_id": "42"}),
            parse_ttml=fake_parser,
            render_lrc=fake_renderer,
        )
    )

    assert result.status == "unsynchronized"
    assert audio.with_suffix(".ttml").read_text(encoding="utf-8") == "<tt>UNSYNCED</tt>"
    assert tags == []


def test_existing_ttml_is_not_overwritten_by_default(tmp_path: Path):
    audio = tmp_path / "track.m4a"
    audio.write_bytes(b"placeholder")
    sidecar = audio.with_suffix(".ttml")
    sidecar.write_text("INVALID OLD TTML", encoding="utf-8")
    tags = []

    async def fetch(_catalog_id):
        return FakeLyrics("<tt>NEW TIMED</tt>")

    result = __import__("asyncio").run(
        refresh_file(
            audio,
            fetch_lyrics=fetch,
            tag_lyrics=lambda path, lyric: tags.append((path, lyric)),
            apply=True,
            native=FakeNative({"title_id": "42"}),
            parse_ttml=fake_parser,
            render_lrc=fake_renderer,
        )
    )

    assert result.status == "updated"
    assert sidecar.read_text(encoding="utf-8") == "INVALID OLD TTML"
    assert tags == [(audio, "[00:01.00]Test lyric")]


def test_overwrite_ttml_requires_explicit_flag(tmp_path: Path):
    audio = tmp_path / "track.m4a"
    audio.write_bytes(b"placeholder")
    sidecar = audio.with_suffix(".ttml")
    sidecar.write_text("INVALID OLD TTML", encoding="utf-8")

    async def fetch(_catalog_id):
        return FakeLyrics("<tt>NEW TIMED</tt>")

    result = __import__("asyncio").run(
        refresh_file(
            audio,
            fetch_lyrics=fetch,
            tag_lyrics=lambda _path, _lyric: None,
            apply=True,
            overwrite_ttml=True,
            native=FakeNative({"title_id": "42"}),
            parse_ttml=fake_parser,
            render_lrc=fake_renderer,
        )
    )

    assert result.status == "updated"
    assert sidecar.read_text(encoding="utf-8") == "<tt>NEW TIMED</tt>"


def test_invalid_local_ttml_falls_back_to_apple_without_replacing_it(tmp_path: Path):
    audio = tmp_path / "track.m4a"
    audio.write_bytes(b"placeholder")
    sidecar = audio.with_suffix(".ttml")
    sidecar.write_text("LOCAL TTML", encoding="utf-8")
    calls = []
    tags = []

    def broken_parser(_raw):
        raise RuntimeError("Gamdl parser error")

    async def fetch(catalog_id):
        calls.append(catalog_id)
        return FakeLyrics("<tt>REMOTE TIMED</tt>")

    result = __import__("asyncio").run(
        refresh_file(
            audio,
            fetch_lyrics=fetch,
            tag_lyrics=lambda path, lyric: tags.append((path, lyric)),
            apply=True,
            native=FakeNative({"title_id": "42"}),
            parse_ttml=broken_parser,
            render_lrc=fake_renderer,
        )
    )

    assert result.status == "updated"
    assert calls == ["42"]
    assert sidecar.read_text(encoding="utf-8") == "LOCAL TTML"
    assert tags == [(audio, "[00:01.00]Test lyric")]


def test_optional_native_title_id_fallback_is_supported(tmp_path: Path):
    audio = tmp_path / "track.m4a"
    audio.write_bytes(b"placeholder")

    class FallbackNative:
        def read_mp4_organize_tags(self, _path):
            raise ValueError("unusual MP4 metadata")

        def read_mp4_title_id(self, _path):
            return "6805195215"

    assert read_catalog_id(audio, native=FallbackNative()) == "6805195215"


def test_metadata_reader_failure_is_recorded_as_a_file_error(tmp_path: Path):
    audio = tmp_path / "locked.m4a"
    audio.write_bytes(b"placeholder")

    class BrokenNative:
        def read_mp4_organize_tags(self, _path: str):
            raise PermissionError("file is locked")

    async def fetch(_catalog_id: str):
        pytest.fail("A failed metadata read must not trigger a lyrics request")

    results = __import__("asyncio").run(
        refresh_directory(
            tmp_path,
            fetch_lyrics=fetch,
            tag_lyrics=lambda _path, _lyric: None,
            apply=False,
            native=BrokenNative(),
        )
    )

    assert len(results) == 1
    assert results[0].status == "error"
    assert "PermissionError" in results[0].detail

def test_lrc_render_failure_is_reported_as_error(tmp_path: Path):
    audio = tmp_path / "track.m4a"
    audio.write_bytes(b"placeholder")
    tags = []

    async def fetch(_catalog_id):
        return FakeLyrics("<tt>REMOTE TIMED</tt>")

    def broken_renderer(_lyrics):
        raise RuntimeError("renderer failed")

    result = __import__("asyncio").run(
        refresh_file(
            audio,
            fetch_lyrics=fetch,
            tag_lyrics=lambda path, lyric: tags.append((path, lyric)),
            apply=True,
            native=FakeNative({"title_id": "42"}),
            parse_ttml=fake_parser,
            render_lrc=broken_renderer,
        )
    )

    assert result.status == "error"
    assert result.embedded_action == "failed"
    assert tags == []
