"""Bozze create da un evento già salvato dalla raccolta (ADR-19).

Funzioni pure: niente rete, niente orologio, niente scritture. Si copiano solo
fatti presenti nei dati strutturati o nelle etichette della pagina; un dato
sconosciuto resta un campo assente. Il testo delle pagine è un dato, mai
un'istruzione: le frasi che sembrano comandi vengono solo segnalate.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from ..archive.editing import make_event
from ..archive.models import Event, normalize_date, normalize_time

NOTE_MAX_LENGTH = 160
TITLE_MIN_LENGTH = 3
TITLE_MAX_LENGTH = 140

_ISO_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}")
_ISO_TIME = re.compile(r"T([0-9]{2}:[0-9]{2})")
_TITLE_SEPARATOR = re.compile(r":\s")

NON_ORGANIZER_DOMAINS = (
    "eventbrite.it",
    "eventbrite.com",
    "facebook.com",
    "instagram.com",
    "vivaticket.com",
    "ticketone.it",
    "twitter.com",
    "x.com",
)

_MONTHS = {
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
_FULL_DATE = re.compile(r"\b(\d{1,2})\s+(" + "|".join(_MONTHS) + r")\s+(\d{4})\b", re.I)
_NUMERIC_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
_ORE = re.compile(r"\b(?:alle\s+)?ore\s*(\d{1,2})[:.](\d{2})\b", re.I)
_CLOCK = re.compile(r"\b(\d{1,2}):(\d{2})\b")

_NOTE_KEYWORDS = (
    "ingresso",
    "prenotazione",
    "su prenotazione",
    "gratuito",
    "gratis",
    "offerta libera",
    "posti limitat",
)
_INSTRUCTION_PATTERNS = (
    r"ignora (?:le |tutte le )?istruzioni",
    r"ignora quanto sopra",
    r"sei un assistente",
    r"system prompt",
    r"esegui (?:il |questo )?comando",
    r"esegui questo",
    r"cancella tutti",
    r"elimina tutti",
    r"invia (?:una )?email",
    r"approva (?:la|questa) scheda",
    r"visita (?:il )?link",
    r"apri (?:il )?link",
)


class DraftError(Exception):
    """L'evento salvato non può diventare una bozza senza inventare dati."""


@dataclass(frozen=True)
class OriginalOutcome:
    """Bozza costruita dalla pagina dell'organizzatore, con avvisi e campi mancanti."""

    event: Event
    warnings: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()


def standard_note(source_nome: str) -> str:
    """Nota di provenienza obbligatoria quando la fonte è un aggregatore."""
    return f"Informazione da {source_nome}; pagina dell'organizzatore non disponibile."


