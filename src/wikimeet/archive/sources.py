"""Regole di pubblicazione e controlli sulle fonti del registro."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable

from .models import Source
from .store import Archive


def is_publishable(source: Source | None) -> bool:
    """Dice se gli eventi della fonte possono essere pubblicati.

    Un rifiuto esplicito non si pubblica mai, nemmeno con regola «aperta».
    """
    if source is None:
        return False
    publication = source.pubblicazione
    if publication.adesione == "rifiutata":
        return False
    if publication.regola == "aperta":
        return True
    return publication.regola == "su_adesione" and publication.adesione == "aderente"


def source_by_id(archive: Archive) -> dict[str, Source]:
    """Indice delle fonti caricate; a parità di id vince il primo file."""
    index: dict[str, Source] = {}
    for loaded in archive.sources:
        if loaded.source is not None and loaded.source.id not in index:
            index[loaded.source.id] = loaded.source
    return index


def days_since_control(ultimo_controllo: str, oggi: str | dt.date) -> int:
    """Giorni trascorsi dall'ultimo controllo della fonte."""
    today = oggi if isinstance(oggi, dt.date) else dt.date.fromisoformat(oggi)
    return (today - dt.date.fromisoformat(ultimo_controllo)).days


def due_for_control(
    sources: Iterable[Source], oggi: str | dt.date, giorni: int = 4
) -> list[Source]:
    """Le fonti P1 non controllate da più di ``giorni`` giorni."""
    due = [
        source
        for source in sources
        if source.priorita == "P1" and days_since_control(source.ultimo_controllo, oggi) > giorni
    ]
    return sorted(due, key=lambda source: source.id)
