"""File discovery and safe lyrics-only updates for Gamdl-generated MP4 audio."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable

LyricsFetcher = Callable[[str], Awaitable[Any | None]]
LyricsTagger = Callable[[Path, str], None]
TtmlParser = Callable[[str], Any]
LrcRenderer = Callable[[Any], str]


@dataclass(frozen=True)
class RefreshResult:
    """Outcome for one M4A file."""

    path: Path
    catalog_id: str | None
    status: str
    detail: str
    ttml_action: str = "not_attempted"
    embedded_action: str = "not_attempted"


def scan_m4a_files(folder: Path, *, recursive: bool = True) -> list[Path]:
    """Return M4A files in stable, case-insensitive path order."""
    folder = Path(folder).expanduser()
    if not folder.exists():
        raise FileNotFoundError(f"Folder does not exist: {folder}")
    if not folder.is_dir():
        raise NotADirectoryError(f"Not a folder: {folder}")

    candidates = folder.rglob("*") if recursive else folder.iterdir()
    files = [
        path
        for path in candidates
        if path.is_file() and path.suffix.lower() == ".m4a"
    ]
    return sorted(files, key=lambda item: str(item).casefold())


def _default_native() -> Any:
    try:
        from gamdl import _native
    except ImportError as exc:  # pragma: no cover - exercised in real installation
        raise RuntimeError(
            "Gamdl's native extension is unavailable. Install the project with uv sync."
        ) from exc
    return _native


def _normalise_catalog_id(value: object) -> str | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value) if value > 0 else None
    if isinstance(value, str):
        candidate = value.strip()
        return candidate if candidate.isascii() and candidate.isdecimal() and int(candidate) > 0 else None
    return None


def read_catalog_id(path: Path, *, native: Any | None = None) -> str | None:
    """Read the Apple catalog ``cnID``/Gamdl ``title_id`` from an M4A file.

    Gamdl's native MP4 reader preserves identifiers larger than 32 bits. The
    fallback reader is used only when a particular Gamdl build exposes it.
    """
    native = native if native is not None else _default_native()
    reader_error: Exception | None = None
    try:
        tags = native.read_mp4_organize_tags(str(path))
        if isinstance(tags, dict):
            catalog_id = _normalise_catalog_id(tags.get("title_id"))
            if catalog_id:
                return catalog_id
    except Exception as exc:
        # A fallback may still be able to inspect the cnID atom in a damaged or
        # unusual metadata layout. Never infer an ID from the filename.
        reader_error = exc

    fallback = getattr(native, "read_mp4_title_id", None)
    if callable(fallback):
        try:
            catalog_id = _normalise_catalog_id(fallback(str(path)))
        except Exception as exc:
            if reader_error is not None:
                raise RuntimeError(
                    "Gamdl MP4 metadata readers failed: "
                    f"{type(reader_error).__name__} in the primary reader and "
                    f"{type(exc).__name__} in the fallback reader."
                ) from exc
            raise RuntimeError(
                f"Gamdl fallback MP4 metadata reader failed ({type(exc).__name__})."
            ) from exc
        if catalog_id:
            return catalog_id
        if reader_error is not None:
            raise RuntimeError(
                "Gamdl primary MP4 metadata reader failed "
                f"({type(reader_error).__name__}) and the fallback returned no catalog ID."
            ) from reader_error
        return None

    if reader_error is not None:
        raise RuntimeError(
            f"Gamdl native MP4 metadata reader failed ({type(reader_error).__name__}): "
            f"{reader_error}"
        ) from reader_error
    return None


def _default_ttml_parser(raw: str) -> Any:
    from gamdl.media.song.lyrics import Lyrics

    return Lyrics.from_ttml(raw)


def _default_lrc_renderer(lyrics: Any) -> str:
    from gamdl.media.song.lyrics import LyricsFormat

    # Keep this strict: the embedded metadata must not silently degrade to
    # plain, unsynchronized text when Apple returns TTML without line timings.
    return lyrics.render(LyricsFormat.LRC)


def _atomic_write_text(path: Path, contents: str, *, overwrite: bool) -> str:
    """Write UTF-8 text through a same-directory temporary file.

    New sidecars are published without replacing a file created concurrently.
    Existing files are replaced only when the caller explicitly opted in.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())

        if overwrite:
            os.replace(temporary, path)
            return "replaced"

        try:
            # os.link is atomic and fails rather than replacing an existing file.
            os.link(temporary, path)
            return "created"
        except FileExistsError:
            return "exists"
        except OSError:
            # Some filesystems do not support hard links. Use exclusive create
            # as a non-overwriting fallback; the TTML payload is small.
            try:
                with path.open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(contents)
                    stream.flush()
                    os.fsync(stream.fileno())
                return "created"
            except FileExistsError:
                return "exists"
    finally:
        temporary.unlink(missing_ok=True)


def _is_synced(lyrics: Any) -> bool:
    return bool(getattr(lyrics, "is_synced", False))


def _to_ttml(lyrics: Any) -> str | None:
    try:
        value = lyrics.to_ttml()
    except Exception:
        return None
    return value if isinstance(value, str) and value.strip() else None


