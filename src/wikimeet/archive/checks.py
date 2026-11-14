"""Controlli che riguardano l'archivio nel suo insieme e le regole dell'evento."""

from __future__ import annotations

import calendar
import datetime as dt
from collections import Counter
from urllib.parse import urlsplit

from .models import SOURCE_ID_PATTERN, Event, Occurrence, Period, Source
from .sources import is_publishable
from .store import Archive, Diagnostic

MIN_YEAR = 2026
FAR_FUTURE_MONTHS = 18
TITLE_MIN_LENGTH = 3
TITLE_MAX_LENGTH = 140
NOTE_MAX_LENGTH = 160


def _as_date(value: str | dt.date) -> dt.date:
    if isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(value)


def _add_months(day: dt.date, months: int) -> dt.date:
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(day.day, last_day))


def _is_absolute_http_url(value: str) -> bool:
    parts = urlsplit(value)
    return parts.scheme in {"http", "https"} and bool(parts.netloc)


def _check_occurrence(
    path,
    occurrence: Occurrence,
    index: int,
    today: dt.date,
    diagnostics: list[Diagnostic],
) -> None:
    field_prefix = f"occorrenze.{index}"
    date = dt.date.fromisoformat(occurrence.data)

    if date.year < MIN_YEAR:
        diagnostics.append(
            Diagnostic(
                path=path,
                field=f"{field_prefix}.data",
                message=f"data con anno precedente al {MIN_YEAR}",
            )
        )
    if date > _add_months(today, FAR_FUTURE_MONTHS):
        diagnostics.append(
            Diagnostic(
                path=path,
                field=f"{field_prefix}.data",
                message=f"data oltre {FAR_FUTURE_MONTHS} mesi da oggi",
                severity="avviso",
            )
        )
    if occurrence.ora_fine is not None and occurrence.ora_inizio is None:
        diagnostics.append(
            Diagnostic(
                path=path,
                field=f"{field_prefix}.ora_fine",
                message="ora di fine senza ora di inizio",
            )
        )
    if occurrence.tutto_il_giorno is True and (
        occurrence.ora_inizio is not None or occurrence.ora_fine is not None
    ):
        diagnostics.append(
            Diagnostic(
                path=path,
                field=f"{field_prefix}.tutto_il_giorno",
                message="«tutto il giorno» insieme a un'ora",
            )
        )
    if (
        occurrence.ora_inizio is not None
        and occurrence.ora_fine is not None
        and occurrence.ora_fine < occurrence.ora_inizio
    ):
        diagnostics.append(
            Diagnostic(
                path=path,
                field=f"{field_prefix}.ora_fine",
                message="ora di fine precedente all'ora di inizio, può superare la mezzanotte",
                severity="avviso",
            )
        )


def _check_period(
    path,
    period: Period,
    today: dt.date,
    diagnostics: list[Diagnostic],
) -> None:
    start = dt.date.fromisoformat(period.dal)
    end = dt.date.fromisoformat(period.al)
    if start > end:
        diagnostics.append(
            Diagnostic(
                path=path,
                field="periodo.dal",
                message="la data di inizio è successiva alla data di fine",
            )
        )
    for field_name, value in (("periodo.dal", start), ("periodo.al", end)):
        if value.year < MIN_YEAR:
            diagnostics.append(
                Diagnostic(
                    path=path,
                    field=field_name,
                    message=f"data con anno precedente al {MIN_YEAR}",
                )
            )
    if start > _add_months(today, FAR_FUTURE_MONTHS):
        diagnostics.append(
            Diagnostic(
                path=path,
                field="periodo.dal",
                message=f"data oltre {FAR_FUTURE_MONTHS} mesi da oggi",
                severity="avviso",
            )
        )


