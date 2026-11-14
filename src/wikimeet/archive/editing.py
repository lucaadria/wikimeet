"""Operazioni di inserimento e revisione, pure e deterministiche.

Le funzioni ricevono modelli e restituiscono modelli: non leggono file, non
scrivono, non guardano l'orologio. La scrittura su disco resta in ``store.py``.
"""

from __future__ import annotations

import datetime as dt
import itertools
import re
import unicodedata
from dataclasses import dataclass, field

from .checks import validate_archive
from .models import Event, Occurrence
from .sources import source_by_id
from .store import Archive, Diagnostic, LoadedEvent


class EditingError(Exception):
    """Operazione non possibile sull'archivio o sull'evento."""


@dataclass(frozen=True)
class DuplicatePair:
    first: Event
    second: Event
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class DeadlineItem:
    event: Event
    data: str
    giorni_dal_controllo: int


@dataclass
class EditingResult:
    event: Event
    changed: bool
    notes: list[str] = field(default_factory=list)


def find_loaded_event(archive: Archive, identifier: str) -> LoadedEvent:
    for loaded in archive.events:
        if loaded.event is not None and loaded.event.id == identifier:
            return loaded
    raise EditingError(f"evento «{identifier}» non trovato")


def find_equivalent_event(
    archive: Archive,
    *,
    fonte_id: str,
    url: str,
    titolo: str,
    data: str | None = None,
    ora: str | None = None,
    fine: str | None = None,
    dal: str | None = None,
    al: str | None = None,
) -> LoadedEvent | None:
    """Trova un evento identico a quello che ``wm nuovo`` starebbe creando."""
    for loaded in archive.events:
        event = loaded.event
        if event is None:
            continue
        if event.fonte.id != fonte_id or event.fonte.url != url or event.titolo != titolo:
            continue
        if data is not None:
            for occurrence in event.occorrenze or []:
                if (
                    occurrence.data == data
                    and occurrence.ora_inizio == ora
                    and occurrence.ora_fine == fine
                ):
                    return loaded
        elif dal is not None and event.periodo is not None:
            if event.periodo.dal == dal and event.periodo.al == al:
                return loaded
    return None


def first_date(event: Event) -> str | None:
    if event.occorrenze:
        return min(occurrence.data for occurrence in event.occorrenze)
    if event.periodo is not None:
        return event.periodo.dal
    return None


def next_occurrence_id(event: Event) -> str:
    highest = 0
    for occurrence in event.occorrenze or []:
        highest = max(highest, int(occurrence.id[1:]))
    return f"o{highest + 1}"


def make_occurrence(
    identifier: str,
    data: str,
    ora: str | None = None,
    fine: str | None = None,
) -> Occurrence:
    item: dict[str, object] = {"id": identifier, "data": data, "stato": "confermato"}
    if ora is not None:
        item["ora_inizio"] = ora
    if fine is not None:
        item["ora_fine"] = fine
    return Occurrence.model_validate(item)


def make_event(
    *,
    identifier: str,
    titolo: str,
    fonte_id: str,
    url: str,
    tipo_url: str,
    controllato_il: str,
    categoria: str | None = None,
    nota: str | None = None,
    luogo: dict[str, str] | None = None,
    occorrenze: list[dict[str, str]] | None = None,
    periodo: dict[str, str] | None = None,
) -> Event:
    data: dict[str, object] = {
        "schema": 1,
        "id": identifier,
        "tipo": "ufficiale",
        "titolo": titolo,
        "fonte": {
            "id": fonte_id,
            "url": url,
            "tipo_url": tipo_url,
            "controllato_il": controllato_il,
        },
        "revisione": {"stato": "bozza"},
    }
    if categoria is not None:
        data["categoria"] = categoria
    if nota is not None:
        data["nota"] = nota
    if luogo:
        data["luogo"] = {key: value for key, value in luogo.items() if value is not None}
    if occorrenze is not None:
        data["occorrenze"] = occorrenze
    if periodo is not None:
        data["periodo"] = periodo
    return Event.model_validate(data)


def _copy(event: Event) -> Event:
    return event.model_copy(deep=True)


