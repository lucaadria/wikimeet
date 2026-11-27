"""Parser per fonte e comando ``wm bozza-da-fonte`` (pacchetto 14)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from wikimeet.archive.store import load_event
from wikimeet.cli import main
from wikimeet.ingest.fonti import parse_source, resolve_weekday_year, strip_site_suffix

TODAY = "2026-11-27"


def _record(url: str, titolo: str, testo: list[str], **overrides) -> dict:
    data = {
        "url": url,
        "url_finale": url,
        "titolo": titolo,
        "json_ld_eventi": [],
        "testo": testo,
        "avvisi": [],
    }
    data.update(overrides)
    return data


def _f01(testo: list[str] | None = None, titolo: str = "Stagione di prova | Padova Cultura"):
    lines = (
        testo
        if testo is not None
        else [
            "Programma",
            "Martedì 1 dicembre, ore 20.15",
            "Auditorium Pollini",
            "Concerto uno",
            "Mercoledì 2 dicembre, ore 21.00",
            "Auditorium Pollini",
            "Concerto due",
            "Ingresso libero fino a esaurimento posti",
        ]
    )
    return _record("https://padovacultura.padovanet.it/it/attivita-culturali/prova", titolo, lines)


def _f05(testo: list[str] | None = None, titolo: str = "Evento di prova | Università di Padova"):
    lines = (
        testo
        if testo is not None
        else [
            "GIORNO",
            "27 novembre 2026",
            "ORARIO",
            "dalle ore 9 alle 13",
            "LUOGO",
            "Aula Magna",
            "via Roma 1 - Padova",
            "La partecipazione è gratuita, con iscrizione obbligatoria.",
        ]
    )
    return _record("https://www.unipd.it/events/prova", titolo, lines)


def _f10(testo: list[str] | None = None, titolo: str = "Film di prova | Cinema Porto Astra"):
    lines = (
        testo
        if testo is not None
        else [
            "Via Roma 1 - PADOVA - info@portoastra.it",
            "Film di prova",
            "ORARI",
            "Venerdì 27/11",
            "17.15 20.10 22.25",
            "Sabato 28/11",
            "15.20 17.00 Ingresso 6,50 €",
            "ALTRI FILM IN PROGRAMMAZIONE",
            "27/11",
            "Venerdì",
            "Altro film",
            "10.00",
        ]
    )
    return _record("https://portoastra.it/film/prova/", titolo, lines)


def _f11(name: str, start: str, end: str | None = None, url: str | None = None):
    url = url or f"https://www.movieconnection.it/proiezione/prova/{start[:10]}/"
    return _record(
        url,
        name,
        [],
        json_ld_eventi=[
            {
                "@type": "Event",
                "name": name,
                "startDate": start,
                "endDate": end,
                "location": {
                    "@type": "Place",
                    "name": "cinema Lux",
                    "address": {
                        "@type": "PostalAddress",
                        "addressLocality": "Padova",
                        "streetAddress": "via Cavallotti,9",
                    },
                },
            }
        ],
    )


def _one(source: str, record: dict):
    outcomes = parse_source(source, [("uno.json", record)], TODAY)
    assert len(outcomes) == 1
    return outcomes[0]


def test_weekday_year_resolution():
    assert resolve_weekday_year(1, 12, "martedì", TODAY) == "2026-12-01"
    assert resolve_weekday_year(13, 10, "martedì", TODAY) == "2026-10-13"
    assert resolve_weekday_year(1, 12, "lunedì", TODAY) is None


def test_strip_site_suffix():
    assert strip_site_suffix("Stagione | Padova Cultura", "F01") == "Stagione"
    assert strip_site_suffix("Nessun suffisso", "F01") == "Nessun suffisso"


def test_f01_builds_one_card_with_occurrences():
    outcome = _one("F01", _f01())
    card = outcome.card
    assert card is not None
    assert card.titolo == "Stagione di prova"
    assert [item["data"] for item in card.occorrenze] == ["2026-12-01", "2026-12-02"]
    assert [item["ora_inizio"] for item in card.occorrenze] == ["20:15", "21:00"]
    assert card.luogo == {"nome": "Auditorium Pollini"}
    assert card.nota == "Ingresso libero fino a esaurimento posti"


def test_f01_drops_past_occurrences_with_a_warning():
    record = _f01(
        [
            "Martedì 13 ottobre, ore 20.15",
            "Auditorium Pollini",
            "Martedì 1 dicembre, ore 20.15",
            "Auditorium Pollini",
        ]
    )
    outcome = _one("F01", record)
    assert outcome.card is not None
    assert [item["data"] for item in outcome.card.occorrenze] == ["2026-12-01"]
    assert any("trascors" in warning for warning in outcome.warnings)


def test_f01_refuses_without_a_future_date():
    outcome = _one("F01", _f01(["Martedì 13 ottobre, ore 20.15", "Auditorium Pollini"]))
    assert outcome.card is None
    assert any("futur" in reason for reason in outcome.reasons)


def test_f01_refuses_a_weekday_that_matches_no_year():
    outcome = _one("F01", _f01(["Lunedì 1 dicembre, ore 20.15", "Auditorium Pollini"]))
    assert outcome.card is None
    assert any("settimana" in reason for reason in outcome.reasons)


def test_f01_missing_date_is_refused():
    outcome = _one("F01", _f01(["Programma", "Nessuna data qui"]))
    assert outcome.card is None


def test_f01_different_venues_leave_the_place_absent():
    record = _f01(
        [
            "Martedì 1 dicembre, ore 20.15",
            "Auditorium Pollini",
            "Mercoledì 2 dicembre, ore 20.15",
            "Sala dei Giganti",
        ]
    )
    outcome = _one("F01", record)
    assert outcome.card is not None
    assert outcome.card.luogo is None
    assert any("luoghi" in warning for warning in outcome.warnings)


def test_f05_builds_a_card_with_time_venue_and_condition():
    outcome = _one("F05", _f05())
    card = outcome.card
    assert card is not None
    assert card.titolo == "Evento di prova"
    assert card.occorrenze[0]["data"] == "2026-11-27"
    assert card.occorrenze[0]["ora_inizio"] == "09:00"
    assert card.occorrenze[0]["ora_fine"] == "13:00"
    assert card.luogo == {
        "nome": "Aula Magna",
        "indirizzo": "via Roma 1 - Padova",
        "comune": "Padova",
    }
    assert card.nota == "La partecipazione è gratuita, con iscrizione obbligatoria."


def test_f05_missing_time_is_absent():
    record = _f05(
        [
            "GIORNO",
            "28 novembre 2026",
            "ORARIO",
            "come da programma",
            "LUOGO",
            "Aula Magna",
        ]
    )
    outcome = _one("F05", record)
    assert outcome.card is not None
    assert "ora_inizio" not in outcome.card.occorrenze[0]
    assert any("orario" in warning for warning in outcome.warnings)


def test_f05_refuses_a_past_date():
    record = _f05(["GIORNO", "26 novembre 2026", "ORARIO", "ore 9", "LUOGO", "Aula Magna"])
    outcome = _one("F05", record)
    assert outcome.card is None
    assert any("trascors" in reason for reason in outcome.reasons)


def test_f05_refuses_an_open_range():
    record = _f05(["GIORNO", "dal 2 novembre 2026", "ORARIO", "ore 9", "LUOGO", "Aula"])
    outcome = _one("F05", record)
    assert outcome.card is None
    assert any("periodo" in reason for reason in outcome.reasons)


def test_f05_refuses_a_date_without_year():
    record = _f05(["GIORNO", "27 novembre", "ORARIO", "ore 9", "LUOGO", "Aula"])
    outcome = _one("F05", record)
    assert outcome.card is None


def test_f10_builds_occurrences_from_the_orari_block():
    outcome = _one("F10", _f10())
    card = outcome.card
    assert card is not None
    assert card.titolo == "Film di prova"
    assert len(card.occorrenze) == 5
    assert {item["data"] for item in card.occorrenze} == {"2026-11-27", "2026-11-28"}
    assert "10:00" not in {item.get("ora_inizio") for item in card.occorrenze}
    assert card.nota == "Ingresso 6,50 €"
    assert card.luogo == {
        "nome": "Cinema Porto Astra",
        "indirizzo": "Via Roma 1",
        "comune": "Padova",
    }


def test_f10_unreadable_schedule_is_refused():
    record = _f10(["Film di prova", "ORARI", "27/11", "17.15", "ALTRI FILM IN PROGRAMMAZIONE"])
    outcome = _one("F10", record)
    assert outcome.card is None
    assert any("date degli orari" in reason for reason in outcome.reasons)


def test_f10_weekday_mismatch_is_refused():
    record = _f10(["ORARI", "Lunedì 27/11", "17.15", "ALTRI FILM IN PROGRAMMAZIONE"])
    outcome = _one("F10", record)
    assert outcome.card is None


def test_f10_no_future_showing_is_refused():
    record = _f10(["ORARI", "Giovedì 26/11", "17.15", "ALTRI FILM IN PROGRAMMAZIONE"])
    outcome = _one("F10", record)
    assert outcome.card is None
    assert any("futur" in reason for reason in outcome.reasons)


def test_f11_groups_screenings_and_drops_past_ones():
    pages = [
        ("uno.json", _f11("Film &ndash; Prova", "2026-11-26T21:00:00+01:00")),
        ("due.json", _f11("Film &ndash; Prova", "2026-11-28T21:00:00+01:00")),
    ]
    outcomes = parse_source("F11", pages, TODAY)
    assert len(outcomes) == 1
    outcome = outcomes[0]
    assert outcome.card is not None
    assert outcome.card.titolo == "Film – Prova"
    assert [item["data"] for item in outcome.card.occorrenze] == ["2026-11-28"]
    assert any("trascors" in warning for warning in outcome.warnings)


def test_f11_one_card_per_film_with_two_future_screenings():
    pages = [
        ("uno.json", _f11("Film", "2026-11-28T21:00:00+01:00")),
        ("due.json", _f11("Film", "2026-11-29T21:00:00+01:00")),
    ]
    outcomes = parse_source("F11", pages, TODAY)
    assert len(outcomes) == 1
    assert len(outcomes[0].card.occorrenze) == 2


def test_f11_without_future_showing_yields_no_card():
    outcomes = parse_source("F11", [("uno.json", _f11("Film", "2026-11-26T21:00:00+01:00"))], TODAY)
    assert len(outcomes) == 1
    assert outcomes[0].card is None


# --- CLI ---------------------------------------------------------------


def _write_source(archive: Path, source_id: str) -> None:
    url = f"https://example.org/{source_id}"
    text = (
        f'schema = 1\nid = "{source_id}"\nnome = "Fonte {source_id}"\nurl = "{url}"\n'
        'curatore = "Prova"\ncopertura = "Prova"\ngruppo = "Prova"\n'
        'priorita = "P2"\nverifica = "D26"\nraccolta = "Prova"\nnote = "Prova"\n'
        'ultimo_controllo = "2026-11-13"\n\n'
        '[contatto]\ntesto = "prova@example.org"\n\n'
        f'[riscontro]\ntitolo = "Prova"\nurl = "{url}"\nquando = "2026"\n\n'
        '[pubblicazione]\nregola = "aperta"\nadesione = "non_contattata"\n'
        'aggiornato_il = "2026-11-13"\n'
    )
    (archive / "fonti").mkdir(parents=True, exist_ok=True)
    (archive / "fonti" / f"{source_id}.toml").write_text(text, encoding="utf-8")


@pytest.fixture
def archive(tmp_path: Path) -> Path:
    root = tmp_path / "archivio"
    (root / "eventi").mkdir(parents=True)
    (root / "categorie.toml").write_text("categorie = []\n", encoding="utf-8")
    for source_id in ("F01", "F05", "F10", "F11"):
        _write_source(root, source_id)
    return root


def _snapshot(tmp_path: Path, source_id: str, pages: dict[str, dict]) -> Path:
    root = tmp_path / "snapshot"
    folder = root / source_id / TODAY / "eventi"
    folder.mkdir(parents=True)
    for name, record in pages.items():
        (folder / f"{name}.json").write_text(
            json.dumps(record, ensure_ascii=False), encoding="utf-8"
        )
    return root


def _argv(archive: Path, snapshot: Path, source_id: str, *extra: str) -> list[str]:
    return [
        "bozza-da-fonte",
        source_id,
        "--data",
        TODAY,
        "--snapshot",
        str(snapshot),
        "--archivio",
        str(archive),
        "--oggi",
        TODAY,
        *extra,
    ]


def test_cli_f11_creates_a_valid_draft(archive, tmp_path, capsys):
    snapshot = _snapshot(tmp_path, "F11", {"a.json": _f11("Film", "2026-11-28T21:00:00+01:00")})
    code = main(_argv(archive, snapshot, "F11"))
    output = capsys.readouterr().out
    assert code == 0, output
    paths = [
        line[2:] for line in output.splitlines() if line.startswith("- " + str(archive / "eventi"))
    ]
    assert len(paths) == 1
    event = load_event(paths[0])
    assert event.revisione.stato == "bozza"
    assert event.fonte.id == "F11"
    assert event.occorrenze[0].data == "2026-11-28"
    assert event.occorrenze[0].ora_inizio == "21:00"
    assert main(["valida", "--archivio", str(archive), "--oggi", TODAY]) == 0


def test_cli_a_secco_writes_nothing(archive, tmp_path, capsys):
    snapshot = _snapshot(tmp_path, "F11", {"a.json": _f11("Film", "2026-11-28T21:00:00+01:00")})
    code = main(_argv(archive, snapshot, "F11", "--a-secco"))
    output = capsys.readouterr().out
    assert code == 0, output
    assert "schema = 1" in output
    assert not list((archive / "eventi").rglob("*.toml"))


def test_cli_refuses_a_duplicate_on_the_second_run(archive, tmp_path, capsys):
    snapshot = _snapshot(tmp_path, "F11", {"a.json": _f11("Film", "2026-11-28T21:00:00+01:00")})
    assert main(_argv(archive, snapshot, "F11")) == 0
    capsys.readouterr()
    code = main(_argv(archive, snapshot, "F11"))
    output = capsys.readouterr().out
    assert code == 1
    assert "duplicato" in output


def test_cli_headline_title_is_refused_without_an_override(archive, tmp_path, capsys):
    record = _f01(
        ["Martedì 1 dicembre, ore 20.15", "Auditorium Pollini"],
        "Titolo: sottotitolo | Padova Cultura",
    )
    snapshot = _snapshot(tmp_path, "F01", {"a.json": record})
    code = main(_argv(archive, snapshot, "F01", "--a-secco"))
    output = capsys.readouterr().out
    assert code == 1
    assert "titolo di giornale" in output

    code = main(_argv(archive, snapshot, "F01", "--a-secco", "--titolo", "Titolo vero"))
    output = capsys.readouterr().out
    assert code == 0, output
    assert "Titolo vero" in output


def test_cli_limite_processes_only_the_first_pages(archive, tmp_path, capsys):
    snapshot = _snapshot(
        tmp_path,
        "F11",
        {
            "a.json": _f11("Film A", "2026-11-28T21:00:00+01:00"),
            "b.json": _f11("Film B", "2026-11-29T21:00:00+01:00"),
        },
    )
    code = main(_argv(archive, snapshot, "F11", "--a-secco", "--limite", "1"))
    output = capsys.readouterr().out
    assert code == 0, output
    assert "Film A" in output
    assert "Film B" not in output


def test_cli_makes_no_network_request(archive, tmp_path, capsys, monkeypatch):
    from wikimeet.ingest.fetch import Fetcher

    def explode(self, *args, **kwargs):
        raise AssertionError("richiesta di rete non ammessa")

    monkeypatch.setattr(Fetcher, "get", explode)
    snapshot = _snapshot(tmp_path, "F11", {"a.json": _f11("Film", "2026-11-28T21:00:00+01:00")})
    code = main(_argv(archive, snapshot, "F11", "--a-secco"))
    assert code == 0
