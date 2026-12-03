"""Command-line interface for refreshing embedded synchronized lyrics."""

from __future__ import annotations

import argparse
import asyncio
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

from . import __version__
from .auth import AuthenticationConfigurationError, create_apple_music_api
from .core import RefreshResult, refresh_directory

DEFAULT_FOLDER = Path(r"D:\Pruebas")


def _choose_folder(initial: Path) -> Path | None:
    """Open a native folder picker, with Tk as a portable fallback."""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        try:
            selected = filedialog.askdirectory(
                title="Select the folder containing Gamdl M4A files",
                initialdir=str(initial if initial.is_dir() else Path.home()),
                mustexist=True,
            )
        finally:
            root.destroy()
        return Path(selected) if selected else None
    except Exception:
        if os.name != "nt":
            raise RuntimeError(
                "The folder picker is unavailable. Pass the folder with --folder."
            ) from None

    # Windows Python distributions installed by uv may omit Tcl/Tk. Use the
    # built-in .NET folder dialog in that case; the path is passed via env, not
    # interpolated into PowerShell source.
    script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$dialog = New-Object System.Windows.Forms.FolderBrowserDialog; "
        "$dialog.Description = 'Select the folder containing Gamdl M4A files'; "
        "$dialog.ShowNewFolderButton = $false; "
        "$dialog.SelectedPath = $env:GAMDL_LYRICS_INITIAL_DIR; "
        "if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) "
        "{ [Console]::Write($dialog.SelectedPath) }"
    )
    env = os.environ.copy()
    env["GAMDL_LYRICS_INITIAL_DIR"] = str(initial if initial.is_dir() else Path.home())
    completed = subprocess.run(
        ["powershell.exe", "-NoProfile", "-STA", "-Command", script],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    if completed.returncode != 0:
        message = completed.stderr.strip() or "Windows folder dialog failed"
        raise RuntimeError(message)
    selected = completed.stdout.strip()
    return Path(selected) if selected else None


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gamdl-lyrics-refresh",
        description=(
            "Embed synchronized LRC lyrics into existing Gamdl M4A files and "
            "save a TTML sidecar when missing. The audio is not downloaded or re-encoded."
        ),
    )
    parser.add_argument(
        "--folder",
        type=Path,
        default=DEFAULT_FOLDER,
        help=f"Folder to scan (default: {DEFAULT_FOLDER})",
    )
    parser.add_argument(
        "--browse",
        action="store_true",
        help="Open a folder picker, initially pointing to the default folder",
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Gamdl YAML config path (defaults to GAMDL_CONFIG or ~/.gamdl/config.yml)",
    )
    parser.add_argument(
        "--no-recursive",
        action="store_true",
        help="Scan only the selected folder, not its subfolders",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write changes. Without this flag, the program runs in preview mode.",
    )
    parser.add_argument(
        "--overwrite-ttml",
        action="store_true",
        help="Replace an existing .ttml sidecar with the newly retrieved TTML",
    )
    parser.add_argument(
        "--limit",
        type=int,
        help="Process at most N files (useful for a small initial test)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _print_results(results: list[RefreshResult], *, apply: bool) -> None:
    print()
    print("Mode:            " + ("APPLY" if apply else "PREVIEW (no files changed)"))
    print("-" * 100)
    for result in results:
        relative = str(result.path)
        print(f"[{result.status.upper()}] {relative}")
        if result.catalog_id:
            print(f"  Catalog ID: {result.catalog_id}")
        if result.ttml_action != "not_attempted":
            print(f"  TTML:        {result.ttml_action}")
        if result.embedded_action != "not_attempted":
            print(f"  Embedded:    {result.embedded_action}")
        print(f"  Detail:      {result.detail}")

    counts = Counter(result.status for result in results)
    print("-" * 100)
    print(f"Files processed: {len(results)}")
    for status in sorted(counts):
        print(f"  {status}: {counts[status]}")


def _run_async(args: argparse.Namespace, folder: Path) -> int:
    async def run() -> int:
        api = await create_apple_music_api(args.config)
        try:
            from .gamdl_adapter import AppleMusicLyricsFetcher, GamdlMp4TagWriter

            results = await refresh_directory(
                folder,
                fetch_lyrics=AppleMusicLyricsFetcher(api),
                tag_lyrics=GamdlMp4TagWriter(),
                apply=args.apply,
                recursive=not args.no_recursive,
                overwrite_ttml=args.overwrite_ttml,
                limit=args.limit,
            )
        finally:
            await api.aclose()
        _print_results(results, apply=args.apply)
        return 1 if any(result.status == "error" for result in results) else 0

    try:
        return asyncio.run(run())
    except AuthenticationConfigurationError as exc:
        print(f"Authentication configuration error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Fatal error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be greater than zero")

    folder = args.folder.expanduser()
    if args.browse:
        try:
            selected = _choose_folder(folder)
        except RuntimeError as exc:
            parser.error(str(exc))
        if selected is None:
            print("Folder selection cancelled; nothing was changed.")
            return 0
        folder = selected

    if not folder.exists() or not folder.is_dir():
        parser.error(f"Folder does not exist or is not a directory: {folder}")

    return _run_async(args, folder)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
