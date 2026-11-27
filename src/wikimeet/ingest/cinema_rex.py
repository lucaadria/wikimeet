"""Cinema Rex: il JSON pubblico che la pagina carica da sé (pacchetto 14).

Funzioni pure: il tempo arriva dal JSON, ``today`` è un parametro. L'ora è
quella locale di ``Europe/Rome``; nessun offset fisso.
"""

from __future__ import annotations

import datetime as dt
import html
import re
from dataclasses import dataclass
from zoneinfo import ZoneInfo

TIMEZONE = "Europe/Rome"


@dataclass(frozen=True)
class CinemaRexCard:
    titolo: str
    evento_url: str
    luogo: dict[str, str] | None
    occorrenze: tuple[dict[str, str], ...]


@dataclass(frozen=True)
class CinemaRexResult:
    films: int
    showings: int
    candidates: tuple[CinemaRexCard, ...]


def cinema_rex_slug(title: str) -> str:
    """La stessa riduzione usata dalla pagina: ``toLowerCase().replace(/\\W/g, "_")``."""
    return re.sub(r"[^A-Za-z0-9_]", "_", title.lower())


def _clean(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(html.unescape(value).split())
    return text or None


def _occurrences(showings: list[dict], today: str) -> list[dict[str, str]]:
    zone = ZoneInfo(TIMEZONE)
    occurrences: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for showing in showings:
        if not isinstance(showing, dict):
            continue
        milliseconds = showing.get("inizio")
        if not isinstance(milliseconds, (int, float)):
            continue
        try:
            local = dt.datetime.fromtimestamp(milliseconds / 1000, zone)
        except (OverflowError, OSError, ValueError):
            continue
        date = local.date().isoformat()
        if date < today:
            continue
        time = local.strftime("%H:%M")
        if (date, time) in seen:
            continue
        seen.add((date, time))
        occurrences.append({"data": date, "ora_inizio": time, "stato": "confermato"})
    occurrences.sort(key=lambda item: (item["data"], item["ora_inizio"]))
    for index, occurrence in enumerate(occurrences, 1):
        occurrence["id"] = f"o{index}"
    return occurrences


def parse_cinema_rex(data: dict, today: str) -> CinemaRexResult:
    """Una scheda candidata per film, una occorrenza per spettacolo futuro."""
    films = [item for item in data.get("titoli") or [] if isinstance(item, dict)]
    showings = sum(len(film.get("eventi") or []) for film in films)
    candidates: list[CinemaRexCard] = []
    for film in films:
        title = _clean(film.get("titolo"))
        if title is None:
            continue
        occurrences = _occurrences(list(film.get("eventi") or []), today)
        if not occurrences:
            continue
        candidates.append(
            CinemaRexCard(
                titolo=title,
                evento_url=("https://www.cinemarex.it/evento?eventName=" + cinema_rex_slug(title)),
                luogo={"nome": "Cinema Rex"},
                occorrenze=tuple(occurrences),
            )
        )
    return CinemaRexResult(films=len(films), showings=showings, candidates=tuple(candidates))
