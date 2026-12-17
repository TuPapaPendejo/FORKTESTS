"""Single-scan orchestration for lyrics and Apple Music metadata refresh."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable

from gamdl_credits_refresh.core import CreditsResult, update_file
from gamdl_credits_refresh.metadata import build_tag_updates
from gamdl_lyrics_refresh.core import RefreshResult, read_catalog_id, refresh_file, scan_m4a_files

LyricsFetcher = Callable[[str], Awaitable[Any | None]]
LyricsTagger = Callable[[Path, str], None]
MetadataFetcher = Callable[[str], Awaitable[dict[str, Any] | None]]
TagWriter = Callable[..., list[str]]


@dataclass(frozen=True)
class MetadataRefreshResult:
    """Combined outcome for both operations on one M4A file."""

    path: Path
    catalog_id: str | None
    lyrics: RefreshResult
    credits: CreditsResult

    @property
    def has_errors(self) -> bool:
        return self.lyrics.status == "error" or self.credits.status == "error"


def _missing_id_result(path: Path) -> MetadataRefreshResult:
    detail = (
        "No numeric Apple catalog ID (cnID/title_id) was found; "
        "neither operation requested catalog data or modified the file."
    )
    return MetadataRefreshResult(
        path,
        None,
        RefreshResult(path, None, "missing_catalog_id", detail),
        CreditsResult(path, None, "missing_catalog_id", detail),
    )


def _read_error_result(path: Path, exc: Exception) -> MetadataRefreshResult:
    detail = f"{type(exc).__name__}: {exc}"
    return MetadataRefreshResult(
        path,
        None,
        RefreshResult(path, None, "error", f"Could not read cnID: {detail}"),
        CreditsResult(path, None, "error", f"Could not read cnID: {detail}"),
    )


async def refresh_directory(
    folder: Path,
    *,
    fetch_lyrics: LyricsFetcher,
    tag_lyrics: LyricsTagger,
    fetch_metadata: MetadataFetcher,
    write_tags: TagWriter,
    apply: bool,
    recursive: bool = True,
    overwrite_ttml: bool = False,
    overwrite_existing: bool = False,
    limit: int | None = None,
    native: Any | None = None,
    parse_ttml: Callable[[str], Any] | None = None,
    render_lrc: Callable[[Any], str] | None = None,
    metadata_builder: Callable[..., dict[str, Any]] = build_tag_updates,
) -> list[MetadataRefreshResult]:
    """Scan once, read each valid cnID once, then invoke both established engines.

    The specialized engines retain their parsers, mappings, writers and
    preview/apply rules. A failure in one operation does not suppress the other.
    """
    files = scan_m4a_files(folder, recursive=recursive)
    if limit is not None:
        if limit < 1:
            raise ValueError("limit must be greater than zero")
        files = files[:limit]

    results: list[MetadataRefreshResult] = []
    for path in files:
        try:
            catalog_id = read_catalog_id(path, native=native)
        except Exception as exc:
            results.append(_read_error_result(path, exc))
            continue

        if catalog_id is None:
            results.append(_missing_id_result(path))
            continue

        # Preserve writer order: Gamdl updates only ©lyr; Mutagen then writes
        # only catalog/credit atoms and leaves the lyrics atom untouched.
        try:
            lyrics_result = await refresh_file(
                path,
                fetch_lyrics=fetch_lyrics,
                tag_lyrics=tag_lyrics,
                apply=apply,
                overwrite_ttml=overwrite_ttml,
                native=native,
                catalog_id=catalog_id,
                parse_ttml=parse_ttml,
                render_lrc=render_lrc,
            )
        except Exception as exc:
            lyrics_result = RefreshResult(
                path,
                catalog_id,
                "error",
                f"{type(exc).__name__}: {exc}",
                embedded_action="failed",
            )

        try:
            credits_result = await update_file(
                path,
                fetch_metadata=fetch_metadata,
                write_tags=write_tags,
                apply=apply,
                overwrite_existing=overwrite_existing,
                native=native,
                catalog_id=catalog_id,
                metadata_builder=metadata_builder,
            )
        except Exception as exc:
            credits_result = CreditsResult(
                path, catalog_id, "error", f"{type(exc).__name__}: {exc}"
            )

        results.append(
            MetadataRefreshResult(path, catalog_id, lyrics_result, credits_result)
        )

    return results
