"""Test dei modelli pydantic."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from wikimeet.archive.models import Event


def _event_data(**overrides) -> dict:
    data = {
        "schema": 1,
        "id": "evento-prova-a1b2",
        "tipo": "ufficiale",
        "titolo": "Evento di prova",
        "fonte": {
            "id": "F08",
            "url": "https://example.org/evento",
            "tipo_url": "organizzatore",
            "controllato_il": "2026-11-13",
        },
        "revisione": {"stato": "approvato", "da": "prova", "il": "2026-11-13"},
        "occorrenze": [{"id": "o1", "data": "2026-11-20", "stato": "confermato"}],
    }
    data.update(overrides)
    return data


def _event(**overrides):
    return Event.model_validate(_event_data(**overrides))


def test_unknown_keys_are_rejected_at_any_level():
    with pytest.raises(ValidationError):
        _event(autore="x")
    with pytest.raises(ValidationError):
        _event(
            fonte={
                "id": "F08",
                "url": "https://example.org",
                "tipo_url": "sede",
                "controllato_il": "2026-11-13",
                "extra": True,
            }
        )
    with pytest.raises(ValidationError):
        _event(occorrenze=[{"id": "o1", "data": "2026-11-20", "sala": "x"}])


def test_event_id_must_follow_the_pattern():
    with pytest.raises(ValidationError):
        _event(id="Evento-Maiuscolo")


def test_internal_field_names_are_not_accepted_as_keys():
    data = _event_data()
    data.pop("schema")
    data["schema_version"] = 1
    with pytest.raises(ValidationError):
        Event.model_validate(data)


def test_invalid_dates_are_rejected():
    with pytest.raises(ValidationError):
        _event(occorrenze=[{"id": "o1", "data": "2026-02-30", "stato": "confermato"}])
    with pytest.raises(ValidationError):
        _event(
            fonte={
                "id": "F08",
                "url": "https://example.org",
                "tipo_url": "sede",
                "controllato_il": "13/11/2026",
            }
        )


def test_occurrence_id_must_follow_the_pattern():
    with pytest.raises(ValidationError):
        _event(occorrenze=[{"id": "x1", "data": "2026-11-20", "stato": "confermato"}])


def test_review_state_values():
    with pytest.raises(ValidationError):
        _event(revisione={"stato": "pubblicato"})


def test_ritrovo_is_accepted_by_the_model():
    event = _event(tipo="ritrovo")
    assert event.tipo == "ritrovo"