def _check_event(
    path,
    event: Event,
    today: dt.date,
    category_ids: set[str] | None,
    sources: dict[str, Source] | None,
    diagnostics: list[Diagnostic],
) -> None:
    if path.stem != event.id:
        diagnostics.append(
            Diagnostic(
                path=path,
                field="id",
                message="l'id non coincide con il nome del file",
            )
        )

    if len(event.titolo) < TITLE_MIN_LENGTH:
        diagnostics.append(
            Diagnostic(
                path=path,
                field="titolo",
                message=f"titolo più corto di {TITLE_MIN_LENGTH} caratteri",
            )
        )
    elif len(event.titolo) > TITLE_MAX_LENGTH:
        diagnostics.append(
            Diagnostic(
                path=path,
                field="titolo",
                message=f"titolo più lungo di {TITLE_MAX_LENGTH} caratteri",
            )
        )
    if "\n" in event.titolo or "\r" in event.titolo:
        diagnostics.append(
            Diagnostic(path=path, field="titolo", message="il titolo contiene un ritorno a capo")
        )

    if event.tipo == "ritrovo":
        diagnostics.append(Diagnostic(path=path, field="tipo", message="riservato alla fase 5"))

    has_occurrences = bool(event.occorrenze)
    has_period = event.periodo is not None
    if has_occurrences and has_period:
        diagnostics.append(
            Diagnostic(
                path=path,
                field="occorrenze",
                message="presenti sia occorrenze sia periodo",
            )
        )
    elif not has_occurrences and not has_period:
        diagnostics.append(
            Diagnostic(
                path=path,
                field="occorrenze",
                message="manca sia occorrenze sia periodo",
            )
        )

    if event.occorrenze:
        seen: dict[str, int] = {}
        for index, occurrence in enumerate(event.occorrenze):
            _check_occurrence(path, occurrence, index, today, diagnostics)
            if occurrence.id in seen:
                diagnostics.append(
                    Diagnostic(
                        path=path,
                        field=f"occorrenze.{index}.id",
                        message="id dell'occorrenza duplicato nell'evento",
                    )
                )
            else:
                seen[occurrence.id] = index

    if event.periodo is not None:
        _check_period(path, event.periodo, today, diagnostics)

    source_id_is_valid = bool(SOURCE_ID_PATTERN.fullmatch(event.fonte.id))
    if not source_id_is_valid:
        diagnostics.append(
            Diagnostic(
                path=path,
                field="fonte.id",
                message="id della fonte non conforme a F seguito da due cifre",
            )
        )
    elif sources is not None:
        source = sources.get(event.fonte.id)
        if source is None:
            diagnostics.append(
                Diagnostic(
                    path=path,
                    field="fonte.id",
                    message="fonte non presente in archivio/fonti/",
                )
            )
        elif event.revisione.stato == "approvato" and not is_publishable(source):
            diagnostics.append(
                Diagnostic(
                    path=path,
                    field="fonte.id",
                    message=(
                        "evento approvato di una fonte non pubblicabile "
                        f"(regola «{source.pubblicazione.regola}», "
                        f"adesione «{source.pubblicazione.adesione}»)"
                    ),
                    severity="avviso",
                )
            )
    if not _is_absolute_http_url(event.fonte.url):
        diagnostics.append(
            Diagnostic(
                path=path,
                field="fonte.url",
                message="url della fonte non assoluto o non http(s)",
            )
        )
    if dt.date.fromisoformat(event.fonte.controllato_il) > today:
        diagnostics.append(
            Diagnostic(
                path=path,
                field="fonte.controllato_il",
                message="data di controllo successiva a oggi",
            )
        )

    review = event.revisione
    if review.stato in {"approvato", "ritirato"} and (review.da is None or review.il is None):
        diagnostics.append(
            Diagnostic(
                path=path,
                field="revisione",
                message=f"stato «{review.stato}» senza «da» e «il»",
            )
        )
    if review.stato == "ritirato" and review.motivo is None:
        diagnostics.append(
            Diagnostic(
                path=path,
                field="revisione.motivo",
                message="stato «ritirato» senza motivo",
            )
        )

    if category_ids is not None and event.categoria is not None:
        if event.categoria not in category_ids:
            diagnostics.append(
                Diagnostic(
                    path=path,
                    field="categoria",
                    message="categoria non presente in archivio/categorie.toml",
                )
            )

    if event.nota is not None and len(event.nota) > NOTE_MAX_LENGTH:
        diagnostics.append(
            Diagnostic(
                path=path,
                field="nota",
                message=f"nota oltre {NOTE_MAX_LENGTH} caratteri",
            )
        )

    place_is_empty = event.luogo is None or all(
        getattr(event.luogo, name) is None for name in ("nome", "indirizzo", "comune", "zona")
    )
    if event.revisione.stato == "approvato" and place_is_empty:
        diagnostics.append(
            Diagnostic(
                path=path,
                field="luogo",
                message="luogo assente in un evento approvato",
                severity="avviso",
            )
        )


def _check_duplicate_ids(archive: Archive, diagnostics: list[Diagnostic]) -> None:
    counts: Counter[str] = Counter(
        loaded.event.id for loaded in archive.events if loaded.event is not None
    )
    for loaded in archive.events:
        event = loaded.event
        if event is not None and counts[event.id] > 1:
            diagnostics.append(
                Diagnostic(
                    path=loaded.path,
                    field="id",
                    message="id duplicato nell'archivio",
                )
            )


def _check_sources(archive: Archive, diagnostics: list[Diagnostic]) -> dict[str, Source] | None:
    """Controlla il registro e restituisce l'indice delle fonti, se valido."""
    if not archive.sources_ok:
        return None
    sources: dict[str, Source] = {}
    counts: Counter[str] = Counter()
    for loaded in archive.sources:
        source = loaded.source
        if source is None:
            continue
        counts[source.id] += 1
        if not SOURCE_ID_PATTERN.fullmatch(source.id):
            diagnostics.append(
                Diagnostic(
                    path=loaded.path,
                    field="id",
                    message="id della fonte non conforme a F seguito da due cifre",
                )
            )
        if loaded.path.stem != source.id:
            diagnostics.append(
                Diagnostic(
                    path=loaded.path,
                    field="id",
                    message="l'id non coincide con il nome del file",
                )
            )
        if (
            source.pubblicazione.adesione == "rifiutata"
            and source.pubblicazione.regola != "sospesa"
        ):
            diagnostics.append(
                Diagnostic(
                    path=loaded.path,
                    field="pubblicazione.adesione",
                    message="adesione «rifiutata» con regola diversa da «sospesa»",
                )
            )
        sources.setdefault(source.id, source)
    for loaded in archive.sources:
        source = loaded.source
        if source is not None and counts[source.id] > 1:
            diagnostics.append(
                Diagnostic(
                    path=loaded.path,
                    field="id",
                    message="id duplicato nell'archivio delle fonti",
                )
            )
    return sources


def validate_archive(archive: Archive, oggi: str | dt.date) -> list[Diagnostic]:
    """Restituisce gli errori e gli avvisi dell'archivio, senza modificarlo."""
    today = _as_date(oggi)
    diagnostics: list[Diagnostic] = list(archive.diagnostics)

    _check_duplicate_ids(archive, diagnostics)
    sources = _check_sources(archive, diagnostics)

    category_ids = (
        {category.id for category in archive.categories} if archive.categories_ok else None
    )
    for loaded in archive.events:
        if loaded.event is None:
            continue
        _check_event(loaded.path, loaded.event, today, category_ids, sources, diagnostics)
    return diagnostics