def add_occurrence(
    event: Event,
    data: str,
    ora: str | None = None,
    fine: str | None = None,
) -> EditingResult:
    if event.periodo is not None:
        raise EditingError("l'evento ha un periodo: non può avere anche occorrenze")
    result = _copy(event)
    result.occorrenze = list(result.occorrenze or [])
    for occurrence in result.occorrenze:
        if occurrence.data == data and occurrence.ora_inizio == ora and occurrence.ora_fine == fine:
            return EditingResult(event=result, changed=False, notes=["occorrenza già presente"])
    identifier = next_occurrence_id(result)
    result.occorrenze.append(make_occurrence(identifier, data, ora, fine))
    return EditingResult(event=result, changed=True, notes=[f"aggiunta l'occorrenza {identifier}"])


def approve(event: Event, da: str, il: str) -> EditingResult:
    if event.revisione.stato == "approvato" and event.revisione.da == da:
        return EditingResult(event=_copy(event), changed=False, notes=["evento già approvato"])
    result = _copy(event)
    result.revisione.stato = "approvato"
    result.revisione.da = da
    result.revisione.il = il
    result.revisione.motivo = None
    return EditingResult(event=result, changed=True, notes=[f"approvato da {da} il {il}"])


def set_time(
    event: Event,
    occurrence_id: str,
    ora: str | None = None,
    fine: str | None = None,
    senza_ora: bool = False,
) -> EditingResult:
    result = _copy(event)
    occurrence = _find_occurrence(result, occurrence_id)
    if senza_ora:
        occurrence.ora_inizio = None
        occurrence.ora_fine = None
        return EditingResult(event=result, changed=True, notes=["ora rimossa"])
    if ora is None:
        raise EditingError("serve --ora oppure --senza-ora")
    occurrence.ora_inizio = ora
    if fine is not None:
        occurrence.ora_fine = fine
    return EditingResult(
        event=result, changed=True, notes=[f"orario di {occurrence_id} aggiornato"]
    )


def cancel(
    event: Event, occurrence_id: str | None = None, nota: str | None = None
) -> EditingResult:
    result = _copy(event)
    if occurrence_id is not None:
        occurrence = _find_occurrence(result, occurrence_id)
        occurrence.stato = "annullato"
        if nota is not None:
            occurrence.nota_stato = nota
        return EditingResult(event=result, changed=True, notes=[f"{occurrence_id} annullata"])

    if result.periodo is not None:
        result.periodo.stato = "annullato"
        if nota is not None:
            result.periodo.nota_stato = nota
        return EditingResult(event=result, changed=True, notes=["periodo annullato"])
    if not result.occorrenze:
        raise EditingError("l'evento non ha occorrenze né periodo")
    for occurrence in result.occorrenze:
        occurrence.stato = "annullato"
        if nota is not None:
            occurrence.nota_stato = nota
    return EditingResult(event=result, changed=True, notes=["tutte le occorrenze annullate"])


def postpone(
    event: Event,
    occurrence_id: str,
    new_date: str | None = None,
    new_time: str | None = None,
    nota: str | None = None,
) -> EditingResult:
    if new_time is not None and new_date is None:
        raise EditingError("--ora richiede --al: indica la nuova data")
    result = _copy(event)
    occurrence = _find_occurrence(result, occurrence_id)
    occurrence.stato = "rinviato"
    if nota is not None:
        occurrence.nota_stato = nota
    notes = [f"{occurrence_id} rinviata"]
    if new_date is not None:
        start = new_time if new_time is not None else occurrence.ora_inizio
        end = None if new_time is not None else occurrence.ora_fine
        existing = [
            item
            for item in result.occorrenze or []
            if item.data == new_date
            and item.ora_inizio == start
            and item.ora_fine == end
            and item.stato == "confermato"
        ]
        if not existing:
            result.occorrenze = list(result.occorrenze or [])
            identifier = next_occurrence_id(result)
            added = make_occurrence(identifier, new_date, start, end)
            if new_time is None and occurrence.tutto_il_giorno is True:
                added.tutto_il_giorno = True
            result.occorrenze.append(added)
            notes.append(f"aggiunta l'occorrenza {identifier} al {new_date}")
    return EditingResult(event=result, changed=True, notes=notes)


def retire(event: Event, da: str, motivo: str, il: str) -> EditingResult:
    review = event.revisione
    if review.stato == "ritirato" and review.da == da and review.motivo == motivo:
        return EditingResult(event=_copy(event), changed=False, notes=["evento già ritirato"])
    result = _copy(event)
    result.revisione.stato = "ritirato"
    result.revisione.da = da
    result.revisione.il = il
    result.revisione.motivo = motivo
    return EditingResult(event=result, changed=True, notes=["evento ritirato"])


