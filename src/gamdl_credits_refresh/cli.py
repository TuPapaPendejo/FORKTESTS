"""Command-line interface for filling missing Apple Music M4A metadata."""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections import Counter
from pathlib import Path

from . import __version__
from .auth import create_apple_music_api
from .catalog import AppleMusicMetadataFetcher
from .core import CreditsResult, update_directory
from .writer import Mp4TagWriter

DEFAULT_FOLDER = Path(r"D:\Pruebas")
ERROR_LOG_NAME = "gamdl-credits-refresh-errors.log"


def _choose_folder(initial: Path) -> Path | None:
    """Use the folder dialog already maintained by the companion lyrics CLI."""
    from gamdl_lyrics_refresh.cli import _choose_folder as choose_existing

    return choose_existing(initial)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gamdl-credits-refresh",
        description=(
            "Fill missing Apple Music metadata and View Credits in existing "
            "Gamdl M4A files. Catalog metadata only; no audio download or re-encoding."
        ),
    )
    parser.add_argument("--folder", type=Path, default=DEFAULT_FOLDER, help=f"Folder to scan (default: {DEFAULT_FOLDER})")
    parser.add_argument("--browse", action="store_true", help="Open a Windows folder picker")
    parser.add_argument("--config", type=Path, help="Gamdl YAML config path; defaults to GAMDL_CONFIG or ~/.gamdl/config.yml")
    parser.add_argument("--no-recursive", action="store_true", help="Do not scan subfolders")
    parser.add_argument("--apply", action="store_true", help="Write missing metadata; without this option, preview only")
    parser.add_argument("--overwrite-existing", action="store_true", help="Replace existing target atoms (requires --apply)")
    parser.add_argument("--limit", type=int, help="Process at most N M4A files")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _write_error_log(results: list[CreditsResult], folder: Path) -> Path | None:
    root = Path(folder).expanduser().resolve()
    log_path = root / ERROR_LOG_NAME
    errors = [item for item in results if item.status == "error"]
    if not errors:
        log_path.unlink(missing_ok=True)
        return None
    lines = ["Gamdl Credits Refresh — per-file errors", ""]
    for item in errors:
        lines.extend((f"File: {item.path.resolve()}", f"Status: {item.status}", f"Error: {item.detail}", ""))
    log_path.write_text("\n".join(lines), encoding="utf-8")
    return log_path


def _print_results(results: list[CreditsResult], *, folder: Path) -> None:
    counts = Counter(item.status for item in results)
    print(f"\nFolder: {folder.resolve()}")
    for result in results:
        suffix = f" [{len(result.atoms)} atoms]" if result.atoms else ""
        print(f"{result.status.upper():22} {result.path}{suffix}")
        if result.status in {"error", "missing_catalog_id", "no_catalog_metadata"}:
            print(f"  {result.detail}")
    print("\nSummary: " + ", ".join(f"{name}={count}" for name, count in sorted(counts.items())))


async def _run(args: argparse.Namespace) -> int:
    folder = args.folder
    if args.browse:
        selected = _choose_folder(folder)
        if selected is None:
            print("Folder selection cancelled.")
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

    try:
        api = await create_apple_music_api(args.config)
    except Exception as exc:
        print(f"Apple Music authentication/configuration failed ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 2

    try:
        writer = Mp4TagWriter()
        fetcher = AppleMusicMetadataFetcher(api)
        results = await update_directory(
            folder,
            fetch_metadata=fetcher,
            write_tags=lambda path, updates, overwrite_existing=False: writer.write(
                path, updates, overwrite_existing=overwrite_existing
            ),
            apply=args.apply,
            recursive=not args.no_recursive,
            overwrite_existing=args.overwrite_existing,
            limit=args.limit,
        )
    finally:
        await api.aclose()

    _print_results(results, folder=folder)
    log_path = _write_error_log(results, folder)
    if log_path:
        print(f"\nPer-file error log: {log_path}")
    if not args.apply:
        print("\nPreview only. Re-run with --apply to write the missing tags.")
    return 1 if any(item.status == "error" for item in results) else 0


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()
    try:
        return asyncio.run(_run(args))
    except KeyboardInterrupt:
        print("\nCancelled by user.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
