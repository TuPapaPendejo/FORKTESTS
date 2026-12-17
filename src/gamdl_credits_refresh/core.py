"""M4A discovery, catalog ID extraction and safe batch orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable

from .metadata import build_tag_updates

MetadataFetcher = Callable[[str], Awaitable[dict[str, Any] | None]]
TagWriter = Callable[..., list[str]]


@dataclass(frozen=True)
class CreditsResult:
    path: Path
    catalog_id: str | None
    status: str
    detail: str
    atoms: tuple[str, ...] = ()


def scan_m4a_files(folder: Path, *, recursive: bool = True) -> list[Path]:
    folder = Path(folder).expanduser()
    if not folder.exists():
        raise FileNotFoundError(f"Folder does not exist: {folder}")
    if not folder.is_dir():
        raise NotADirectoryError(f"Not a folder: {folder}")
    items = folder.rglob("*") if recursive else folder.iterdir()
    return sorted(
        (p for p in items if p.is_file() and p.suffix.lower() == ".m4a"),
        key=lambda p: str(p).casefold(),
    )


def _default_native() -> Any:
    try:
        from gamdl import _native
    except ImportError as exc:
        raise RuntimeError("Gamdl's native extension is unavailable; run 'uv sync'.") from exc
    return _native


def _normalize_catalog_id(value: Any) -> str | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value) if value > 0 else None
    if isinstance(value, str):
        text = value.strip()
        return text if text.isascii() and text.isdecimal() and int(text) > 0 else None
    return None


def read_catalog_id(path: Path, *, native: Any | None = None) -> str | None:
    """Read `cnID` through Gamdl's own MP4 metadata reader (no name matching)."""
    native = native if native is not None else _default_native()
    reader_error: Exception | None = None
    try:
        metadata = native.read_mp4_organize_tags(str(path))
        if isinstance(metadata, dict):
            catalog_id = _normalize_catalog_id(metadata.get("title_id"))
            if catalog_id:
                return catalog_id
    except Exception as exc:
        reader_error = exc
    fallback = getattr(native, "read_mp4_title_id", None)
    if callable(fallback):
        try:
            catalog_id = _normalize_catalog_id(fallback(str(path)))
        except Exception as exc:
            if reader_error is not None:
                raise RuntimeError(
                    "Gamdl MP4 readers failed: "
                    f"{type(reader_error).__name__} in the primary reader and "
                    f"{type(exc).__name__} in the fallback reader."
                ) from exc
            raise RuntimeError(
                f"Gamdl fallback MP4 reader failed ({type(exc).__name__})."
            ) from exc
        if catalog_id:
            return catalog_id
    if reader_error is not None:
        raise RuntimeError(
            f"Gamdl MP4 metadata reader failed ({type(reader_error).__name__}): {reader_error}"
        ) from reader_error
    return None


async def update_file(
    path: Path,
    *,
    fetch_metadata: MetadataFetcher,
    write_tags: TagWriter,
    apply: bool,
    overwrite_existing: bool = False,
    native: Any | None = None,
    catalog_id: str | None = None,
    metadata_builder: Callable[..., dict[str, Any]] = build_tag_updates,
) -> CreditsResult:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    catalog_id = catalog_id if catalog_id is not None else read_catalog_id(path, native=native)
    if catalog_id is None:
        return CreditsResult(path, None, "missing_catalog_id", "No numeric cnID/title_id was found; file was not modified.")

    resource = await fetch_metadata(catalog_id)
    if resource is None:
        return CreditsResult(path, catalog_id, "no_catalog_metadata", "Apple Music returned no song resource; file was not modified.")
    updates = metadata_builder(resource)
    if not updates:
        return CreditsResult(path, catalog_id, "no_metadata", "No usable metadata fields were returned.")
    if not apply:
        return CreditsResult(path, catalog_id, "planned", f"Preview only; {len(updates)} candidate atoms, no file writes.", tuple(sorted(updates)))

    changed = write_tags(path, updates, overwrite_existing=overwrite_existing)
    if not changed:
        return CreditsResult(path, catalog_id, "unchanged", "All returned atoms already contain values or no valid values were available.", ())
    return CreditsResult(path, catalog_id, "updated", f"Updated {len(changed)} MP4 atoms; audio was not downloaded or encoded.", tuple(changed))


async def update_directory(
    folder: Path,
    *,
    fetch_metadata: MetadataFetcher,
    write_tags: TagWriter,
    apply: bool,
    recursive: bool = True,
    overwrite_existing: bool = False,
    limit: int | None = None,
    native: Any | None = None,
    metadata_builder: Callable[..., dict[str, Any]] = build_tag_updates,
) -> list[CreditsResult]:
    files = scan_m4a_files(folder, recursive=recursive)
    if limit is not None:
        if limit < 1:
            raise ValueError("limit must be greater than zero")
        files = files[:limit]
    results: list[CreditsResult] = []
    for path in files:
        try:
            result = await update_file(
                path,
                fetch_metadata=fetch_metadata,
                write_tags=write_tags,
                apply=apply,
                overwrite_existing=overwrite_existing,
                native=native,
                metadata_builder=metadata_builder,
            )
        except Exception as exc:
            result = CreditsResult(path, None, "error", f"{type(exc).__name__}: {exc}")
        results.append(result)
    return results
