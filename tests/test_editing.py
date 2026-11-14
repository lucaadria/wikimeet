"""Test delle funzioni pure di inserimento e revisione."""

from __future__ import annotations

from pathlib import Path

import pytest

from wikimeet.archive.editing import (
    EditingError,
    add_occurrence,
    find_duplicates,
    find_loaded_event,
    make_event,
    mark_source_checked,
    next_occurrence_id,
    normalize_title,
    postpone,
    set_time,
    validate_replacement,
)
from wikimeet.archive.store import load_archive

ARCHIVE = Path(__file__).parent / "fixtures" / "archivio"
TODAY = "2026-11-13"


def _event(
    identifier: str,
    title: str,
    url: str,
    dates: list[str],
    ora: str | None = None,
    place: str | None = None,
    source: str = "F08",
):
    event = make_event(
        identifier=identifier,
        titolo=title,
        fonte_id=source,
        url=url,
        tipo_url="organizzatore",
        controllato_il=TODAY,
        luogo={"nome": place} if place else None,
        occorrenze=[
            {"id": f"o{index + 1}", "data": date, "ora_inizio": ora or "", "stato": "confermato"}
            if ora
            else {"id": f"o{index + 1}", "data": date, "stato": "confermato"}
            for index, date in enumerate(dates)
        ],
    )
    return event


def test_normalize_title_removes_accents_punctuation_and_spaces():
    assert normalize_title("Città d'Arte! 2026") == "citta d arte 2026"
    assert normalize_title("  Città   d’Arte  ") == "citta d arte"


def test_next_occurrence_id_never_reuses_a_number():
    event = _event("prova-a1b2", "Prova", "https://example.org/p", ["2026-11-20"])
    assert next_occurrence_id(event) == "o2"
    event.occorrenze.append(event.occorrenze[0].model_copy(update={"id": "o3"}))
    assert next_occurrence_id(event) == "o4"


def test_add_occurrence_is_idempotent():
    event = _event("prova-a1b2", "Prova", "https://example.org/p", ["2026-11-20"])
    first = add_occurrence(event, "2026-11-21", "10:00")
    assert first.changed is True
    second = add_occurrence(first.event, "2026-11-21", "10:00")
    assert second.changed is False
    assert len(second.event.occorrenze) == 2


def test_add_occurrence_to_a_period_is_rejected():
    event = make_event(
        identifier="prova-a1b2",
        titolo="Prova",
        fonte_id="F08",
        url="https://example.org/p",
        tipo_url="organizzatore",
        controllato_il=TODAY,
        periodo={"dal": "2026-11-20", "al": "2026-11-25", "stato": "confermato"},
    )
    with pytest.raises(EditingError):
        add_occurrence(event, "2026-11-21")


def test_mark_source_checked_is_idempotent():
    event = _event("prova-a1b2", "Prova", "https://example.org/p", ["2026-11-20"])
    first = mark_source_checked(event, "2026-11-20")
    assert first.changed is True
    second = mark_source_checked(first.event, "2026-11-20")
    assert second.changed is False


def test_duplicates_use_url_title_or_time_and_place():
    same_url = [
        _event("uno-a1b2", "Titolo uno", "https://example.org/x", ["2026-11-20"]),
        _event("due-a1b2", "Titolo due", "https://example.org/x", ["2026-11-20"]),
    ]
    assert len(find_duplicates(same_url)) == 1

    same_title = [
        _event("tre-a1b2", "Città d'Arte", "https://example.org/a", ["2026-11-20"]),
        _event("quattro-a1b2", "citta d arte", "https://example.org/b", ["2026-11-20"]),
    ]
    assert len(find_duplicates(same_title)) == 1

    same_time_place = [
        _event("cinque-a1b2", "Uno", "https://example.org/a", ["2026-11-20"], "18:00", "Sala X"),
        _event("sei-a1b2", "Due", "https://example.org/b", ["2026-11-20"], "18:00", "sala x"),
    ]
    assert len(find_duplicates(same_time_place)) == 1


def test_duplicates_ignore_replicas_and_multiple_occurrences():
    replicas = [
        _event("sette-a1b2", "Stesso titolo", "https://example.org/a", ["2026-11-20"]),
        _event("otto-a1b2", "Stesso titolo", "https://example.org/b", ["2026-11-21"]),
    ]
    assert find_duplicates(replicas) == []

    single = _event(
        "nove-a1b2",
        "Due turni",
        "https://example.org/c",
        ["2026-11-20", "2026-11-20"],
        "18:00",
        "Sala Y",
    )
    assert find_duplicates([single]) == []


def test_periods_do_not_create_duplicates():
    first = make_event(
        identifier="periodo-a1b2",
        titolo="Mostra",
        fonte_id="F08",
        url="https://example.org/mostra",
        tipo_url="organizzatore",
        controllato_il=TODAY,
        periodo={"dal": "2026-11-20", "al": "2026-11-30", "stato": "confermato"},
    )
    second = first.model_copy(deep=True)
    second.id = "periodo-c3d4"
    assert find_duplicates([first, second]) == []


def test_validate_replacement_rejects_all_day_with_time():
    archive = load_archive(ARCHIVE)
    loaded = find_loaded_event(archive, "le-piante-non-sono-animali-verdi-a1b2")
    event = set_time(loaded.event, "o1", "10:00").event
    event.occorrenze[0].tutto_il_giorno = True
    diagnostics = validate_replacement(archive, loaded.path, event, TODAY)
    assert any(item.field == "occorrenze.0.tutto_il_giorno" for item in diagnostics)


def test_postpone_preserves_all_day_flag():
    event = make_event(
        identifier="tutto-il-giorno-a1b2",
        titolo="Tutto il giorno",
        fonte_id="F08",
        url="https://example.org/tutto-il-giorno",
        tipo_url="organizzatore",
        controllato_il=TODAY,
        occorrenze=[
            {"id": "o1", "data": "2026-11-20", "tutto_il_giorno": True, "stato": "confermato"}
        ],
    )
    result = postpone(event, "o1", new_date="2026-11-27")
    assert result.event.occorrenze[-1].data == "2026-11-27"
    assert result.event.occorrenze[-1].tutto_il_giorno is True
