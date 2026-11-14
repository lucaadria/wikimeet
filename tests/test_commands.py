"""Scenari del pacchetto 03, eseguiti attraverso la CLI."""

from __future__ import annotations

import difflib
import shutil
from pathlib import Path

import pytest

from wikimeet.archive.selection import published_items
from wikimeet.archive.store import load_archive, load_event
from wikimeet.cli import main

FIXTURES = Path(__file__).parent / "fixtures"
ARCHIVE = FIXTURES / "archivio"
TODAY = "2026-11-13"


@pytest.fixture
def archive(tmp_path: Path) -> Path:
    destination = tmp_path / "archivio"
    shutil.copytree(ARCHIVE, destination)
    return destination


def _run(capsys, argv: list[str]) -> tuple[int, str]:
    code = main(argv)
    return code, capsys.readouterr().out


def _new(
    archive: Path,
    capsys,
    title: str = "Serata di prova",
    date: str = "2026-12-01",
    source: str = "F08",
    extra: list[str] | None = None,
) -> tuple[str, Path]:
    argv = [
        "nuovo",
        "--fonte",
        source,
        "--titolo",
        title,
        "--url",
        "https://example.org/evento",
        "--data",
        date,
        "--ora",
        "18:00",
        "--luogo",
        "Sala civica",
        "--comune",
        "Padova",
        "--archivio",
        str(archive),
        "--oggi",
        TODAY,
    ]
    if extra:
        argv.extend(extra)
    code, output = _run(capsys, argv)
    assert code == 0, output
    path = Path(output.strip().splitlines()[-1])
    return path.stem, path


def _ids(archive: Path) -> list[str]:
    return [item.event.id for item in load_archive(archive).events if item.event is not None]


def test_new_then_approve_appears_in_the_board(archive: Path, capsys):
    identifier, _ = _new(archive, capsys)
    code, output = _run(
        capsys,
        ["approva", identifier, "--da", "luca", "--archivio", str(archive), "--oggi", TODAY],
    )
    assert code == 0, output
    items = published_items(load_archive(archive), TODAY)
    assert identifier in [item.event.id for item in items]


def test_new_without_time_omits_the_key(archive: Path, capsys):
    argv = [
        "nuovo",
        "--fonte",
        "F08",
        "--titolo",
        "Senza orario",
        "--url",
        "https://example.org/senza-orario",
        "--data",
        "2026-12-02",
        "--archivio",
        str(archive),
        "--oggi",
        TODAY,
    ]
    code, output = _run(capsys, argv)
    assert code == 0, output
    path = Path(output.strip().splitlines()[-1])
    assert "ora_inizio" not in path.read_text(encoding="utf-8")


def test_orario_changes_only_one_line(archive: Path, capsys):
    path = archive / "eventi" / "2026" / "le-piante-non-sono-animali-verdi-a1b2.toml"
    before = path.read_text(encoding="utf-8").splitlines()
    code, output = _run(
        capsys,
        [
            "orario",
            "le-piante-non-sono-animali-verdi-a1b2",
            "--occorrenza",
            "o1",
            "--ora",
            "19:00",
            "--archivio",
            str(archive),
            "--oggi",
            TODAY,
        ],
    )
    assert code == 0, output
    after = path.read_text(encoding="utf-8").splitlines()
    diff = list(difflib.unified_diff(before, after, n=0, lineterm=""))
    changed = [
        line for line in diff if line[:1] in {"+", "-"} and not line.startswith(("---", "+++"))
    ]
    assert len(changed) == 2
    assert load_event(path).occorrenze[0].ora_inizio == "19:00"


def test_annulla_one_of_two_occurrences(archive: Path, capsys):
    identifier = "donne-di-quadri-c3d4"
    code, output = _run(
        capsys,
        [
            "annulla",
            identifier,
            "--occorrenza",
            "o1",
            "--archivio",
            str(archive),
            "--oggi",
            TODAY,
        ],
    )
    assert code == 0, output
    event = load_event(archive / "eventi" / "2026" / f"{identifier}.toml")
    assert [item.stato for item in event.occorrenze] == ["annullato", "confermato"]
    items = [
        item
        for item in published_items(load_archive(archive), TODAY)
        if item.event.id == identifier
    ]
    assert [item.occurrence.stato for item in items] == ["annullato", "confermato"]