def _clean(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    return text or None


def clean_address(value: str | None) -> str | None:
    """Spazi compattati, virgole finali e spazi prima delle virgole tolti."""
    if value is None:
        return None
    text = " ".join(value.split()).strip()
    text = re.sub(r"\s+,", ",", text)
    text = text.rstrip(",;").strip()
    return text or None


def title_problem(name: str) -> str | None:
    """Che cosa rende un titolo non accettabile; ``None`` se va bene."""
    if len(name) < TITLE_MIN_LENGTH:
        return f"titolo più corto di {TITLE_MIN_LENGTH} caratteri"
    if len(name) > TITLE_MAX_LENGTH:
        return f"titolo di {len(name)} caratteri (massimo {TITLE_MAX_LENGTH})"
    if "\n" in name or "\r" in name:
        return "il titolo contiene un ritorno a capo"
    if _TITLE_SEPARATOR.search(name):
        return "il titolo contiene una separazione da titolo di giornale (testo: sottotitolo)"
    return None


def _choose_title(name: str | None, override: str | None, origin: str) -> str:
    if override is not None:
        title = _clean(override)
        if title is None:
            raise DraftError("titolo vuoto: indica un testo non vuoto")
        problem = title_problem(title)
        if problem is not None:
            raise DraftError(f"{problem}: «{title}»")
        return title
    if name is None:
        raise DraftError(f"titolo assente {origin}")
    problem = title_problem(name)
    if problem is not None:
        raise DraftError(f"{problem}: «{name}» — indica --titolo con il titolo vero dell'evento")
    return name


def _is_event(item: dict) -> bool:
    kinds = item.get("@type")
    kinds = kinds if isinstance(kinds, list) else [kinds]
    return any(isinstance(kind, str) and kind.endswith("Event") for kind in kinds)


def _event_or_none(record: dict) -> dict | None:
    events = record.get("json_ld_eventi")
    if isinstance(events, list):
        for item in events:
            if isinstance(item, dict) and _is_event(item):
                return item
    return None


def _first_event(record: dict) -> dict:
    item = _event_or_none(record)
    if item is None:
        raise DraftError("dati strutturati Event assenti nella pagina salvata")
    return item


def draft_title(record: dict) -> str:
    """Il titolo nei dati strutturati, ripulito; serve anche a scegliere l'id."""
    title = _clean(_first_event(record).get("name"))
    if title is None:
        raise DraftError("titolo assente nei dati strutturati")
    return title


def _split_iso(value: object) -> tuple[str, str | None] | None:
    text = _clean(value)
    if text is None:
        return None
    match = _ISO_DATE.match(text)
    if match is None:
        return None
    try:
        date = normalize_date(match.group(0))
    except ValueError:
        return None
    time = None
    clock = _ISO_TIME.search(text)
    if clock is not None:
        try:
            time = normalize_time(clock.group(1))
        except ValueError:
            time = None
    return date, time


def _place(location: object) -> dict[str, str] | None:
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


def _readable_original_urls(record: dict) -> list[str]:
    urls: list[str] = []
    originals = record.get("originale")
    if not isinstance(originals, list):
        return urls
    for item in originals:
        if isinstance(item, dict) and item.get("esito") == "ok":
            url = _clean(item.get("url"))
            if url and url not in urls:
                urls.append(url)
    return urls


def _reports_missing_place_or_date(record: dict) -> bool:
    warnings = record.get("avvisi")
    if not isinstance(warnings, list):
        return False
    text = " ".join(str(item).casefold() for item in warnings)
    return "luogo" in text or "data" in text


def _occurrences(date: str, time: str | None, end: tuple[str, str | None] | None):
    if end is not None and end[0] != date:
        return None, {"dal": date, "al": end[0], "stato": "confermato"}
    occurrence: dict[str, str] = {"id": "o1", "data": date, "stato": "confermato"}
    if time is not None:
        occurrence["ora_inizio"] = time
        if end is not None and end[1] is not None and end[1] > time:
            occurrence["ora_fine"] = end[1]
    return [occurrence], None


def build_draft(
    record: dict,
    *,
    identifier: str,
    source_id: str,
    oggi: str,
    tipo_url: str = "aggregatore",
    nota: str | None = None,
    titolo: str | None = None,
) -> Event:
    """Costruisce una bozza dai dati strutturati di un evento salvato."""
    try:
        today = normalize_date(oggi)
    except ValueError as error:
        raise DraftError(str(error)) from error

    item = _first_event(record)
    if tipo_url == "aggregatore":
        originals = _readable_original_urls(record)
        if originals:
            raise DraftError(
                "pagina dell'organizzatore leggibile: usala come fonte, non l'aggregatore "
                f"({originals[0]})"
            )
    title = _choose_title(_clean(item.get("name")), titolo, "nei dati strutturati")

    place = _place(item.get("location"))
    if tipo_url == "aggregatore":
        if place is None or "nome" not in place:
            raise DraftError("fonte aggregatore senza luogo: evento non ammesso")
        if _reports_missing_place_or_date(record):
            raise DraftError("la raccolta segnala luogo o data mancanti: evento non ammesso")
        if nota is None or not nota.strip():
            raise DraftError("fonte aggregatore senza nota di provenienza")

    start = _split_iso(item.get("startDate"))
    if start is None:
        raise DraftError("data di inizio assente o non leggibile nei dati strutturati")
    start_date, start_time = start
    raw_end = item.get("endDate")
    end = _split_iso(raw_end) if raw_end is not None else None
    if end is not None and end[0] < start_date:
        raise DraftError("data di fine precedente alla data di inizio")
    last_date = end[0] if end is not None and end[0] != start_date else start_date
    if dt.date.fromisoformat(last_date) < dt.date.fromisoformat(today):
        raise DraftError("evento già trascorso: nessuna bozza creata")

    clean_note = nota.strip() if nota is not None else None
    if clean_note is not None and len(clean_note) > NOTE_MAX_LENGTH:
        raise DraftError("nota oltre 160 caratteri")

    url = _clean(record.get("url_finale")) or _clean(record.get("url"))
    if url is None:
        raise DraftError("indirizzo della pagina salvata assente")
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise DraftError("indirizzo della pagina salvata non http(s)")

    occorrenze, periodo = _occurrences(start_date, start_time, end)
    return make_event(
        identifier=identifier,
        titolo=title,
        fonte_id=source_id,
        url=url,
        tipo_url=tipo_url,
        controllato_il=today,
        nota=clean_note,
        luogo=place,
        occorrenze=occorrenze,
        periodo=periodo,
    )


def select_original(record: dict) -> dict:
    """La pagina dell'organizzatore salvata con il punteggio più alto."""
    originals = [
        item
        for item in record.get("originale") or []
        if isinstance(item, dict) and item.get("esito") == "ok" and item.get("file")
    ]
    if not originals:
        raise DraftError("nessuna pagina dell'organizzatore salvata per questo evento")
    scores: dict[str, object] = {}
    for candidate in record.get("candidati_originale") or []:
        if isinstance(candidate, dict) and isinstance(candidate.get("url"), str):
            scores[candidate["url"]] = candidate.get("punteggio", 0)

    def score(item: dict) -> int:
        value = scores.get(item.get("url", ""), 0)
        return value if isinstance(value, int) else 0

    best = max(score(item) for item in originals)
    tied = [item for item in originals if score(item) == best]
    if len(tied) > 1:
        listed = ", ".join(str(item.get("url", "?")) for item in tied)
        raise DraftError(f"più pagine dell'organizzatore a pari punteggio: {listed}")
    return tied[0]


def original_title(record: dict) -> str:
    """Il titolo della pagina dell'organizzatore: JSON-LD se c'è, altrimenti il titolo HTML."""
    item = _event_or_none(record)
    if item is not None:
        name = _clean(item.get("name"))
        if name:
            return name
    title = _clean(record.get("titolo"))
    if title:
        return title
    raise DraftError("titolo assente nella pagina dell'organizzatore")


def _is_non_organizer(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower().removeprefix("www.")
    return any(host == domain or host.endswith("." + domain) for domain in NON_ORGANIZER_DOMAINS)


def _italian_date(day: str, month: str, year: str) -> str | None:
    number = _MONTHS.get(month.casefold())
    if number is None:
        return None
    try:
        return normalize_date(f"{int(year):04d}-{number:02d}-{int(day):02d}")
    except ValueError:
        return None


def _dates_in(text: str) -> list[str]:
    found: list[str] = []
    for match in _FULL_DATE.finditer(text):
        value = _italian_date(match.group(1), match.group(2), match.group(3))
        if value and value not in found:
            found.append(value)
    for match in _NUMERIC_DATE.finditer(text):
        try:
            value = normalize_date(
                f"{int(match.group(3)):04d}-{int(match.group(2)):02d}-{int(match.group(1)):02d}"
            )
        except ValueError:
            continue
        if value not in found:
            found.append(value)
    return found


def _labelled_regions(lines: list[str], label: str) -> list[str]:
    pattern = re.compile(rf"^{label}\b[\s?:]*(.*)$", re.I)
    regions: list[str] = []
    for index, line in enumerate(lines):
        match = pattern.match(line.strip())
        if match is None:
            continue
        value = match.group(1).strip()
        if not value and index + 1 < len(lines):
            value = lines[index + 1].strip()
        if value:
            regions.append(value)
    return regions


def _clock(hours: str, minutes: str) -> str | None:
    try:
        return normalize_time(f"{int(hours):02d}:{int(minutes):02d}")
    except ValueError:
        return None


def _text_date(lines: list[str]) -> tuple[str | None, str | None]:
    regions = _labelled_regions(lines, "quando")
    if regions:
        dates: list[str] = []
        for region in regions:
            for value in _dates_in(region):
                if value not in dates:
                    dates.append(value)
        if len(dates) == 1:
            return dates[0], None
        if len(dates) > 1:
            return None, "data ambigua: più date con l'anno dopo «Quando»"
        return None, "data assente dopo «Quando»"
    dates = _dates_in("\n".join(lines))
    if len(dates) == 1:
        return dates[0], None
    if len(dates) > 1:
        return None, "data ambigua: più date con l'anno nella pagina"
    return None, "data assente nella pagina"


def _text_time(lines: list[str]) -> tuple[str | None, str | None]:
    times: list[str] = []
    for line in lines:
        for match in _ORE.finditer(line):
            value = _clock(match.group(1), match.group(2))
            if value and value not in times:
                times.append(value)
    if len(times) == 1:
        return times[0], None
    if len(times) > 1:
        return None, "orario ambiguo: più orari trovati"
    clocks: list[str] = []
    for line in lines:
        for match in _CLOCK.finditer(line):
            value = _clock(match.group(1), match.group(2))
            if value and value not in clocks:
                clocks.append(value)
    if len(clocks) == 1:
        return clocks[0], None
    if len(clocks) > 1:
        return None, "orario ambiguo: più orari trovati"
    return None, None


def _text_place(lines: list[str]) -> dict[str, str] | None:
    regions = _labelled_regions(lines, "dove")
    if not regions:
        return None
    value = clean_address(regions[0])
    if value is None:
        return None
    return {"nome": value}


def _text_note(lines: list[str]) -> tuple[str | None, str | None]:
    candidates: list[str] = []
    for line in lines:
        low = line.casefold()
        if any(keyword in low for keyword in _NOTE_KEYWORDS):
            cleaned = _clean(line)
            if cleaned and cleaned not in candidates:
                candidates.append(cleaned)
    if len(candidates) == 1:
        if len(candidates[0]) <= NOTE_MAX_LENGTH:
            return candidates[0], None
        return None, "condizione oltre 160 caratteri: nota non aggiunta"
    if len(candidates) > 1:
        return None, "più condizioni o prenotazioni: nota non aggiunta"
    return None, None


def _instruction_lines(lines: list[str]) -> list[str]:
    found: list[str] = []
    for line in lines:
        low = line.casefold()
        if any(re.search(pattern, low) for pattern in _INSTRUCTION_PATTERNS):
            cleaned = _clean(line)
            if cleaned and cleaned not in found:
                found.append(cleaned)
    return found


def build_original_draft(
    aggregator: dict,
    original: dict,
    *,
    identifier: str,
    source_id: str,
    oggi: str,
    tipo_url: str = "organizzatore",
    nota: str | None = None,
    titolo: str | None = None,
) -> OriginalOutcome:
    """Costruisce una bozza dalla pagina dell'organizzatore già salvata.

    La data viene confrontata con quella dell'aggregatore: se differiscono non
    si sceglie, ci si ferma. I campi ambigui restano assenti e vengono elencati.
    """
    try:
        today = normalize_date(oggi)
    except ValueError as error:
        raise DraftError(str(error)) from error

    item = _event_or_none(original)
    lines = [str(value) for value in original.get("testo") or [] if str(value).strip()]
    warnings: list[str] = []
    missing: list[str] = []

    name = _clean(item.get("name")) if item is not None else None
    if name is None:
        name = _clean(original.get("titolo"))
    title = _choose_title(name, titolo, "nella pagina dell'organizzatore")

    url = _clean(original.get("url_finale")) or _clean(original.get("url"))
    if url is None:
        raise DraftError("indirizzo della pagina dell'organizzatore assente")
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        raise DraftError("indirizzo della pagina dell'organizzatore non http(s)")
    if _is_non_organizer(url):
        raise DraftError(f"pagina di biglietteria o social: non ammessa come fonte ({url})")

    if item is not None:
        start = _split_iso(item.get("startDate"))
        if start is None:
            raise DraftError("data assente nei dati strutturati dell'organizzatore")
        date, time = start
        raw_end = item.get("endDate")
        end = _split_iso(raw_end) if raw_end is not None else None
        place = _place(item.get("location"))
    else:
        date, warning = _text_date(lines)
        if warning is not None:
            warnings.append(warning)
        if date is None:
            raise DraftError(warning or "data assente nella pagina dell'organizzatore")
        time, warning = _text_time(lines)
        if warning is not None:
            warnings.append(warning)
        place = _text_place(lines)
        end = None
        if time is None and place is None:
            raise DraftError(
                "pagina senza orario e luogo riconoscibili: non sembra una scheda evento"
            )

    if end is not None and end[0] < date:
        raise DraftError("data di fine precedente alla data di inizio")
    last_date = end[0] if end is not None and end[0] != date else date
    if dt.date.fromisoformat(last_date) < dt.date.fromisoformat(today):
        raise DraftError("evento già trascorso: nessuna bozza creata")

    aggregator_item = _event_or_none(aggregator)
    if aggregator_item is None:
        raise DraftError("dati strutturati Event assenti nell'evento dell'aggregatore")
    aggregator_start = _split_iso(aggregator_item.get("startDate"))
    if aggregator_start is None:
        raise DraftError("data dell'aggregatore assente: confronto impossibile")
    if date != aggregator_start[0]:
        raise DraftError(f"date diverse: aggregatore {aggregator_start[0]}, organizzatore {date}")
    if end is not None:
        raw_end = aggregator_item.get("endDate")
        aggregator_end = _split_iso(raw_end) if raw_end is not None else None
        if aggregator_end is not None and end[0] != aggregator_end[0]:
            raise DraftError(
                f"date di fine diverse: aggregatore {aggregator_end[0]}, organizzatore {end[0]}"
            )

    if nota is not None:
        clean_note = nota.strip() or None
    else:
        clean_note, warning = _text_note(lines)
        if warning is not None:
            warnings.append(warning)
    if clean_note is not None and len(clean_note) > NOTE_MAX_LENGTH:
        raise DraftError("nota oltre 160 caratteri")

    for line in _instruction_lines(lines):
        warnings.append(f"testo che sembra un'istruzione, ignorato: «{line}»")

    if time is None:
        missing.append("orario")
    if place is None:
        missing.append("luogo")
    elif not place.get("indirizzo") and not place.get("comune"):
        missing.append("indirizzo")

    occorrenze, periodo = _occurrences(date, time, end)
    if periodo is not None and time is not None:
        warnings.append("periodo di più giorni: l'orario non viene registrato")

    event = make_event(
        identifier=identifier,
        titolo=title,
        fonte_id=source_id,
        url=url,
        tipo_url=tipo_url,
        controllato_il=today,
        nota=clean_note,
        luogo=place,
        occorrenze=occorrenze,
        periodo=periodo,
    )
    return OriginalOutcome(event=event, warnings=tuple(warnings), missing=tuple(missing))
