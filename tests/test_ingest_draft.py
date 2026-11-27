"""Bozze da un evento salvato: solo fatti, mai valori inventati (ADR-19)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from wikimeet.archive.store import load_event
from wikimeet.cli import main
from wikimeet.ingest.draft import DraftError, build_draft, draft_title, standard_note

FIXTURES = Path(__file__).parent / "fixtures"
TODAY = "2026-11-27"
URL = "https://www.padovaoggi.it/eventi/serata-di-prova.html"


def _record(**overrides) -> dict:
    data = {
        "url": URL,
        "url_finale": URL,
        "json_ld_eventi": [
            {
                "@type": "Event",
                "name": "Serata di prova",
                "startDate": "2026-12-01T20:30",
                "location": {
                    "@type": "Place",
                    "name": "Cinema Lux",
                    "address": "Via Roma 1, Padova",
                },
            }
        ],
        "originale": [],
        "avvisi": [],
    }
    data.update(overrides)
    return data


def _build(record: dict | None = None, **kwargs):
    options = {
        "identifier": "serata-di-prova-ab12",
        "source_id": "F27",
        "oggi": TODAY,
        "tipo_url": "aggregatore",
        "nota": "Informazione da PadovaOggi; pagina dell'organizzatore non disponibile.",
    }
    options.update(kwargs)
    return build_draft(record or _record(), **options)


def test_complete_event_copies_only_facts():
    event = _build()
    assert event.id == "serata-di-prova-ab12"
    assert event.titolo == "Serata di prova"
    assert event.tipo == "ufficiale"
    assert event.categoria is None
    assert event.nota == ("Informazione da PadovaOggi; pagina dell'organizzatore non disponibile.")
    assert event.fonte.id == "F27"
    assert event.fonte.url == URL
    assert event.fonte.tipo_url == "aggregatore"
    assert event.fonte.controllato_il == TODAY
    assert event.revisione.stato == "bozza"
    assert event.luogo is not None
    assert event.luogo.nome == "Cinema Lux"
    assert event.luogo.indirizzo == "Via Roma 1, Padova"
    assert event.luogo.comune is None
    assert [item.data for item in event.occorrenze] == ["2026-12-01"]
    assert event.occorrenze[0].ora_inizio == "20:30"
    assert event.occorrenze[0].stato == "confermato"


def test_missing_time_leaves_the_field_out():
    record = _record()
    record["json_ld_eventi"][0]["startDate"] = "2026-12-01"
    event = _build(record)
    assert event.occorrenze[0].ora_inizio is None


def test_missing_venue_for_an_organiser_page_is_absent():
    record = _record()
    record["json_ld_eventi"][0].pop("location")
    event = _build(record, tipo_url="organizzatore", nota=None)
    assert event.luogo is None


def test_missing_venue_for_an_aggregator_is_refused():
    record = _record()
    record["json_ld_eventi"][0].pop("location")
    with pytest.raises(DraftError, match="luogo"):
        _build(record)


def test_past_event_is_refused():
    record = _record()
    record["json_ld_eventi"][0]["startDate"] = "2026-11-01"
    with pytest.raises(DraftError, match="trascors"):
        _build(record)


def test_empty_aggregator_note_is_refused():
    with pytest.raises(DraftError, match="nota"):
        _build(nota=None)


def test_readable_organiser_page_blocks_the_aggregator_fallback():
    record = _record(originale=[{"url": "https://organizzatore.example/evento", "esito": "ok"}])
    with pytest.raises(DraftError, match="organizzatore"):
        _build(record)


def test_period_when_start_and_end_differ():
    record = _record()
    record["json_ld_eventi"][0]["endDate"] = "2026-12-10"
    event = _build(record)
    assert event.periodo is not None
    assert (event.periodo.dal, event.periodo.al) == ("2026-12-01", "2026-12-10")
    assert not event.occorrenze


def test_structured_address_fills_the_municipality():
    record = _record()
    record["json_ld_eventi"][0]["location"] = {
        "@type": "Place",
        "name": "Cinema Lux",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": "Via Roma 1",
            "addressLocality": "Padova",
        },
    }
    event = _build(record)
    assert event.luogo.indirizzo == "Via Roma 1"
    assert event.luogo.comune == "Padova"


def test_missing_structured_data_is_refused():
    with pytest.raises(DraftError, match="dati strutturati"):
        _build(_record(json_ld_eventi=[]))


def test_standard_note_names_the_source():
    assert standard_note("PadovaOggi – Eventi") == (
        "Informazione da PadovaOggi – Eventi; pagina dell'organizzatore non disponibile."
    )


def test_draft_title_reads_the_structured_name():
    assert draft_title(_record()) == "Serata di prova"


def test_headline_title_is_refused_without_an_override():
    record = _record()
    record["json_ld_eventi"][0]["name"] = "Cinque vini: la degustazione"
    with pytest.raises(DraftError, match="titolo di giornale"):
        _build(record)
    event = _build(record, titolo="Cinque vini")
    assert event.titolo == "Cinque vini"


def test_long_title_is_refused_without_an_override():
    record = _record()
    record["json_ld_eventi"][0]["name"] = "x" * 141
    with pytest.raises(DraftError, match="140"):
        _build(record)
    event = _build(record, titolo="Titolo vero")
    assert event.titolo == "Titolo vero"


def test_plain_address_is_cleaned_and_the_municipality_stays_absent():
    record = _record()
    record["json_ld_eventi"][0]["location"] = {
        "@type": "Place",
        "name": "Evino",
        "address": "Via Spalato, 6, Selvazzano Dentro,",
    }
    event = _build(record)
    assert event.luogo.indirizzo == "Via Spalato, 6, Selvazzano Dentro"
    assert event.luogo.comune is None

    record["json_ld_eventi"][0]["location"]["address"] = "Via Spalato , 6 ,  Selvazzano Dentro"
    event = _build(record)
    assert event.luogo.indirizzo == "Via Spalato, 6, Selvazzano Dentro"


def test_readable_organiser_refusal_names_the_page():
    record = _record(originale=[{"url": "https://org.example/evento", "esito": "ok"}])
    record["json_ld_eventi"][0].pop("location")
    with pytest.raises(DraftError, match="https://org.example/evento"):
        _build(record)


def test_today_is_allowed_and_yesterday_is_refused():
    record = _record()
    record["json_ld_eventi"][0]["startDate"] = "2026-11-27"
    event = _build(record)
    assert event.occorrenze[0].data == "2026-11-27"

    record["json_ld_eventi"][0]["startDate"] = "2026-11-26"
    with pytest.raises(DraftError, match="trascors"):
        _build(record)


@pytest.fixture
def archive(tmp_path: Path) -> Path:
    destination = tmp_path / "archivio"
    shutil.copytree(FIXTURES / "archivio", destination)
    return destination


@pytest.fixture
def snapshot(tmp_path: Path) -> Path:
    root = tmp_path / "snapshot"
    folder = root / "F08" / TODAY / "eventi"
    folder.mkdir(parents=True)
    for name in ("prima", "seconda"):
        record = _record()
        record["url"] = record["url_finale"] = f"https://example.org/{name}"
        (folder / f"{name}.json").write_text(
            json.dumps(record, ensure_ascii=False), encoding="utf-8"
        )
    senza_ora = _record()
    senza_ora["url"] = senza_ora["url_finale"] = "https://example.org/senza-ora"
    senza_ora["json_ld_eventi"][0]["name"] = "Senza orario"
    senza_ora["json_ld_eventi"][0]["startDate"] = "2026-12-02"
    (folder / "senza-ora.json").write_text(
        json.dumps(senza_ora, ensure_ascii=False), encoding="utf-8"
    )
    return root


def test_cli_creates_a_draft_and_refuses_the_duplicate(archive, snapshot, capsys):
    base = [
        "bozza-da-raccolta",
        "F08",
        "--data",
        TODAY,
        "--snapshot",
        str(snapshot),
        "--archivio",
        str(archive),
        "--oggi",
        TODAY,
        "--tipo-url",
        "organizzatore",
    ]
    assert main([*base, "prima"]) == 0
    first = capsys.readouterr().out.strip().splitlines()[-1]
    assert load_event(first).revisione.stato == "bozza"

    code = main([*base, "seconda"])
    output = capsys.readouterr().out
    assert code == 1
    assert "duplicato" in output


def test_cli_auto_fills_the_aggregator_note(archive, snapshot, capsys):
    code = main(
        [
            "bozza-da-raccolta",
            "F08",
            "prima",
            "--data",
            TODAY,
            "--snapshot",
            str(snapshot),
            "--archivio",
            str(archive),
            "--oggi",
            TODAY,
        ]
    )
    output = capsys.readouterr().out
    assert code == 0, output
    path = Path(output.strip().splitlines()[-1])
    text = path.read_text(encoding="utf-8")
    assert "Informazione da Orto botanico di Padova" in text


def test_cli_warns_when_the_time_is_missing(archive, snapshot, capsys):
    code = main(
        [
            "bozza-da-raccolta",
            "F08",
            "senza-ora",
            "--data",
            TODAY,
            "--snapshot",
            str(snapshot),
            "--archivio",
            str(archive),
            "--oggi",
            TODAY,
        ]
    )
    output = capsys.readouterr().out
    assert code == 0, output
    assert "orario assente" in output
