"""Test del comando ``wm``."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from wikimeet.cli import main

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"
ARCHIVE = FIXTURES / "archivio"
TODAY = "2026-11-13"
# Le fonti P1 delle fixture, tutte con ultimo controllo al 2026-11-13.
FIXTURE_P1_IDS = {"F01", "F11"}


def test_valida_on_valid_fixtures_returns_zero(capsys):
    assert main(["valida", "--archivio", str(ARCHIVE), "--oggi", TODAY]) == 0
    assert "0 errori" in capsys.readouterr().out


def test_valida_on_invalid_fixture_returns_one(capsys):
    case = FIXTURES / "non-validi" / "03-titolo-corto"
    assert main(["valida", "--archivio", str(case), "--oggi", TODAY]) == 1
    output = capsys.readouterr().out
    assert "evento-prova-a1b2.toml: titolo:" in output


def test_valida_is_strict_only_when_requested():
    assert main(["valida", "--archivio", str(ARCHIVE), "--oggi", TODAY]) == 0
    assert main(["valida", "--archivio", str(ARCHIVE), "--oggi", TODAY, "--rigoroso"]) == 1


def test_valida_rejects_a_malformed_today():
    with pytest.raises(SystemExit) as error:
        main(["valida", "--oggi", "13-11-2026"])
    assert error.value.code == 2


def test_help_is_available():
    with pytest.raises(SystemExit) as error:
        main(["--help"])
    assert error.value.code == 0


def test_verifica_solo_contenuti(monkeypatch):
    monkeypatch.chdir(PROJECT_ROOT)
    assert main(["verifica", "--solo-contenuti"]) == 0


def test_fonti_lists_the_registry(capsys):
    assert main(["fonti", "--archivio", str(ARCHIVE), "--oggi", TODAY]) == 0
    output = capsys.readouterr().out
    assert "id" in output
    assert "F01" in output
    assert "F17" in output
    assert "F27" not in output


def test_fonti_da_controllare_lists_the_neglected_p1_sources(capsys):
    code = main(
        [
            "fonti",
            "--da-controllare",
            "--giorni",
            "4",
            "--oggi",
            "2026-11-20",
            "--archivio",
            str(ARCHIVE),
        ]
    )
    assert code == 1
    lines = [line for line in capsys.readouterr().out.splitlines() if line]
    identifiers = {line.split()[0] for line in lines[1:]}
    assert identifiers == FIXTURE_P1_IDS


def test_fonti_da_controllare_respects_the_threshold(capsys):
    code = main(
        [
            "fonti",
            "--da-controllare",
            "--giorni",
            "4",
            "--oggi",
            "2026-11-17",
            "--archivio",
            str(ARCHIVE),
        ]
    )
    assert code == 0
    lines = [line for line in capsys.readouterr().out.splitlines() if line]
    assert len(lines) == 1


def test_fonti_without_a_registry_returns_one(tmp_path: Path, capsys):
    archive_dir = tmp_path / "archivio"
    shutil.copytree(ARCHIVE, archive_dir)
    shutil.rmtree(archive_dir / "fonti")

    assert main(["fonti", "--archivio", str(archive_dir), "--oggi", TODAY]) == 1
    assert "cartella delle fonti assente" in capsys.readouterr().out


def test_fonte_controllata_updates_only_that_file(tmp_path: Path):
    archive_dir = tmp_path / "archivio"
    shutil.copytree(ARCHIVE, archive_dir)
    source_files = sorted((archive_dir / "fonti").glob("*.toml"))
    before = {path: path.read_bytes() for path in source_files}
    event_files = sorted((archive_dir / "eventi").glob("**/*.toml"))
    events_before = {path: path.read_bytes() for path in event_files}

    assert (
        main(
            [
                "fonte-controllata",
                "F08",
                "--oggi",
                "2026-11-20",
                "--archivio",
                str(archive_dir),
            ]
        )
        == 0
    )

    changed = archive_dir / "fonti" / "F08.toml"
    assert 'ultimo_controllo = "2026-11-20"' in changed.read_text(encoding="utf-8")
    for path in source_files:
        if path != changed:
            assert path.read_bytes() == before[path]
    assert {path: path.read_bytes() for path in event_files} == events_before


def test_fonte_controllata_unknown_id_returns_one(tmp_path: Path, capsys):
    archive_dir = tmp_path / "archivio"
    shutil.copytree(ARCHIVE, archive_dir)

    assert (
        main(
            [
                "fonte-controllata",
                "F99",
                "--oggi",
                TODAY,
                "--archivio",
                str(archive_dir),
            ]
        )
        == 1
    )
    assert "F99" in capsys.readouterr().out


def test_fonte_controllata_rejects_a_malformed_id():
    with pytest.raises(SystemExit) as error:
        main(["fonte-controllata", "f8"])
    assert error.value.code == 2


INVALID = FIXTURES / "non-validi"


@pytest.mark.parametrize("case", sorted(path.name for path in INVALID.iterdir() if path.is_dir()))
def test_valida_rejects_every_invalid_archive_through_the_cli(case: str, capsys):
    case_dir = INVALID / case
    code = main(["valida", "--archivio", str(case_dir), "--oggi", TODAY])
    output = capsys.readouterr().out
    assert code == 1
    for path in (case_dir / "eventi").rglob("*.toml"):
        assert str(path) in output, (case, path)
