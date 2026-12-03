from __future__ import annotations

from pathlib import Path

from gamdl_lyrics_refresh.cli import _write_error_log
from gamdl_lyrics_refresh.core import RefreshResult


def test_error_log_contains_only_failed_files_and_absolute_paths(tmp_path: Path):
    failed = tmp_path / "nested" / "failed track.m4a"
    skipped = tmp_path / "skipped track.m4a"
    log_path = _write_error_log(
        [
            RefreshResult(failed, None, "error", "PermissionError: access denied"),
            RefreshResult(skipped, None, "missing_catalog_id", "No cnID was found"),
            RefreshResult(tmp_path / "ok.m4a", "123", "updated", "Updated"),
        ],
        tmp_path,
    )

    assert log_path == (tmp_path / "gamdl-lyrics-refresh-errors.log").resolve()
    assert log_path.is_file()
    log = log_path.read_text(encoding="utf-8")
    assert str(failed.resolve()) in log
    assert "PermissionError: access denied" in log
    assert str(skipped.resolve()) not in log
    assert str((tmp_path / "ok.m4a").resolve()) not in log


def test_error_log_is_absent_when_current_run_has_no_errors(tmp_path: Path):
    stale_log = tmp_path / "gamdl-lyrics-refresh-errors.log"
    stale_log.write_text("old errors", encoding="utf-8")

    log_path = _write_error_log(
        [
            RefreshResult(tmp_path / "ok.m4a", "123", "updated", "Updated"),
            RefreshResult(tmp_path / "skip.m4a", None, "missing_catalog_id", "No cnID"),
        ],
        tmp_path,
    )

    assert log_path is None
    assert not stale_log.exists()