def test_rinvia_adds_a_new_occurrence(archive: Path, capsys):
    identifier = "donne-di-quadri-c3d4"
    code, output = _run(
        capsys,
        [
            "rinvia",
            identifier,
            "--occorrenza",
            "o1",
            "--al",
            "2026-11-16",
            "--ora",
            "18:00",
            "--archivio",
            str(archive),
            "--oggi",
            TODAY,
        ],
    )
    assert code == 0, output
    event = load_event(archive / "eventi" / "2026" / f"{identifier}.toml")
    assert [item.stato for item in event.occorrenze] == ["rinviato", "confermato", "confermato"]
    assert event.occorrenze[-1].id == "o3"
    assert event.occorrenze[-1].data == "2026-11-16"
    assert event.occorrenze[-1].ora_inizio == "18:00"


def test_ritira_removes_the_event_and_requires_a_reason(archive: Path, capsys):
    identifier = "donne-di-quadri-c3d4"
    path = archive / "eventi" / "2026" / f"{identifier}.toml"
    before = path.read_bytes()
    with pytest.raises(SystemExit) as error:
        main(["ritira", identifier, "--da", "luca", "--archivio", str(archive)])
    assert error.value.code == 2
    assert path.read_bytes() == before

    code, output = _run(
        capsys,
        [
            "ritira",
            identifier,
            "--da",
            "luca",
            "--motivo",
            "richiesta dell'organizzatore",
            "--archivio",
            str(archive),
            "--oggi",
            TODAY,
        ],
    )
    assert code == 0, output
    assert identifier not in [
        item.event.id for item in published_items(load_archive(archive), TODAY)
    ]


def test_approva_refuses_a_non_publishable_source(archive: Path, capsys):
    identifier, path = _new(archive, capsys, source="F17")
    before = path.read_bytes()
    code, output = _run(
        capsys,
        ["approva", identifier, "--da", "luca", "--archivio", str(archive), "--oggi", TODAY],
    )
    assert code == 1
    assert "non pubblicabile" in output
    assert path.read_bytes() == before


def test_approva_refuses_an_already_approved_event_of_a_non_publishable_source(
    archive: Path, capsys
):
    identifier = "il-pasto-piu-importante-della-giornata-q9r2"
    path = archive / "eventi" / "2026" / f"{identifier}.toml"
    before = path.read_bytes()

    code, output = _run(
        capsys,
        ["approva", identifier, "--da", "luca", "--archivio", str(archive), "--oggi", TODAY],
    )
    assert code == 1
    assert "non pubblicabile" in output
    assert path.read_bytes() == before


def test_nuovo_is_idempotent(archive: Path, capsys):
    identifier, path = _new(archive, capsys)
    before = path.read_bytes()

    identifier_again, path_again = _new(archive, capsys)
    assert identifier_again == identifier
    assert path_again == path
    assert path.read_bytes() == before
    assert _ids(archive).count(identifier) == 1


def test_duplicati_flags_similar_titles_but_not_replicas(archive: Path, capsys):
    first, _ = _new(archive, capsys, title="Città d'Arte", date="2026-12-05")
    second, _ = _new(archive, capsys, title="citta d arte", date="2026-12-05")
    third, _ = _new(archive, capsys, title="Città d'Arte", date="2026-12-06")

    code, output = _run(capsys, ["duplicati", "--archivio", str(archive)])
    assert code == 0
    assert first in output and second in output
    assert not any(first in line and third in line for line in output.splitlines())
    assert "donne-di-quadri-c3d4" not in output


def test_repeating_commands_leaves_the_file_identical(archive: Path, capsys):
    identifier, path = _new(archive, capsys)
    commands = [
        ["approva", identifier, "--da", "luca"],
        ["orario", identifier, "--occorrenza", "o1", "--ora", "20:00"],
        ["annulla", identifier, "--occorrenza", "o1"],
        ["rinvia", identifier, "--occorrenza", "o1", "--al", "2026-12-03"],
        ["ritira", identifier, "--da", "luca", "--motivo", "prova"],
        ["controllato", identifier],
        ["aggiungi-data", identifier, "--data", "2026-12-04", "--ora", "21:00"],
    ]
    for command in commands:
        full = [*command, "--archivio", str(archive), "--oggi", TODAY]
        assert main(full) == 0
        first = path.read_bytes()
        assert main(full) == 0
        assert path.read_bytes() == first, command


