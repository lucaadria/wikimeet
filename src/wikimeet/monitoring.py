"""Controllo di freschezza della pagina pubblica.

La logica sta qui, non nel workflow: il workflow scarica la pagina e chiama
questo modulo, che riceve sempre la data di oggi come parametro.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from html.parser import HTMLParser
from pathlib import Path

BUILD_META = "wikimeet:build"


class _BuildDateParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.build_date: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "meta":
            return
        attributes = {name: value or "" for name, value in attrs}
        if attributes.get("name") == BUILD_META:
            self.build_date = attributes.get("content")


def build_date_from_html(html: str) -> str | None:
    """Estrae il valore di ``wikimeet:build`` dalla pagina, se c'è."""
    parser = _BuildDateParser()
    parser.feed(html)
    return parser.build_date


def freshness_problem(
    build_date: str | None,
    oggi: str | dt.date,
    soglia_giorni: int = 2,
) -> str | None:
    """Descrive il problema di freschezza, oppure ``None`` se la pagina va bene."""
    if build_date is None:
        return f"manca il meta {BUILD_META}"
    try:
        built = dt.date.fromisoformat(build_date)
    except ValueError:
        return f"{BUILD_META} non valido: {build_date}"
    today = oggi if isinstance(oggi, dt.date) else dt.date.fromisoformat(oggi)
    days = (today - built).days
    if days > soglia_giorni:
        return f"la pagina è stata costruita {days} giorni fa (soglia: più di {soglia_giorni})"
    return None


def is_stale(build_date: str | None, oggi: str | dt.date, soglia_giorni: int = 2) -> bool:
    return freshness_problem(build_date, oggi, soglia_giorni) is not None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="wikimeet.monitoring",
        description="Controlla la freschezza della pagina pubblica.",
    )
    parser.add_argument("--file", type=Path, required=True, help="pagina HTML scaricata")
    parser.add_argument("--oggi", required=True, help="data di oggi AAAA-MM-GG")
    parser.add_argument("--soglia", type=int, default=2, help="giorni oltre i quali è vecchia")
    args = parser.parse_args(argv)

    try:
        html = args.file.read_text(encoding="utf-8")
    except OSError as error:
        print(f"impossibile leggere {args.file}: {error}")
        return 1
    problem = freshness_problem(build_date_from_html(html), args.oggi, args.soglia)
    if problem is not None:
        print(problem)
        return 1
    print("pagina fresca")
    return 0


if __name__ == "__main__":
    sys.exit(main())
