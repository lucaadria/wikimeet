"""Test di lettura, scrittura e generazione degli identificatori."""

from __future__ import annotations

import random
import tomllib
from pathlib import Path

import pytest

from wikimeet.archive.models import Event
from wikimeet.archive.store import (
    event_to_toml,
    load_archive,
    load_event,
    load_source,
    new_id,
    slugify,
    source_to_toml,
    write_event,
    write_source,
)

ARCHIVE = Path(__file__).parent / "fixtures" / "archivio"
EVENT_FILES = sorted((ARCHIVE / "eventi").glob("**/*.toml"))
SOURCE_FILES = sorted((ARCHIVE / "fonti").glob("*.toml"))


def test_fixture_archive_loads():
    archive = load_archive(ARCHIVE)
    assert archive.categories_ok
    assert len(archive.categories) == 13
    assert len(archive.events) == 10
    assert all(loaded.event is not None for loaded in archive.events)
    assert archive.sources_ok
    assert len(archive.sources) == 9
    assert all(loaded.source is not None for loaded in archive.sources)
    assert archive.diagnostics == []


@pytest.mark.parametrize("path", EVENT_FILES, ids=lambda path: path.stem)
def test_round_trip_is_byte_identical(path: Path, tmp_path: Path):
    event = load_event(path)
    destination = tmp_path / path.name
    write_event(destination, event)
    assert destination.read_bytes() == path.read_bytes()


@pytest.mark.parametrize("path", SOURCE_FILES, ids=lambda path: path.stem)
def test_source_round_trip_is_byte_identical(path: Path, tmp_path: Path):
    source = load_source(path)
    destination = tmp_path / path.name
    write_source(destination, source)
    assert destination.read_bytes() == path.read_bytes()


def test_source_canonical_order_follows_the_schema():
    text = source_to_toml(load_source(ARCHIVE / "fonti" / "F08.toml"))
    positions = [
        text.index("schema = 1"),
        text.index("nome = "),
        text.index("ultimo_controllo = "),
        text.index("[contatto]"),
        text.index("[riscontro]"),
        text.index("[pubblicazione]"),
    ]
    assert positions == sorted(positions)


def test_absent_source_fields_are_not_written():
    text = source_to_toml(load_source(ARCHIVE / "fonti" / "F01.toml"))
    assert "limiti = " not in text
    assert "referente = " not in text


def test_case_c_has_no_time_and_no_key():
    path = ARCHIVE / "eventi" / "2026" / "artifacts-e5f6.toml"
    event = load_event(path)
    assert event.occorrenze is not None
    assert event.occorrenze[0].ora_inizio is None
    assert "ora_inizio" not in path.read_text(encoding="utf-8")


def test_canonical_order_follows_the_schema():
    path = ARCHIVE / "eventi" / "2026" / "donne-di-quadri-c3d4.toml"
    text = event_to_toml(load_event(path))
    positions = [
        text.index("schema = 1"),
        text.index("id = "),
        text.index("titolo = "),
        text.index("[luogo]"),
        text.index("[fonte]"),
        text.index("[revisione]"),
        text.index("[[occorrenze]]"),
    ]
    assert positions == sorted(positions)


def test_native_toml_date_and_time_are_accepted():
    text = """
schema = 1
id = "prova-nativa-a1b2"
tipo = "ufficiale"
titolo = "Prova con date native"

[fonte]
id = "F08"
url = "https://example.org/evento"
tipo_url = "organizzatore"
controllato_il = 2026-11-13

[revisione]
stato = "approvato"
da = "prova"
il = 2026-11-13

[[occorrenze]]
id = "o1"
data = 2026-11-20
ora_inizio = 18:00:00
stato = "confermato"
"""
    event = Event.model_validate(tomllib.loads(text))
    assert event.fonte.controllato_il == "2026-11-13"
    assert event.revisione.il == "2026-11-13"
    assert event.occorrenze[0].data == "2026-11-20"
    assert event.occorrenze[0].ora_inizio == "18:00"


def test_absent_fields_are_not_written():
    path = ARCHIVE / "eventi" / "2026" / "artifacts-e5f6.toml"
    text = event_to_toml(load_event(path))
    assert "ora_fine" not in text
    assert "tutto_il_giorno" not in text
    assert "nota" not in text


def test_slugify_removes_accents_and_punctuation():
    assert slugify("Città d'Arte!") == "citta-d-arte"
    assert slugify("  ...  ") == ""


def test_new_id_uses_title_and_four_random_characters():
    first = new_id("Città d'Arte!", random.Random(1))
    second = new_id("Città d'Arte!", random.Random(1))
    assert first == second
    assert first.startswith("citta-d-arte-")
    assert len(first) == len("citta-d-arte-") + 4
    assert set(first.rsplit("-", 1)[1]) <= set("abcdefghijklmnopqrstuvwxyz234567")


def test_new_id_truncates_long_titles():
    identifier = new_id("a" * 100, random.Random(2))
    slug, suffix = identifier.rsplit("-", 1)
    assert len(slug) == 40
    assert len(suffix) == 4


def test_new_id_falls_back_for_symbol_only_titles():
    identifier = new_id("!!!", random.Random(3))
    assert identifier.startswith("evento-")
