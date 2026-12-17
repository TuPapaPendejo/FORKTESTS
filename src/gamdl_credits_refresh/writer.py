"""Conservative Mutagen-based MP4 atom writer for missing metadata only."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mutagen.mp4 import MP4, MP4FreeForm


class Mp4TagWriter:
    """Write only supplied atoms; preserve all other tags and audio samples."""

    def __init__(self, mp4_factory=MP4) -> None:
        self._mp4_factory = mp4_factory

    @staticmethod
    def _is_missing(value: Any) -> bool:
        if value is None:
            return True
        if isinstance(value, (list, tuple)):
            return len(value) == 0 or all(v is None or v == "" for v in value)
        return value == ""

    @staticmethod
    def _mutagen_value(atom: str, value: Any) -> Any:
        if atom.startswith("----:com.apple.iTunes:"):
            values = value if isinstance(value, list) else [value]
            return [MP4FreeForm(str(item).encode("utf-8")) for item in values if str(item).strip()]
        if atom in {"trkn", "disk"}:
            if isinstance(value, tuple):
                return [value]
            return value
        if atom == "\xa9gen":
            return value if isinstance(value, list) else [value]
        if atom in {"cpil", "pgap"}:
            return bool(value)
        if atom in {"rtng", "stik", "cnID", "atID", "plID", "cmID", "geID", "sfID", "\xa9mvi", "\xa9mvc"}:
            return [int(value)]
        return [value] if not isinstance(value, list) else value

    def write(self, path: Path, updates: dict[str, Any], *, overwrite_existing: bool = False) -> list[str]:
        """Write and save missing target atoms; return the atom names changed."""
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(path)
        audio = self._mp4_factory(str(path))
        if audio.tags is None:
            audio.add_tags()
        changed: list[str] = []
        for atom, raw_value in updates.items():
            if self._is_missing(raw_value):
                continue
            current = audio.tags.get(atom)
            if not overwrite_existing and not self._is_missing(current):
                continue
            value = self._mutagen_value(atom, raw_value)
            if value is None or (isinstance(value, (list, tuple)) and not value):
                continue
            audio.tags[atom] = value
            changed.append(atom)
        if changed:
            audio.save()
        return changed
