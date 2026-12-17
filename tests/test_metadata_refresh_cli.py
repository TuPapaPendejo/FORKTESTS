from gamdl_metadata_refresh.cli import ERROR_LOG_NAME, _build_parser, _write_error_log
from gamdl_metadata_refresh.core import MetadataRefreshResult
from gamdl_credits_refresh.core import CreditsResult
from gamdl_lyrics_refresh.core import RefreshResult


def test_parser_keeps_overwrite_options_independent():
    args = _build_parser().parse_args([
        "--folder", "D:/Pruebas", "--overwrite-ttml", "--apply", "--overwrite-existing"
    ])
    assert args.overwrite_ttml is True
    assert args.overwrite_existing is True
    assert args.apply is True


def test_combined_log_includes_only_failed_operations(tmp_path):
    audio = tmp_path / "failed.m4a"
    audio.write_bytes(b"fixture")
    result = MetadataRefreshResult(
        audio, "123",
        RefreshResult(audio, "123", "error", "Lyrics API unavailable"),
        CreditsResult(audio, "123", "planned", "Preview only"),
    )
    log = _write_error_log([result], tmp_path)
    assert log == (tmp_path / ERROR_LOG_NAME).resolve()
    content = log.read_text(encoding="utf-8")
    assert str(audio.resolve()) in content
    assert "Lyrics API unavailable" in content
    assert "[Credits ERROR]" not in content


def test_clean_run_removes_stale_combined_log(tmp_path):
    stale = tmp_path / ERROR_LOG_NAME
    stale.write_text("old error", encoding="utf-8")
    assert _write_error_log([], tmp_path) is None
    assert not stale.exists()
