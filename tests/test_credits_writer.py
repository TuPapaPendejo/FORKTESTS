from __future__ import annotations

from pathlib import Path

from mutagen.mp4 import MP4FreeForm

from gamdl_credits_refresh.writer import Mp4TagWriter


class FakeAudio:
    def __init__(self, _path):
        self.tags = {"\xa9nam": ["Existing title"]}
        self.saved = False

    def add_tags(self):
        self.tags = {}

    def save(self):
        self.saved = True


class FakeFactory:
    def __init__(self):
        self.audio = None

    def __call__(self, path):
        self.audio = FakeAudio(path)
        return self.audio


def test_writer_preserves_existing_tags_and_adds_standard_and_freeform_atoms(tmp_path: Path):
    file = tmp_path / "song.m4a"
    file.write_bytes(b"fixture")
    factory = FakeFactory()
    writer = Mp4TagWriter(mp4_factory=factory)
    changed = writer.write(file, {
        "\xa9nam": "Replacement title",
        "\xa9ART": "Artist",
        "----:com.apple.iTunes:Producer": "Producer One, Producer Two",
        "trkn": (2, 10),
        "cpil": False,
        "pgap": True,
    })
    assert "\xa9nam" not in changed
    assert factory.audio.tags["\xa9nam"] == ["Existing title"]
    assert factory.audio.tags["\xa9ART"] == ["Artist"]
    assert factory.audio.tags["trkn"] == [(2, 10)]
    assert factory.audio.tags["cpil"] is False
    assert factory.audio.tags["pgap"] is True
    freeform = factory.audio.tags["----:com.apple.iTunes:Producer"]
    assert all(isinstance(item, MP4FreeForm) for item in freeform)
    assert [bytes(item).decode("utf-8") for item in freeform] == ["Producer One, Producer Two"]
    assert factory.audio.saved


def test_writer_requires_explicit_overwrite_and_does_not_save_empty_changes(tmp_path: Path):
    file = tmp_path / "song.m4a"
    file.write_bytes(b"fixture")
    factory = FakeFactory()
    writer = Mp4TagWriter(mp4_factory=factory)
    changed = writer.write(file, {"\xa9nam": "Replacement"}, overwrite_existing=True)
    assert changed == ["\xa9nam"]
    assert factory.audio.tags["\xa9nam"] == ["Replacement"]
    assert factory.audio.saved

    factory = FakeFactory()
    changed = Mp4TagWriter(mp4_factory=factory).write(file, {"\xa9nam": "Replacement"})
    assert changed == []
    assert not factory.audio.saved
