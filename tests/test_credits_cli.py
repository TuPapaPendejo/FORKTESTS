from __future__ import annotations

import asyncio
from argparse import Namespace
from pathlib import Path

from gamdl_credits_refresh.cli import ERROR_LOG_NAME, _run, _write_error_log
from gamdl_credits_refresh.core import CreditsResult


def test_error_log_contains_absolute_path_and_is_removed_after_clean_run(tmp_path: Path):
    audio = tmp_path / "sub" / "song.m4a"
    audio.parent.mkdir()
    audio.write_bytes(b"fixture")
    result = CreditsResult(audio, "123", "error", "API unavailable")
    log = _write_error_log([result], tmp_path)
    assert log == tmp_path.resolve() / ERROR_LOG_NAME
    contents = log.read_text(encoding="utf-8")
    assert str(audio.resolve()) in contents
    assert "API unavailable" in contents

    assert _write_error_log([], tmp_path) is None
    assert not log.exists()


def test_overwrite_requires_apply_before_authentication(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("gamdl_credits_refresh.cli.create_apple_music_api", lambda *_: None)
    args = Namespace(
        folder=tmp_path,
        browse=False,
        overwrite_existing=True,
        apply=False,
        limit=None,
        config=None,
        no_recursive=False,
    )
    assert asyncio.run(_run(args)) == 2
