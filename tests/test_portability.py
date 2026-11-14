"""Guardie di portabilità: caratteri e separatori di percorso."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = sorted([*(ROOT / "src").rglob("*.py"), *(ROOT / "tools").glob("*.py")])


def _encodable(char: str) -> bool:
    try:
        char.encode("cp1252")
    except UnicodeEncodeError:
        return False
    return True


def test_source_text_can_be_printed_on_a_western_windows_console():
    offenders = []
    for path in SOURCES:
        text = path.read_text(encoding="utf-8")
        for number, line in enumerate(text.splitlines(), 1):
            if any(not _encodable(char) for char in line):
                offenders.append(f"{path}:{number}")
    assert offenders == []


def test_no_platform_specific_separators_or_locale():
    for path in SOURCES:
        text = path.read_text(encoding="utf-8")
        assert "os.sep" not in text, path
        assert "os.linesep" not in text, path
        assert "import locale" not in text, path


def test_today_uses_rome_even_when_the_machine_is_utc(monkeypatch):
    import datetime as dt

    import wikimeet.cli as cli

    class FixedDatetime(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return dt.datetime(2026, 11, 13, 23, 30, tzinfo=dt.timezone.utc).astimezone(tz)

    monkeypatch.setattr(cli.dt, "datetime", FixedDatetime)
    assert cli._today() == dt.date(2026, 11, 14)
