"""Test della logica di freschezza della pagina pubblica."""

from __future__ import annotations

from pathlib import Path

from wikimeet.monitoring import (
    build_date_from_html,
    freshness_problem,
    is_stale,
    main,
)

HTML = '<html><head><meta content="2026-11-13" name="wikimeet:build"></head></html>'


def test_build_date_is_read_from_the_meta_tag():
    assert build_date_from_html(HTML) == "2026-11-13"


def test_missing_meta_is_reported():
    assert build_date_from_html("<html></html>") is None
    assert freshness_problem(None, "2026-11-13") is not None


def test_three_days_old_is_stale_and_one_day_is_not():
    assert is_stale("2026-11-13", "2026-11-16") is True
    assert is_stale("2026-11-15", "2026-11-16") is False


def test_threshold_zero_flags_any_older_build():
    assert is_stale("2026-11-13", "2026-11-13", soglia_giorni=0) is False
    assert is_stale("2026-11-12", "2026-11-13", soglia_giorni=0) is True


def test_invalid_and_future_dates():
    assert freshness_problem("ieri", "2026-11-13") is not None
    assert freshness_problem("2026-11-14", "2026-11-13") is None


def test_command_line_exit_codes(tmp_path: Path, capsys):
    page = tmp_path / "pagina.html"
    page.write_text(HTML, encoding="utf-8")

    assert main(["--file", str(page), "--oggi", "2026-11-14"]) == 0
    assert "fresca" in capsys.readouterr().out

    assert main(["--file", str(page), "--oggi", "2026-11-20"]) == 1
    assert "costruita" in capsys.readouterr().out
