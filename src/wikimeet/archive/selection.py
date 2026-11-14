"""Selezione di ciò che può andare in bacheca."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from .models import Event, Occurrence, Period
from .sources import is_publishable, source_by_id
from .store import Archive


@dataclass(frozen=True)
class PublishedItem:
    """Un'apparizione in bacheca: un'occorrenza oppure un periodo."""

    event: Event
    data: str
    occurrence: Occurrence | None = None
    period: Period | None = None

    @property
    def ora_inizio(self) -> str | None:
        return self.occurrence.ora_inizio if self.occurrence is not None else None


def _sort_key(item: PublishedItem) -> tuple[str, bool, str, str, str]:
    ora = item.ora_inizio
    return (item.data, ora is None, ora or "", item.event.titolo, item.event.id)


def published_items(archive: Archive, oggi: str | dt.date) -> list[PublishedItem]:
    """Restituisce gli elementi pubblicabili, in ordine cronologico stabile."""
    today = oggi.isoformat() if isinstance(oggi, dt.date) else oggi
    sources = source_by_id(archive)
    items: list[PublishedItem] = []
    for loaded in archive.events:
        event = loaded.event
        if event is None or event.revisione.stato != "approvato":
            continue
        if not is_publishable(sources.get(event.fonte.id)):
            continue
        if event.occorrenze:
            for occurrence in event.occorrenze:
                if occurrence.data >= today:
                    items.append(
                        PublishedItem(event=event, data=occurrence.data, occurrence=occurrence)
                    )
        elif event.periodo is not None and event.periodo.al >= today:
            items.append(PublishedItem(event=event, data=event.periodo.dal, period=event.periodo))
    items.sort(key=_sort_key)
    return items
