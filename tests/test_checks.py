"""Test delle regole di validazione e degli avvisi."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from wikimeet.archive.checks import validate_archive
from wikimeet.archive.store import Diagnostic, load_archive

FIXTURES = Path(__file__).parent / "fixtures"
ARCHIVE = FIXTURES / "archivio"
INVALID = FIXTURES / "non-validi"
TODAY = "2026-11-13"

INVALID_CASES = [
    ("01-chiave-sconosciuta", "autore", "chiave sconosciuta"),
    ("02-id-nome-file", "id", "nome del file"),
    ("02b-id-regex", "id", "non conforme"),
    ("02c-id-duplicato", "id", "duplicato nell'archivio"),
    ("03-titolo-corto", "titolo", "più corto"),
    ("03b-titolo-lungo", "titolo", "più lungo"),
    ("03c-titolo-a-capo", "titolo", "ritorno a capo"),
    ("04-tipo-ritrovo", "tipo", "riservato alla fase 5"),
    ("05-occorrenze-e-periodo", "occorrenze", "sia occorrenze sia periodo"),
    ("05b-ne-occorrenze-ne-periodo", "occorrenze", "manca sia occorrenze sia periodo"),
    ("06-ora-fine-senza-inizio", "occorrenze.0.ora_fine", "senza ora di inizio"),
    ("06b-tutto-il-giorno-con-ora", "occorrenze.0.tutto_il_giorno", "tutto il giorno"),
    ("07-id-occorrenza", "occorrenze.0.id", "non conforme"),
    ("07b-id-occorrenza-duplicato", "occorrenze.1.id", "duplicato nell'evento"),
    ("08-periodo-invertito", "periodo.dal", "successiva"),
    ("09-anno-2025", "occorrenze.0.data", "2026"),
    ("09b-periodo-2025", "periodo.dal", "2026"),
    ("10-fonte-id", "fonte.id", "F seguito da due cifre"),
    ("10b-fonte-url", "fonte.url", "non assoluto"),
    ("10c-fonte-futuro", "fonte.controllato_il", "successiva a oggi"),
    ("11-revisione-approvato-senza", "revisione", "senza"),
    ("11c-approvato-senza-il", "revisione", "senza"),
    ("11b-ritirato-senza-motivo", "revisione.motivo", "senza motivo"),
    ("12-categoria-sconosciuta", "categoria", "categorie.toml"),
    ("13-nota-lunga", "nota", "160"),
    ("14-schema-alternativo", "schema_version", "chiave sconosciuta"),
]


def _errors(diagnostics: list[Diagnostic]) -> list[Diagnostic]:
    return [item for item in diagnostics if item.severity == "errore"]


def test_valid_fixtures_have_no_errors():
    diagnostics = validate_archive(load_archive(ARCHIVE), TODAY)
    assert _errors(diagnostics) == []


def test_valid_fixtures_warn_for_missing_place_and_one_source():
    diagnostics = validate_archive(load_archive(ARCHIVE), TODAY)
    warnings = [item for item in diagnostics if item.severity == "avviso"]
    assert len(warnings) == 3
    assert [item.field for item in warnings].count("luogo") == 2
    assert [item.field for item in warnings].count("fonte.id") == 1
    source_warning = next(item for item in warnings if item.field == "fonte.id")
    assert source_warning.path.name == "il-pasto-piu-importante-della-giornata-q9r2.toml"
    assert "non pubblicabile" in source_warning.message


@pytest.mark.parametrize(
    "case, field, fragment", INVALID_CASES, ids=[case for case, _, _ in INVALID_CASES]
)
def test_invalid_case_reports_path_and_field(case: str, field: str, fragment: str):
    case_dir = INVALID / case
    diagnostics = _errors(validate_archive(load_archive(case_dir), TODAY))
    assert any(item.field == field and fragment in item.message for item in diagnostics), (
        diagnostics
    )

    for path in sorted((case_dir / "eventi").glob("**/*.toml")):
        assert any(item.path == path for item in diagnostics), (path, diagnostics)


def _copy_archive(tmp_path: Path) -> Path:
    destination = tmp_path / "archivio"
    shutil.copytree(ARCHIVE, destination)
    return destination


def test_warning_for_event_beyond_eighteen_months(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    path = archive_dir / "eventi" / "2026" / "alcesti-m5n6.toml"
    text = path.read_text(encoding="utf-8")
    text = text.replace("2026-11-24", "2029-11-24").replace("2026-11-29", "2029-11-29")
    path.write_text(text, encoding="utf-8", newline="\n")

    diagnostics = validate_archive(load_archive(archive_dir), TODAY)
    assert any(
        item.severity == "avviso" and item.field == "periodo.dal" and "18 mesi" in item.message
        for item in diagnostics
    )


def test_warning_for_end_time_before_start_time(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    path = archive_dir / "eventi" / "2026" / "le-piante-non-sono-animali-verdi-a1b2.toml"
    text = path.read_text(encoding="utf-8").replace('ora_fine = "19:30"', 'ora_fine = "17:00"')
    path.write_text(text, encoding="utf-8", newline="\n")

    diagnostics = validate_archive(load_archive(archive_dir), TODAY)
    assert any(item.severity == "avviso" and "mezzanotte" in item.message for item in diagnostics)


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, (path, old)
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")


def test_unknown_source_is_an_error(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    _edit(
        archive_dir / "eventi" / "2026" / "le-piante-non-sono-animali-verdi-a1b2.toml",
        'id = "F08"',
        'id = "F99"',
    )

    diagnostics = _errors(validate_archive(load_archive(archive_dir), TODAY))
    assert any(
        item.field == "fonte.id" and "non presente in archivio/fonti" in item.message
        for item in diagnostics
    )


def test_unknown_source_is_not_reported_without_a_registry(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    shutil.rmtree(archive_dir / "fonti")

    diagnostics = _errors(validate_archive(load_archive(archive_dir), TODAY))
    assert any(item.message == "cartella delle fonti assente" for item in diagnostics)
    assert not any("non presente in archivio/fonti" in item.message for item in diagnostics)


def test_source_file_stem_must_match_id(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    (archive_dir / "fonti" / "F08.toml").rename(archive_dir / "fonti" / "F09.toml")

    diagnostics = _errors(validate_archive(load_archive(archive_dir), TODAY))
    assert any(
        item.path.name == "F09.toml" and item.field == "id" and "nome del file" in item.message
        for item in diagnostics
    )


def test_duplicate_source_ids_are_an_error(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    shutil.copyfile(archive_dir / "fonti" / "F08.toml", archive_dir / "fonti" / "F09.toml")

    diagnostics = _errors(validate_archive(load_archive(archive_dir), TODAY))
    duplicates = [item for item in diagnostics if "duplicato" in item.message]
    assert len(duplicates) == 2


def test_refusal_with_non_suspended_rule_is_an_error(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    path = archive_dir / "fonti" / "F08.toml"
    _edit(path, 'adesione = "non_contattata"', 'adesione = "rifiutata"')

    diagnostics = _errors(validate_archive(load_archive(archive_dir), TODAY))
    assert any(
        item.path == path and item.field == "pubblicazione.adesione" and "rifiutata" in item.message
        for item in diagnostics
    )


def test_refusal_with_suspended_rule_is_allowed(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    path = archive_dir / "fonti" / "F08.toml"
    _edit(path, 'regola = "aperta"', 'regola = "sospesa"')
    _edit(path, 'adesione = "non_contattata"', 'adesione = "rifiutata"')

    diagnostics = _errors(validate_archive(load_archive(archive_dir), TODAY))
    assert not any(item.path == path for item in diagnostics)


def test_warning_for_occurrence_beyond_eighteen_months(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    path = archive_dir / "eventi" / "2026" / "le-piante-non-sono-animali-verdi-a1b2.toml"
    _edit(path, 'data = "2026-11-20"', 'data = "2029-06-01"')

    diagnostics = validate_archive(load_archive(archive_dir), TODAY)
    assert any(
        item.severity == "avviso"
        and item.field == "occorrenze.0.data"
        and "18 mesi" in item.message
        for item in diagnostics
    )


def test_source_id_must_follow_the_registry_pattern(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    source_path = archive_dir / "fonti" / "F08.toml"
    text = source_path.read_text(encoding="utf-8").replace('id = "F08"', 'id = "X08"', 1)
    (archive_dir / "fonti" / "X08.toml").write_text(text, encoding="utf-8", newline="\n")

    diagnostics = _errors(validate_archive(load_archive(archive_dir), TODAY))
    assert any(
        item.path == archive_dir / "fonti" / "X08.toml"
        and item.field == "id"
        and "F seguito da due cifre" in item.message
        for item in diagnostics
    )
