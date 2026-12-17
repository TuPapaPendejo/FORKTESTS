from __future__ import annotations

import asyncio
from pathlib import Path

from gamdl_credits_refresh.core import read_catalog_id, scan_m4a_files, update_directory, update_file


class FakeNative:
    def __init__(self, value):
        self.value = value

    def read_mp4_organize_tags(self, _path):
        return {"title_id": self.value}


def test_catalog_id_reads_long_ids_and_rejects_bool(tmp_path: Path):
    audio = tmp_path / "song.m4a"
    audio.write_bytes(b"fixture")
    assert read_catalog_id(audio, native=FakeNative(6805195215)) == "6805195215"
    assert read_catalog_id(audio, native=FakeNative(True)) is None


def test_scans_m4a_recursively_in_stable_order(tmp_path: Path):
    (tmp_path / "z.M4A").write_bytes(b"a")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "a.m4a").write_bytes(b"b")
    (tmp_path / "ignore.mp3").write_bytes(b"c")
    assert scan_m4a_files(tmp_path) == [sub / "a.m4a", tmp_path / "z.M4A"]


def test_preview_does_not_call_writer_or_change_audio(tmp_path: Path):
    audio = tmp_path / "song.m4a"
    audio.write_bytes(b"audio bytes unchanged")
    calls = []

    async def fetch(_catalog_id):
        return {"id": "123", "attributes": {"name": "Song", "artistName": "Artist"}}

    result = asyncio.run(update_file(
        audio,
        fetch_metadata=fetch,
        write_tags=lambda *_args, **_kwargs: calls.append("write") or ["\xa9nam"],
        apply=False,
        native=FakeNative("123"),
    ))
    assert result.status == "planned"
    assert calls == []
    assert audio.read_bytes() == b"audio bytes unchanged"


def test_apply_adds_only_missing_atoms_and_continues_after_file_error(tmp_path: Path):
    good = tmp_path / "good.m4a"
    bad = tmp_path / "bad.m4a"
    good.write_bytes(b"good")
    bad.write_bytes(b"bad")

    async def fetch(catalog_id):
        if catalog_id == "999":
            raise RuntimeError("catalog unavailable")
        return {"id": catalog_id, "attributes": {"name": "Song"}}

    def native_for_path(path):
        return FakeNative("123" if Path(path).name == "good.m4a" else "999")

    class Native:
        def read_mp4_organize_tags(self, path):
            return native_for_path(path).read_mp4_organize_tags(path)

    writes = []
    results = asyncio.run(update_directory(
        tmp_path,
        fetch_metadata=fetch,
        write_tags=lambda path, updates, overwrite_existing=False: writes.append((path, updates, overwrite_existing)) or ["\xa9nam"],
        apply=True,
        native=Native(),
    ))
    assert [r.status for r in results] == ["error", "updated"]
    assert len(writes) == 1
    assert writes[0][0] == good


def test_catalog_id_uses_native_fallback_after_primary_reader_failure(tmp_path: Path):
    audio = tmp_path / "song.m4a"
    audio.write_bytes(b"fixture")

    class Native:
        def read_mp4_organize_tags(self, _path):
            raise ValueError("unexpected metadata layout")

        def read_mp4_title_id(self, _path):
            return "6805195215"

    assert read_catalog_id(audio, native=Native()) == "6805195215"