async def refresh_file(
    path: Path,
    *,
    fetch_lyrics: LyricsFetcher,
    tag_lyrics: LyricsTagger,
    apply: bool,
    overwrite_ttml: bool = False,
    native: Any | None = None,
    catalog_id: str | None = None,
    parse_ttml: TtmlParser | None = None,
    render_lrc: LrcRenderer | None = None,
) -> RefreshResult:
    """Update only the embedded lyrics tag and create a missing TTML sidecar.

    The audio samples are never requested, decoded, downloaded, or rewritten by
    this function. ``fetch_lyrics`` receives the numeric Apple catalog ID read
    from the file's ``cnID`` atom.
    """
    path = Path(path)
    if path.suffix.lower() != ".m4a":
        raise ValueError(f"Only .m4a files are supported: {path}")
    if not path.is_file():
        raise FileNotFoundError(f"Audio file not found: {path}")

    catalog_id = catalog_id if catalog_id is not None else read_catalog_id(path, native=native)
    if catalog_id is None:
        return RefreshResult(
            path,
            None,
            "missing_catalog_id",
            "No numeric Apple catalog ID (cnID/title_id) was found; file was not modified.",
        )

    parse = parse_ttml or _default_ttml_parser
    render = render_lrc or _default_lrc_renderer
    sidecar = path.with_suffix(".ttml")
    local_lyrics = None
    local_ttml_valid = False

    if sidecar.is_file() and not overwrite_ttml:
        try:
            local_lyrics = parse(sidecar.read_text(encoding="utf-8-sig"))
            local_ttml_valid = True
        except Exception:
            # An invalid local TTML is not fatal; try Apple's catalog endpoint.
            local_lyrics = None

    # Reuse an already-synchronized TTML sidecar. Otherwise ask Apple through
    # Gamdl's catalog API; no Downloader or media-stream API is involved.
    lyrics = local_lyrics if local_lyrics is not None and _is_synced(local_lyrics) else None
    if lyrics is None:
        remote_lyrics = await fetch_lyrics(catalog_id)
        if remote_lyrics is not None:
            lyrics = remote_lyrics
        elif local_lyrics is not None:
            lyrics = local_lyrics

    if lyrics is None:
        return RefreshResult(
            path,
            catalog_id,
            "lyrics_unavailable",
            "Apple Music returned no lyrics for this catalog ID; file was not modified.",
            ttml_action=("exists" if sidecar.is_file() else "not_available"),
        )

    ttml_action = "not_available"
    ttml = _to_ttml(lyrics)
    if ttml is not None:
        if sidecar.is_file() and not overwrite_ttml:
            ttml_action = "exists" if local_ttml_valid else "preserved_existing_invalid"
        elif apply:
            write_action = _atomic_write_text(sidecar, ttml, overwrite=overwrite_ttml)
            ttml_action = (
                "created" if write_action == "created" else
                "replaced" if write_action == "replaced" else
                "exists"
            )
        else:
            ttml_action = "would_replace" if sidecar.exists() else "would_create"

    if not _is_synced(lyrics):
        return RefreshResult(
            path,
            catalog_id,
            "unsynchronized",
            "TTML was available, but it contains no line-level timestamps; LRC was not embedded.",
            ttml_action=ttml_action,
            embedded_action="not_synchronized",
        )

    try:
        lrc = render(lyrics)
    except Exception as exc:
        return RefreshResult(
            path,
            catalog_id,
            "error",
            f"Gamdl could not render synchronized LRC ({type(exc).__name__}); M4A was not modified.",
            ttml_action=ttml_action,
            embedded_action="failed",
        )
    if not isinstance(lrc, str) or not lrc.strip():
        return RefreshResult(
            path,
            catalog_id,
            "error",
            "The LRC renderer returned empty content; M4A was not modified.",
            ttml_action=ttml_action,
            embedded_action="failed",
        )

    if not apply:
        return RefreshResult(
            path,
            catalog_id,
            "planned",
            "Synchronized LRC is available; preview only, no files were changed.",
            ttml_action=ttml_action,
            embedded_action="would_write",
        )

    tag_lyrics(path, lrc)
    return RefreshResult(
        path,
        catalog_id,
        "updated",
        "Synchronized LRC was written to the M4A lyrics metadata tag.",
        ttml_action=ttml_action,
        embedded_action="written",
    )


async def refresh_directory(
    folder: Path,
    *,
    fetch_lyrics: LyricsFetcher,
    tag_lyrics: LyricsTagger,
    apply: bool,
    recursive: bool = True,
    overwrite_ttml: bool = False,
    limit: int | None = None,
    native: Any | None = None,
    parse_ttml: TtmlParser | None = None,
    render_lrc: LrcRenderer | None = None,
) -> list[RefreshResult]:
    """Process a directory sequentially and retain per-file failures."""
    files = scan_m4a_files(folder, recursive=recursive)
    if limit is not None:
        if limit < 1:
            raise ValueError("limit must be greater than zero")
        files = files[:limit]

    results: list[RefreshResult] = []
    for path in files:
        try:
            result = await refresh_file(
                path,
                fetch_lyrics=fetch_lyrics,
                tag_lyrics=tag_lyrics,
                apply=apply,
                overwrite_ttml=overwrite_ttml,
                native=native,
                parse_ttml=parse_ttml,
                render_lrc=render_lrc,
            )
        except Exception as exc:  # one malformed file must not stop the batch
            result = RefreshResult(
                path,
                None,
                "error",
                f"{type(exc).__name__}: {exc}",
            )
        results.append(result)
    return results