def test_scadenze_on_the_fixtures(archive: Path, capsys):
    code, output = _run(
        capsys,
        ["scadenze", "--oggi", "2026-11-18", "--archivio", str(archive)],
    )
    assert code == 0
    identifiers = {line.split()[0] for line in output.splitlines()[1:] if line.strip()}
    assert identifiers == {"le-piante-non-sono-animali-verdi-a1b2", "conosci-scegli-lavora-i9j2"}


def test_bozze_and_mostra(archive: Path, capsys):
    code, output = _run(capsys, ["bozze", "--archivio", str(archive)])
    assert code == 0
    assert "le-piante-non-sono-animali-verdi-bozza-s3t4" in output

    code, output = _run(
        capsys,
        ["mostra", "le-piante-non-sono-animali-verdi-bozza-s3t4", "--archivio", str(archive)],
    )
    assert code == 0
    assert "revisione: bozza" in output
    assert "18:00" in output


def test_controllato_updates_the_event_source(archive: Path, capsys):
    identifier = "le-piante-non-sono-animali-verdi-a1b2"
    code, output = _run(
        capsys,
        ["controllato", identifier, "--archivio", str(archive), "--oggi", "2026-11-20"],
    )
    assert code == 0, output
    event = load_event(archive / "eventi" / "2026" / f"{identifier}.toml")
    assert event.fonte.controllato_il == "2026-11-20"


def test_annulla_without_occurrence_cancels_everything(archive: Path, capsys):
    identifier = "donne-di-quadri-c3d4"
    code, output = _run(
        capsys, ["annulla", identifier, "--archivio", str(archive), "--oggi", TODAY]
    )
    assert code == 0, output
    event = load_event(archive / "eventi" / "2026" / f"{identifier}.toml")
    assert [item.stato for item in event.occorrenze] == ["annullato", "annullato"]


def test_annulla_a_period(archive: Path, capsys):
    identifier = "alcesti-m5n6"
    code, output = _run(
        capsys, ["annulla", identifier, "--archivio", str(archive), "--oggi", TODAY]
    )
    assert code == 0, output
    event = load_event(archive / "eventi" / "2026" / f"{identifier}.toml")
    assert event.periodo.stato == "annullato"


def test_nuovo_creates_a_period(archive: Path, capsys):
    argv = [
        "nuovo",
        "--fonte",
        "F08",
        "--titolo",
        "Mostra di prova",
        "--url",
        "https://example.org/mostra",
        "--dal",
        "2026-12-01",
        "--al",
        "2026-12-10",
        "--archivio",
        str(archive),
        "--oggi",
        TODAY,
    ]
    code, output = _run(capsys, argv)
    assert code == 0, output
    path = Path(output.strip().splitlines()[-1])
    event = load_event(path)
    assert event.periodo is not None
    assert event.occorrenze is None
    assert "[periodo]" in path.read_text(encoding="utf-8")


def test_nuovo_rejects_incoherent_dates(archive: Path, capsys):
    base = [
        "nuovo",
        "--fonte",
        "F08",
        "--titolo",
        "Prova",
        "--url",
        "https://example.org/prova",
        "--archivio",
        str(archive),
        "--oggi",
        TODAY,
    ]
    code, output = _run(
        capsys, [*base, "--data", "2026-12-01", "--dal", "2026-12-01", "--al", "2026-12-02"]
    )
    assert code == 1
    assert "non si usa insieme" in output

    code, output = _run(capsys, [*base, "--dal", "2026-12-01"])
    assert code == 1
    assert "--dal e --al" in output

    code, output = _run(
        capsys,
        [*base, "--dal", "2026-12-01", "--al", "2026-12-02", "--ora", "18:00"],
    )
    assert code == 1
    assert "con un periodo" in output


def test_approva_asks_for_confirmation_on_duplicates(archive: Path, capsys):
    first, _ = _new(archive, capsys)
    second, _ = _new(archive, capsys, title="Serata diversa")

    code, output = _run(
        capsys, ["approva", first, "--da", "luca", "--archivio", str(archive), "--oggi", TODAY]
    )
    assert code == 1
    assert second in output
    assert "--conferma" in output

    code, output = _run(
        capsys,
        [
            "approva",
            first,
            "--da",
            "luca",
            "--conferma",
            "--archivio",
            str(archive),
            "--oggi",
            TODAY,
        ],
    )
    assert code == 0, output


def test_mostra_prints_a_period_in_words(archive: Path, capsys):
    code, output = _run(capsys, ["mostra", "alcesti-m5n6", "--archivio", str(archive)])
    assert code == 0
    assert "periodo: dal 2026-11-24 al 2026-11-29" in output
