from __future__ import annotations

import asyncio
from pathlib import Path

from gamdl_metadata_refresh.core import refresh_directory


class FakeNative:
    def __init__(self, catalog_id: str | None):
        self.catalog_id = catalog_id
        self.reads = 0

    def read_mp4_organize_tags(self, _path: str):
        self.reads += 1
        return {"title_id": self.catalog_id} if self.catalog_id else {}


class FakeLyrics:
    is_synced = True

    def to_ttml(self) -> str:
        return "<tt>REMOTE TIMED</tt>"

    def render(self, _format) -> str:
        return "[00:01.00]Unified lyric"


def run_case(tmp_path: Path, native: FakeNative, *, apply: bool = False,
             fail_lyrics: bool = False, fail_credits: bool = False):
    audio = tmp_path / "track.m4a"
    audio.write_bytes(b"audio remains untouched")
    calls: list[tuple] = []

    async def fetch_lyrics(catalog_id: str):
        calls.append(("lyrics_fetch", catalog_id))
        if fail_lyrics:
            raise RuntimeError("lyrics endpoint unavailable")
        return FakeLyrics()

    async def fetch_metadata(catalog_id: str):
        calls.append(("credits_fetch", catalog_id))
        if fail_credits:
            raise RuntimeError("credits endpoint unavailable")
        return {"id": catalog_id, "attributes": {"name": "Unified song"}}

    def write_lyrics(path: Path, value: str):
        calls.append(("lyrics_write", path, value))

    def write_metadata(path: Path, updates: dict, overwrite_existing: bool = False):
        calls.append(("credits_write", path, updates, overwrite_existing))
        return ["©nam"]

    results = asyncio.run(refresh_directory(
        tmp_path,
        fetch_lyrics=fetch_lyrics,
        tag_lyrics=write_lyrics,
        fetch_metadata=fetch_metadata,
        write_tags=write_metadata,
        apply=apply,
        native=native,
        parse_ttml=lambda raw: FakeLyrics(),
        render_lrc=lambda lyrics: lyrics.render("lrc"),
    ))
    return audio, calls, results


def test_both_engines_reuse_one_catalog_id_read(tmp_path: Path):
    native = FakeNative("123456789")
    audio, calls, results = run_case(tmp_path, native, apply=True)

    assert len(results) == 1
    result = results[0]
    assert result.catalog_id == "123456789"
    assert result.lyrics.status == "updated"
    assert result.credits.status == "updated"
    assert native.reads == 1
    assert [call[0] for call in calls] == [
        "lyrics_fetch", "lyrics_write", "credits_fetch", "credits_write"
    ]
    assert audio.with_suffix(".ttml").read_text(encoding="utf-8") == "<tt>REMOTE TIMED</tt>"
    assert audio.read_bytes() == b"audio remains untouched"


def test_preview_does_not_write_anything(tmp_path: Path):
    native = FakeNative("456")
    audio, calls, results = run_case(tmp_path, native)

    assert results[0].lyrics.status == "planned"
    assert results[0].credits.status == "planned"
    assert native.reads == 1
    assert "lyrics_write" not in [call[0] for call in calls]
    assert "credits_write" not in [call[0] for call in calls]
    assert not audio.with_suffix(".ttml").exists()
    assert audio.read_bytes() == b"audio remains untouched"


def test_lyrics_failure_does_not_prevent_credits(tmp_path: Path):
    native = FakeNative("789")
    _audio, calls, results = run_case(tmp_path, native, fail_lyrics=True)
    assert results[0].lyrics.status == "error"
    assert results[0].credits.status == "planned"
    assert "credits_fetch" in [call[0] for call in calls]
    assert results[0].has_errors


def test_credits_failure_does_not_prevent_lyrics(tmp_path: Path):
    native = FakeNative("790")
    _audio, calls, results = run_case(tmp_path, native, fail_credits=True)
    assert results[0].lyrics.status == "planned"
    assert results[0].credits.status == "error"
    assert "lyrics_fetch" in [call[0] for call in calls]
    assert results[0].has_errors


def test_missing_id_skips_both_remote_operations(tmp_path: Path):
    native = FakeNative(None)
    _audio, calls, results = run_case(tmp_path, native, apply=True)
    assert results[0].lyrics.status == "missing_catalog_id"
    assert results[0].credits.status == "missing_catalog_id"
    assert native.reads == 1
    assert calls == []
    assert not results[0].has_errors
