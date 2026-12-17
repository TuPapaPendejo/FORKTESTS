"""Command-line interface for the unified M4A metadata refresh workflow."""

from __future__ import annotations

import argparse
import asyncio
import os
import tempfile
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from . import __version__
from .core import MetadataRefreshResult, refresh_directory

DEFAULT_FOLDER = Path(r"D:\Pruebas")
ERROR_LOG_NAME = "gamdl-metadata-refresh-errors.log"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gamdl-metadata-refresh",
        description=(
            "Refresh synchronized LRC lyrics and Apple Music catalog metadata "
            "and View Credits in existing M4A files. One scan and one cnID read "
            "per file; no audio download or re-encoding."
        ),
    )
    parser.add_argument("--folder", type=Path, default=DEFAULT_FOLDER, help=f"Folder to scan (default: {DEFAULT_FOLDER})")
    parser.add_argument("--browse", action="store_true", help="Open the existing Lyrics Refresh folder picker")
    parser.add_argument("--config", type=Path, help="Gamdl YAML config path; defaults to GAMDL_CONFIG or ~/.gamdl/config.yml")
    parser.add_argument("--no-recursive", action="store_true", help="Scan only the selected folder")
    parser.add_argument("--apply", action="store_true", help="Write changes; without this option, preview only")
    parser.add_argument("--overwrite-ttml", action="store_true", help="Replace an existing TTML sidecar when applying")
    parser.add_argument("--overwrite-existing", action="store_true", help="Replace existing catalog/credit atoms (requires --apply)")
    parser.add_argument("--limit", type=int, help="Process at most N M4A files")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _choose_folder(initial: Path) -> Path | None:
    """Reuse the maintained folder picker from Lyrics Refresh."""
    from gamdl_lyrics_refresh.cli import _choose_folder as choose_folder
    return choose_folder(initial)


def _write_error_log(results: list[MetadataRefreshResult], folder: Path) -> Path | None:
    """Write combined per-file failures atomically into the selected root."""
    root = Path(folder).expanduser().resolve()
    log_path = root / ERROR_LOG_NAME
    errors = [result for result in results if result.has_errors]
    if not errors:
        log_path.unlink(missing_ok=True)
        return None

    lines = [
        "Gamdl Metadata Refresh - per-file error report",
        f"Generated: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        "",
    ]
    for item in errors:
        lines.append(f"File: {item.path.resolve()}")
        for label, result in (("Lyrics", item.lyrics), ("Credits", item.credits)):
            if result.status == "error":
                lines.extend((f"[{label} ERROR]", f"Detail: {result.detail}"))
        lines.append("")

    root.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(
        prefix=".gamdl-metadata-errors-", suffix=".tmp", dir=root
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write("\n".join(lines))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, log_path)
    finally:
        temporary.unlink(missing_ok=True)
    return log_path


def _print_results(results: list[MetadataRefreshResult], *, folder: Path, apply: bool) -> None:
    print(f"\nFolder: {folder.resolve()}")
    print("Mode: " + ("APPLY" if apply else "PREVIEW (no files changed)"))
    print("-" * 100)
    for item in results:
        print(f"[{item.path}]")
        if item.catalog_id:
            print(f"  Catalog ID: {item.catalog_id}")
        print(f"  Lyrics:  {item.lyrics.status.upper()} - {item.lyrics.detail}")
        if item.lyrics.ttml_action != "not_attempted":
            print(f"    TTML: {item.lyrics.ttml_action}")
        if item.lyrics.embedded_action != "not_attempted":
            print(f"    LRC:  {item.lyrics.embedded_action}")
        print(f"  Credits: {item.credits.status.upper()} - {item.credits.detail}")
        if item.credits.atoms:
            print("    Atoms: " + ", ".join(item.credits.atoms))

    lyric_counts = Counter(item.lyrics.status for item in results)
    credit_counts = Counter(item.credits.status for item in results)
    print("-" * 100)
    print(f"Files processed: {len(results)}")
    print("Lyrics: " + (", ".join(f"{key}={value}" for key, value in sorted(lyric_counts.items())) or "none"))
    print("Credits: " + (", ".join(f"{key}={value}" for key, value in sorted(credit_counts.items())) or "none"))


async def _run(args: argparse.Namespace) -> int:
    folder = args.folder.expanduser()
    if args.browse:
        try:
            selected = _choose_folder(folder)
        except RuntimeError as exc:
            print(f"Folder picker error: {exc}", file=sys.stderr)
            return 2
        if selected is None:
            print("Folder selection cancelled; nothing was changed.")
            return 0
        folder = selected

    if args.overwrite_existing and not args.apply:
        print("Error: --overwrite-existing requires --apply.", file=sys.stderr)
        return 2
    if args.limit is not None and args.limit < 1:
        print("Error: --limit must be greater than zero.", file=sys.stderr)
        return 2
    if not folder.is_dir():
        print(f"Error: folder does not exist or is not a directory: {folder}", file=sys.stderr)
        return 2

    # Keep Lyrics Refresh's existing authentication policy and reuse its client
    # for Credits' catalog-only requests. Credits keeps its explicit us/en-US URL.
    try:
        from gamdl_lyrics_refresh.auth import create_apple_music_api
        api = await create_apple_music_api(args.config)
    except Exception as exc:
        print(f"Apple Music authentication/configuration failed ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 2

    try:
        from gamdl_credits_refresh.catalog import AppleMusicMetadataFetcher
        from gamdl_credits_refresh.writer import Mp4TagWriter
        from gamdl_lyrics_refresh.gamdl_adapter import AppleMusicLyricsFetcher, GamdlMp4TagWriter

        metadata_writer = Mp4TagWriter()
        results = await refresh_directory(
            folder,
            fetch_lyrics=AppleMusicLyricsFetcher(api),
            tag_lyrics=GamdlMp4TagWriter(),
            fetch_metadata=AppleMusicMetadataFetcher(api),
            write_tags=lambda path, updates, overwrite_existing=False: metadata_writer.write(
                path, updates, overwrite_existing=overwrite_existing
            ),
            apply=args.apply,
            recursive=not args.no_recursive,
            overwrite_ttml=args.overwrite_ttml,
            overwrite_existing=args.overwrite_existing,
            limit=args.limit,
        )
    finally:
        await api.aclose()

    _print_results(results, folder=folder, apply=args.apply)
    try:
        log_path = _write_error_log(results, folder)
    except OSError as exc:
        log_path = None
        print(f"Could not write per-file error log: {type(exc).__name__}: {exc}", file=sys.stderr)
    if log_path is not None:
        print(f"\nPer-file error log: {log_path}")
    if not args.apply:
        print("\nPreview only. Re-run with --apply to write changes.")
    return 1 if any(item.has_errors for item in results) else 0


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()
    if args.overwrite_existing and not args.apply:
        parser.error("--overwrite-existing requires --apply")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be greater than zero")
    try:
        return asyncio.run(_run(args))
    except KeyboardInterrupt:
        print("\nCancelled by user.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"Fatal error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
