"""L'orologio e la localizzazione compaiono solo in ``cli.py``."""

from __future__ import annotations

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "wikimeet"
FORBIDDEN = ("date.today(", "datetime.now(", "datetime.today(", "import locale", "from locale")


def test_clock_and_locale_only_in_cli():
    offenders = []
    for path in sorted(SRC.rglob("*.py")):
        if path.name == "cli.py":
            continue
        text = path.read_text(encoding="utf-8")
        for token in FORBIDDEN:
            if token in text:
                offenders.append(f"{path}: {token}")
    assert offenders == []