def mark_source_checked(event: Event, il: str) -> EditingResult:
    result = _copy(event)
    if result.fonte.controllato_il == il:
        return EditingResult(event=result, changed=False, notes=["controllo già registrato"])
    result.fonte.controllato_il = il
    return EditingResult(event=result, changed=True, notes=[f"controllo registrato al {il}"])


def _find_occurrence(event: Event, occurrence_id: str) -> Occurrence:
    for occurrence in event.occorrenze or []:
        if occurrence.id == occurrence_id:
            return occurrence
    raise EditingError(f"occorrenza «{occurrence_id}» non trovata")


def normalize_title(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    without_marks = "".join(char for char in decomposed if not unicodedata.combining(char))
    cleaned = re.sub(r"[^a-z0-9 ]+", " ", without_marks.lower())
    return " ".join(cleaned.split())


def _normalize_place(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = normalize_title(value)
    return normalized or None


def _duplicate_reasons(first: Event, second: Event, data: str) -> tuple[str, ...]:
    reasons: list[str] = []
    if first.fonte.url == second.fonte.url:
        reasons.append("stesso url della fonte")
    if normalize_title(first.titolo) == normalize_title(second.titolo):
        reasons.append("titolo uguale dopo la normalizzazione")
    for left in first.occorrenze or []:
        if left.data != data:
            continue
        for right in second.occorrenze or []:
            if right.data != data:
                continue
            if (
                left.ora_inizio is not None
                and left.ora_inizio == right.ora_inizio
                and _normalize_place(first.luogo.nome if first.luogo else None) is not None
                and _normalize_place(first.luogo.nome if first.luogo else None)
                == _normalize_place(second.luogo.nome if second.luogo else None)
            ):
                if "stessa ora e stesso luogo" not in reasons:
                    reasons.append("stessa ora e stesso luogo")
    return tuple(reasons)


def find_duplicates(events: list[Event]) -> list[DuplicatePair]:
    pairs: list[DuplicatePair] = []
    for first, second in itertools.combinations(sorted(events, key=lambda item: item.id), 2):
        dates = {occurrence.data for occurrence in first.occorrenze or []} & {
            occurrence.data for occurrence in second.occorrenze or []
        }
        for data in sorted(dates):
            reasons = _duplicate_reasons(first, second, data)
            if reasons:
                pairs.append(DuplicatePair(first=first, second=second, reasons=reasons))
                break
    return pairs


def deadlines(
    events: list[Event],
    oggi: str | dt.date,
    entro: int = 3,
    piu_vecchi_di: int = 4,
) -> list[DeadlineItem]:
    today = oggi if isinstance(oggi, dt.date) else dt.date.fromisoformat(oggi)
    items: list[DeadlineItem] = []
    for event in events:
        if event.revisione.stato != "approvato":
            continue
        days_since = (today - dt.date.fromisoformat(event.fonte.controllato_il)).days
        if days_since <= piu_vecchi_di:
            continue
        upcoming: list[str] = []
        for occurrence in event.occorrenze or []:
            delta = (dt.date.fromisoformat(occurrence.data) - today).days
            if 0 <= delta <= entro:
                upcoming.append(occurrence.data)
        if event.periodo is not None:
            delta = (dt.date.fromisoformat(event.periodo.dal) - today).days
            if 0 <= delta <= entro:
                upcoming.append(event.periodo.dal)
        if upcoming:
            items.append(
                DeadlineItem(
                    event=event,
                    data=min(upcoming),
                    giorni_dal_controllo=days_since,
                )
            )
    return sorted(items, key=lambda item: (item.data, item.event.titolo, item.event.id))


def validate_replacement(
    archive: Archive,
    path,
    event: Event,
    oggi: str | dt.date,
) -> list[Diagnostic]:
    """Gli errori che il file modificato introdurrebbe nell'archivio."""
    events: list[LoadedEvent] = []
    replaced = False
    for loaded in archive.events:
        if loaded.path == path:
            events.append(LoadedEvent(path=path, event=event))
            replaced = True
        else:
            events.append(loaded)
    if not replaced:
        events.append(LoadedEvent(path=path, event=event))
    temporary = Archive(
        root=archive.root,
        events=events,
        categories=archive.categories,
        categories_ok=archive.categories_ok,
        sources=archive.sources,
        sources_ok=archive.sources_ok,
        diagnostics=archive.diagnostics,
    )
    diagnostics = validate_archive(temporary, oggi)
    return [item for item in diagnostics if item.severity == "errore" and item.path == path]


def source_for_event(archive: Archive, event: Event):
    return source_by_id(archive).get(event.fonte.id)
