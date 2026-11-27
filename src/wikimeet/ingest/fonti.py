"""Parser per fonte delle pagine già salvate (pacchetto 14).

Funzioni pure: ricevono i dizionari salvati dalla raccolta e ``today``,
restituiscono una scheda candidata o i motivi del rifiuto. Niente rete,
niente orologio, niente scritture. Un dato incerto resta assente.
"""

from __future__ import annotations

import datetime as dt
import html
import re
from dataclasses import dataclass

from .draft import clean_address, title_problem

NOTE_MAX_LENGTH = 160
TITLE_MIN_LENGTH = 3
TITLE_MAX_LENGTH = 140

WEEKDAYS = {
    "lunedì": 0,
    "martedì": 1,
    "mercoledì": 2,
    "giovedì": 3,
    "venerdì": 4,
    "sabato": 5,
    "domenica": 6,
}
_WEEKDAY_ALIASES = {
    "lunedi": "lunedì",
    "martedi": "martedì",
    "mercoledi": "mercoledì",
    "giovedi": "giovedì",
    "venerdi": "venerdì",
}
MONTHS = {
    "gennaio": 1,
    "febbraio": 2,
    "marzo": 3,
    "aprile": 4,
    "maggio": 5,
    "giugno": 6,
    "luglio": 7,
    "agosto": 8,
    "settembre": 9,
    "ottobre": 10,
    "novembre": 11,
    "dicembre": 12,
}
_MONTH_NAMES = "|".join(MONTHS)

SITE_SUFFIXES = {
    "F01": " | Padova Cultura",
    "F05": " | Università di Padova",
    "F10": " | Cinema Porto Astra",
}

_CONDITION_KEYWORDS = (
    "ingresso libero",
    "ingresso gratuito",
    "a ingresso libero",
    "prenotazione obbligatoria",
    "iscrizione obbligatoria",
    "partecipazione gratuita",
    "posti limitati",
    "offerta libera",
)
_FULL_DATE = re.compile(r"\b(\d{1,2})\s+(" + _MONTH_NAMES + r")\s+(\d{4})\b", re.I)
_F01_DATE = re.compile(
    r"^(?P<weekday>lunedì|martedì|mercoledì|giovedì|venerdì|sabato|domenica)\s+"
    r"(?P<day>\d{1,2})\s+(?P<month>" + _MONTH_NAMES + r")\s*,?\s*ore\s+"
    r"(?P<hours>\d{1,2})[.:](?P<minutes>\d{2})$",
    re.I,
)
_F10_HEADER = re.compile(
    r"^(?P<weekday>lunedì|martedì|mercoledì|giovedì|venerdì|sabato|domenica)\s+"
    r"(?P<day>\d{1,2})/(?P<month>\d{1,2})$",
    re.I,
)
_F10_PRICE = re.compile(r"Ingresso\s+(?:a\s+)?[\d.,]+\s*€")
_ADDRESS = re.compile(r"\b(via|viale|piazza|corso|largo|vicolo|strada)\b", re.I)
_ISO_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}")
_ISO_TIME = re.compile(r"T([0-9]{2}:[0-9]{2})")


@dataclass(frozen=True)
class SourceCard:
    """Fatti di una scheda, senza identificatore né revisione."""

    titolo: str
    url: str
    tipo_url: str
    luogo: dict[str, str] | None
    occorrenze: tuple[dict[str, str], ...] | None = None
    periodo: dict[str, str] | None = None
    nota: str | None = None


@dataclass(frozen=True)
class ParsedPage:
    """Esito per una pagina (o per un film, nel caso di F11)."""

    file: str
    card: SourceCard | None
    reasons: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


