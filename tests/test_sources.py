"""Test del modello della fonte e della regola di pubblicazione."""

from __future__ import annotations

import copy
import datetime as dt

import pytest
from pydantic import ValidationError

from wikimeet.archive.models import Source
from wikimeet.archive.sources import (
    days_since_control,
    due_for_control,
    is_publishable,
    source_by_id,
)
from wikimeet.archive.store import Archive, LoadedSource

BASE: dict = {
    "schema": 1,
    "id": "F08",
    "nome": "Orto botanico di Padova",
    "url": "https://ortobotanico1545.it/eventi/",
    "curatore": "Orto botanico di Padova",
    "copertura": "Padova.",
    "gruppo": "Università, biblioteche e divulgazione",
    "priorita": "P1",
    "verifica": "D26",
    "raccolta": "Calendario HTML.",
    "note": "Nota di prova.",
    "ultimo_controllo": "2026-11-13",
    "contatto": {"testo": "info@example.org"},
    "riscontro": {
        "titolo": "Evento di prova",
        "url": "https://example.org/evento",
        "quando": "13 novembre 2026",
    },
    "pubblicazione": {
        "regola": "aperta",
        "adesione": "non_contattata",
        "aggiornato_il": "2026-11-13",
    },
}


def _data(**overrides) -> dict:
    data = copy.deepcopy(BASE)
    data.update(overrides)
    return data


def _publication(**overrides) -> dict:
    return _data(pubblicazione={**BASE["pubblicazione"], **overrides})


def test_valid_source_loads():
    source = Source.model_validate(BASE)
    assert source.schema_version == 1
    assert source.id == "F08"
    assert source.pubblicazione.regola == "aperta"
    assert source.contatto.pagina is None


def test_unknown_key_is_rejected():
    with pytest.raises(ValidationError):
        Source.model_validate(_data(extra="x"))


@pytest.mark.parametrize("section", ["contatto", "riscontro", "pubblicazione"])
def test_unknown_nested_key_is_rejected(section: str):
    data = copy.deepcopy(BASE)
    data[section]["extra"] = "x"
    with pytest.raises(ValidationError):
        Source.model_validate(data)


@pytest.mark.parametrize(
    "field, value",
    [
        ("priorita", "P3"),
        ("verifica", "D25"),
    ],
)
def test_invalid_literals_are_rejected(field: str, value: str):
    with pytest.raises(ValidationError):
        Source.model_validate(_data(**{field: value}))


@pytest.mark.parametrize("field", ["regola", "adesione"])
def test_invalid_publication_literals_are_rejected(field: str):
    with pytest.raises(ValidationError):
        Source.model_validate(_publication(**{field: "altro"}))


def test_optional_fields_are_accepted():
    data = _publication(limiti="Nessuna foto.", referente="Ufficio stampa")
    data["contatto"]["pagina"] = "https://example.org/pagina"
    source = Source.model_validate(data)
    assert source.pubblicazione.limiti == "Nessuna foto."
    assert source.pubblicazione.referente == "Ufficio stampa"
    assert source.contatto.pagina == "https://example.org/pagina"


def test_native_toml_dates_are_normalized():
    data = _data(ultimo_controllo=dt.date(2026, 11, 13))
    data["pubblicazione"]["aggiornato_il"] = dt.date(2026, 11, 13)
    source = Source.model_validate(data)
    assert source.ultimo_controllo == "2026-11-13"
    assert source.pubblicazione.aggiornato_il == "2026-11-13"


RULES = ["aperta", "su_adesione", "sospesa"]
JOIN = ["non_contattata", "contattata", "aderente", "rifiutata"]


def _expected(regola: str, adesione: str) -> bool:
    if adesione == "rifiutata":
        return False
    if regola == "aperta":
        return True
    return regola == "su_adesione" and adesione == "aderente"


@pytest.mark.parametrize("regola", RULES)
@pytest.mark.parametrize("adesione", JOIN)
def test_publishable_for_every_combination(regola: str, adesione: str):
    source = Source.model_validate(_publication(regola=regola, adesione=adesione))
    assert is_publishable(source) is _expected(regola, adesione)


def test_missing_source_is_not_publishable():
    assert is_publishable(None) is False


def test_days_since_control():
    assert days_since_control("2026-11-13", "2026-11-20") == 7
    assert days_since_control("2026-11-13", dt.date(2026, 11, 13)) == 0


def test_due_for_control_uses_a_strict_threshold():
    source = Source.model_validate(BASE)
    assert due_for_control([source], "2026-11-17", giorni=4) == []
    assert due_for_control([source], "2026-11-18", giorni=4) == [source]


def test_due_for_control_keeps_only_p1_ordered_by_id():
    first = Source.model_validate(_data(id="F01"))
    second = Source.model_validate(_data(id="F02"))
    lower = Source.model_validate(_data(id="F03", priorita="P2"))
    due = due_for_control([second, lower, first], "2026-11-20", giorni=4)
    assert [source.id for source in due] == ["F01", "F02"]


def test_source_by_id_keeps_the_first_file():
    first = Source.model_validate(_data(nome="Prima"))
    second = Source.model_validate(_data(nome="Seconda"))
    archive = Archive(
        root=None,  # type: ignore[arg-type]
        sources=[
            LoadedSource(path=None, source=first),  # type: ignore[arg-type]
            LoadedSource(path=None, source=second),  # type: ignore[arg-type]
            LoadedSource(path=None, source=None),  # type: ignore[arg-type]
        ],
    )
    assert source_by_id(archive)["F08"].nome == "Prima"