def _clean(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    return text or None


def _lines(record: dict) -> list[str]:
    return [str(value) for value in record.get("testo") or [] if str(value).strip()]


def _weekday_index(name: str) -> int | None:
    key = name.strip().casefold()
    key = _WEEKDAY_ALIASES.get(key, key)
    return WEEKDAYS.get(key)


def resolve_weekday_year(day: int, month: int, weekday: str, today: str) -> str | None:
    """L'anno, fra ``today.year`` e il successivo, in cui quel giorno cade di quel weekday."""
    index = _weekday_index(weekday)
    if index is None:
        return None
    current = dt.date.fromisoformat(today)
    matches: list[dt.date] = []
    for year in (current.year, current.year + 1):
        try:
            candidate = dt.date(year, month, day)
        except ValueError:
            continue
        if candidate.weekday() == index:
            matches.append(candidate)
    if len(matches) == 1:
        return matches[0].isoformat()
    return None


def strip_site_suffix(title: str, source_id: str) -> str:
    suffix = SITE_SUFFIXES.get(source_id)
    if suffix and title.endswith(suffix):
        return title[: -len(suffix)].strip()
    return title


def _clock(hours: str, minutes: str) -> str | None:
    try:
        value = f"{int(hours):02d}:{int(minutes):02d}"
    except ValueError:
        return None
    if int(hours) > 23 or int(minutes) > 59:
        return None
    return value


def _full_date(text: str) -> str | None:
    match = _FULL_DATE.search(text)
    if match is None:
        return None
    number = MONTHS.get(match.group(2).casefold())
    if number is None:
        return None
    try:
        return dt.date(int(match.group(3)), number, int(match.group(1))).isoformat()
    except ValueError:
        return None


def _full_dates(text: str) -> list[str]:
    found: list[str] = []
    for match in _FULL_DATE.finditer(text):
        number = MONTHS.get(match.group(2).casefold())
        if number is None:
            continue
        try:
            value = dt.date(int(match.group(3)), number, int(match.group(1))).isoformat()
        except ValueError:
            continue
        if value not in found:
            found.append(value)
    return found


def _split_iso(value: object) -> tuple[str, str | None] | None:
    text = _clean(value)
    if text is None:
        return None
    match = _ISO_DATE.match(text)
    if match is None:
        return None
    date = match.group(0)
    time = None
    clock = _ISO_TIME.search(text)
    if clock is not None:
        time = clock.group(1)
    return date, time


def _event_or_none(record: dict) -> dict | None:
    for item in record.get("json_ld_eventi") or []:
        if not isinstance(item, dict):
            continue
        kinds = item.get("@type")
        kinds = kinds if isinstance(kinds, list) else [kinds]
        if any(isinstance(kind, str) and kind.endswith("Event") for kind in kinds):
            return item
    return None


def _place_from_location(location: object) -> dict[str, str] | None:
    place: dict[str, str] = {}
    if isinstance(location, str):
        name = _clean(location)
        if name:
            place["nome"] = name
    elif isinstance(location, dict):
        name = _clean(location.get("name"))
        if name:
            place["nome"] = name
        address = location.get("address")
        if isinstance(address, str):
            value = clean_address(address)
            if value:
                place["indirizzo"] = value
        elif isinstance(address, dict):
            street = _clean(address.get("streetAddress"))
            city = _clean(address.get("addressLocality"))
            if street:
                place["indirizzo"] = street
            if city:
                place["comune"] = city
    return place or None


def _label_block(lines: list[str], label: str) -> tuple[int | None, str | None]:
    pattern = re.compile(rf"^{label}\b[\s:?]*(.*)$", re.I)
    for index, line in enumerate(lines):
        match = pattern.match(line.strip())
        if match is None:
            continue
        value = match.group(1).strip()
        if value:
            return index, value
        if index + 1 < len(lines):
            return index + 1, lines[index + 1].strip()
    return None, None


def _looks_like_address(text: str) -> bool:
    return bool(_ADDRESS.search(text)) and bool(re.search(r"\d", text))


def _normalize_place_name(value: str) -> str:
    return value.title() if value.isupper() else value


def _municipality(address: str) -> str | None:
    for part in reversed(re.split(r"\s+-\s+", address)):
        candidate = part.strip()
        if not candidate or "@" in candidate or re.search(r"\d", candidate):
            continue
        return _normalize_place_name(candidate)
    return None


def _municipality_in_parentheses(text: str) -> str | None:
    match = re.search(r"\(([^)]+)\)\s*$", text)
    if match is None:
        return None
    candidate = match.group(1).strip()
    if not candidate or re.search(r"\d", candidate):
        return None
    return _normalize_place_name(candidate)


def _short_condition(lines: list[str]) -> tuple[str | None, str | None]:
    candidates: list[str] = []
    for line in lines:
        low = line.casefold()
        if any(keyword in low for keyword in _CONDITION_KEYWORDS):
            cleaned = _clean(line)
            if cleaned and cleaned not in candidates:
                candidates.append(cleaned)
    if len(candidates) == 1:
        if len(candidates[0]) <= NOTE_MAX_LENGTH:
            return candidates[0], None
        return None, "condizione oltre 160 caratteri: nota non aggiunta"
    if len(candidates) > 1:
        return None, "più condizioni: nota non aggiunta"
    return None, None


def _assign_ids(occurrences: list[dict[str, str]]) -> tuple[dict[str, str], ...]:
    occurrences.sort(key=lambda item: (item["data"], item.get("ora_inizio", "")))
    for index, occurrence in enumerate(occurrences, 1):
        occurrence["id"] = f"o{index}"
    return tuple(occurrences)


def _refused(file: str, reason: str, warnings: list[str] | None = None) -> ParsedPage:
    return ParsedPage(file=file, card=None, reasons=(reason,), warnings=tuple(warnings or ()))


# --- F01 ---------------------------------------------------------------


def parse_f01(page: tuple[str, dict], today: str) -> ParsedPage:
    file, record = page
    title = strip_site_suffix(_clean(record.get("titolo")) or "", "F01")
    if not title:
        return _refused(file, "titolo assente")
    lines = _lines(record)
    occurrences: list[dict[str, str]] = []
    venues: list[str] = []
    warnings: list[str] = []
    seen: set[tuple[str, str | None]] = set()
    for index, line in enumerate(lines):
        match = _F01_DATE.match(line.strip())
        if match is None:
            continue
        number = MONTHS.get(match.group("month").casefold())
        if number is None:
            continue
        date = resolve_weekday_year(int(match.group("day")), number, match.group("weekday"), today)
        if date is None:
            warnings.append(f"«{line}»: giorno della settimana non compatibile, occorrenza esclusa")
            continue
        time = _clock(match.group("hours"), match.group("minutes"))
        if time is None:
            warnings.append(f"«{line}»: orario non valido, occorrenza esclusa")
            continue
        if date < today:
            warnings.append(f"«{line}»: occorrenza del {date} già trascorsa, esclusa")
            continue
        if (date, time) in seen:
            continue
        seen.add((date, time))
        state = "confermato"
        venue: str | None = None
        cursor = index + 1
        while cursor < len(lines):
            candidate = lines[cursor].strip()
            if _F01_DATE.match(candidate):
                break
            if "ANNULLATO" in candidate.upper():
                state = "annullato"
            elif candidate:
                venue = candidate
                break
            cursor += 1
        occurrence: dict[str, str] = {"data": date, "ora_inizio": time, "stato": state}
        occurrences.append(occurrence)
        if venue:
            venues.append(venue)
    if not occurrences:
        return _refused(
            file, "nessuna data futura con giorno della settimana riconoscibile", warnings
        )
    place: dict[str, str] | None = None
    unique = list(dict.fromkeys(venues))
    if len(unique) == 1:
        venue = unique[0]
        place = {"nome": clean_address(venue) or venue}
        comune = _municipality_in_parentheses(venue)
        if comune:
            place["comune"] = comune
    elif len(unique) > 1:
        warnings.append("luoghi diversi tra le occorrenze: luogo lasciato assente")
    nota, warning = _short_condition(lines)
    if warning:
        warnings.append(warning)
    url = _clean(record.get("url_finale")) or _clean(record.get("url"))
    if url is None:
        return _refused(file, "indirizzo della pagina assente", warnings)
    card = SourceCard(
        titolo=title,
        url=url,
        tipo_url="organizzatore",
        luogo=place,
        occorrenze=_assign_ids(occurrences),
        nota=nota,
    )
    return ParsedPage(file=file, card=card, warnings=tuple(warnings))


# --- F05 ---------------------------------------------------------------


def parse_f05(page: tuple[str, dict], today: str) -> ParsedPage:
    file, record = page
    title = strip_site_suffix(_clean(record.get("titolo")) or "", "F05")
    if not title:
        return _refused(file, "titolo assente")
    lines = _lines(record)
    _, giorno = _label_block(lines, "giorno")
    if giorno is None:
        return _refused(file, "giorno assente")
    low = giorno.casefold()
    dates = _full_dates(giorno)
    occurrence: dict[str, str] | None = None
    period: dict[str, str] | None = None
    if " dal " in f" {low} " and " al " not in f" {low} ":
        return _refused(file, "periodo senza data di fine")
    if " al " in low:
        if len(dates) != 2:
            return _refused(file, "date del periodo non leggibili")
        if dates[1] < today:
            return _refused(file, "evento già trascorso")
        period = {"dal": dates[0], "al": dates[1], "stato": "confermato"}
    elif len(dates) == 1:
        if dates[0] < today:
            return _refused(file, "evento già trascorso")
        occurrence = {"id": "o1", "data": dates[0], "stato": "confermato"}
    else:
        return _refused(file, "data non leggibile")
    _, orario = _label_block(lines, "orario")
    warnings: list[str] = []
    if orario is not None:
        times = re.findall(r"\b(?:dalle\s+)?(?:ore\s+)?(\d{1,2})(?:[:.](\d{2}))?\b", orario, re.I)
        clocks = [value for hours, minutes in times if (value := _clock(hours, minutes or "00"))]
        if "dalle" in orario.casefold() and len(clocks) >= 2:
            occurrence_time: tuple[str | None, str | None] = (clocks[0], clocks[1])
        elif len(clocks) == 1:
            occurrence_time = (clocks[0], None)
        else:
            occurrence_time = (None, None)
            warnings.append("orario non indicato")
    else:
        occurrence_time = (None, None)
        warnings.append("orario non indicato")
    if occurrence is not None:
        if occurrence_time[0]:
            occurrence["ora_inizio"] = occurrence_time[0]
        if occurrence_time[1]:
            occurrence["ora_fine"] = occurrence_time[1]
    place = _f05_place(lines)
    if place is None:
        warnings.append("luogo assente")
    nota, warning = _short_condition(lines)
    if warning:
        warnings.append(warning)
    url = _clean(record.get("url_finale")) or _clean(record.get("url"))
    if url is None:
        return _refused(file, "indirizzo della pagina assente", warnings)
    card = SourceCard(
        titolo=title,
        url=url,
        tipo_url="organizzatore",
        luogo=place,
        occorrenze=(occurrence,) if occurrence is not None else None,
        periodo=period,
        nota=nota,
    )
    return ParsedPage(file=file, card=card, warnings=tuple(warnings))


def _f05_place(lines: list[str]) -> dict[str, str] | None:
    index, name = _label_block(lines, "luogo")
    if name is None:
        return _sentence_place(lines)
    place: dict[str, str] = {"nome": clean_address(name) or name}
    if index is not None and index + 1 < len(lines):
        address = lines[index + 1].strip()
        if _looks_like_address(address):
            place["indirizzo"] = clean_address(address) or address
            comune = _municipality(address)
            if comune:
                place["comune"] = comune
    return place


def _sentence_place(lines: list[str]) -> dict[str, str] | None:
    for line in lines:
        match = re.search(r"\bpresso\s+(.+)$", line, re.I)
        if match is None:
            match = re.search(r"\ball['’]\s*([^,]+)", line, re.I)
        if match is not None:
            value = clean_address(match.group(1))
            if value:
                return {"nome": value}
    return None


# --- F10 ---------------------------------------------------------------


def parse_f10(page: tuple[str, dict], today: str) -> ParsedPage:
    file, record = page
    raw_title = _clean(record.get("titolo")) or ""
    title = strip_site_suffix(raw_title, "F10")
    if not title:
        return _refused(file, "titolo assente")
    lines = _lines(record)
    start = next((i for i, line in enumerate(lines) if line.strip().casefold() == "orari"), None)
    if start is None:
        return _refused(file, "blocco ORARI assente")
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if lines[index].strip().casefold().startswith("altri film"):
            end = index
            break
    block = lines[start + 1 : end]
    occurrences: list[dict[str, str]] = []
    prices: set[str] = set()
    warnings: list[str] = []
    parsed_any = False
    index = 0
    while index < len(block):
        match = _F10_HEADER.match(block[index].strip())
        if match is None:
            index += 1
            continue
        date = resolve_weekday_year(
            int(match.group("day")), int(match.group("month")), match.group("weekday"), today
        )
        if date is None:
            return _refused(file, "date degli orari non leggibili")
        times: list[str] = []
        cursor = index + 1
        while cursor < len(block):
            line = block[cursor].strip()
            if not line or _F10_HEADER.match(line):
                break
            found = re.findall(r"\b(\d{1,2})[.:](\d{2})\b", line)
            clocks = [value for hours, minutes in found if (value := _clock(hours, minutes))]
            if not clocks:
                break
            times.extend(clocks)
            prices.update(_F10_PRICE.findall(line))
            cursor += 1
        if not times:
            return _refused(file, "date degli orari non leggibili")
        parsed_any = True
        for time in times:
            if date < today:
                continue
            occurrences.append({"data": date, "ora_inizio": time, "stato": "confermato"})
        index = cursor
    if not occurrences:
        if parsed_any:
            return _refused(file, "nessuna proiezione futura")
        return _refused(file, "date degli orari non leggibili")
    if len(prices) > 1:
        warnings.append("più prezzi diversi: nota non aggiunta")
    nota = next(iter(prices)) if len(prices) == 1 else None
    place = _f10_place(lines, raw_title)
    if place is None:
        warnings.append("luogo assente")
    url = _clean(record.get("url_finale")) or _clean(record.get("url"))
    if url is None:
        return _refused(file, "indirizzo della pagina assente", warnings)
    card = SourceCard(
        titolo=title,
        url=url,
        tipo_url="organizzatore",
        luogo=place,
        occorrenze=_assign_ids(occurrences),
        nota=nota,
    )
    return ParsedPage(file=file, card=card, warnings=tuple(warnings))


def _f10_place(lines: list[str], raw_title: str) -> dict[str, str] | None:
    place: dict[str, str] = {}
    first = lines[0] if lines else ""
    if _looks_like_address(first):
        parts = re.split(r"\s+-\s+", first)
        address = clean_address(parts[0])
        if address:
            place["indirizzo"] = address
        for part in parts[1:]:
            candidate = part.strip()
            if candidate and "@" not in candidate and not re.search(r"\d", candidate):
                place["comune"] = _normalize_place_name(candidate)
                break
    if "Cinema Porto Astra" in raw_title:
        place["nome"] = "Cinema Porto Astra"
    return place or None


# --- F11 ---------------------------------------------------------------


def parse_f11(pages: list[tuple[str, dict]], today: str) -> list[ParsedPage]:
    groups: dict[str, list[tuple[str, dict, dict]]] = {}
    outcomes: list[ParsedPage] = []
    for file, record in pages:
        item = _event_or_none(record)
        if item is None:
            outcomes.append(_refused(file, "dati strutturati Event assenti"))
            continue
        name = _clean(html.unescape(str(item.get("name") or "")))
        if not name:
            outcomes.append(_refused(file, "titolo assente nei dati strutturati"))
            continue
        groups.setdefault(name, []).append((file, record, item))
    for name, items in groups.items():
        occurrences: list[dict[str, str]] = []
        places: list[dict[str, str]] = []
        warnings: list[str] = []
        url: str | None = None
        seen: set[tuple[str, str | None]] = set()
        for file, record, item in items:
            start = _split_iso(item.get("startDate"))
            if start is None:
                warnings.append(f"{file}: data non leggibile, esclusa")
                continue
            date, time = start
            if date < today:
                warnings.append(f"{file}: proiezione del {date} già trascorsa, esclusa")
                continue
            if (date, time) in seen:
                continue
            seen.add((date, time))
            occurrence: dict[str, str] = {"data": date, "stato": "confermato"}
            if time:
                occurrence["ora_inizio"] = time
            raw_end = item.get("endDate")
            end = _split_iso(raw_end) if raw_end is not None else None
            if end is not None and end[0] == date and time and end[1] and end[1] > time:
                occurrence["ora_fine"] = end[1]
            occurrences.append(occurrence)
            if url is None:
                url = _clean(record.get("url_finale")) or _clean(record.get("url"))
            place = _place_from_location(item.get("location"))
            if place is not None:
                places.append(place)
        if not occurrences:
            outcomes.append(
                ParsedPage(
                    file=items[0][0],
                    card=None,
                    reasons=("nessuna proiezione futura",),
                    warnings=tuple(warnings),
                )
            )
            continue
        if url is None:
            outcomes.append(_refused(items[0][0], "indirizzo della pagina assente", warnings))
            continue
        unique = {tuple(sorted(place.items())) for place in places}
        place_out: dict[str, str] | None = None
        if len(unique) == 1 and places:
            place_out = places[0]
        elif len(unique) > 1:
            warnings.append("luoghi diversi tra le proiezioni: luogo lasciato assente")
        card = SourceCard(
            titolo=name,
            url=url,
            tipo_url="organizzatore",
            luogo=place_out,
            occorrenze=_assign_ids(occurrences),
        )
        outcomes.append(ParsedPage(file=items[0][0], card=card, warnings=tuple(warnings)))
    return outcomes


def parse_source(source_id: str, pages: list[tuple[str, dict]], today: str) -> list[ParsedPage]:
    if source_id == "F01":
        return [parse_f01(page, today) for page in pages]
    if source_id == "F05":
        return [parse_f05(page, today) for page in pages]
    if source_id == "F10":
        return [parse_f10(page, today) for page in pages]
    if source_id == "F11":
        return parse_f11(pages, today)
    raise ValueError(f"fonte non supportata: {source_id}")


def title_problem_for(source_id: str, title: str) -> str | None:
    """F11 tiene i titoli dei film così come sono; le altre fonti usano la regola comune."""
    if source_id == "F11":
        if len(title) < TITLE_MIN_LENGTH:
            return f"titolo più corto di {TITLE_MIN_LENGTH} caratteri"
        if len(title) > TITLE_MAX_LENGTH:
            return f"titolo di {len(title)} caratteri (massimo {TITLE_MAX_LENGTH})"
        if "\n" in title or "\r" in title:
            return "il titolo contiene un ritorno a capo"
        return None
    return title_problem(title)
