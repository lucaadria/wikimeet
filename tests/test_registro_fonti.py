"""Confronto dell'importazione del registro con il documento delle fonti.

I test importano il documento in una cartella temporanea e controllano quel
risultato. Non confrontano i valori dell'archivio di produzione: quello cambia
a ogni controllo di una fonte e a ogni sospensione chiesta da un organizzatore,
e la cura ordinaria non deve far fallire la verifica. Dell'archivio di
produzione si controlla solo la forma: i file si caricano e sono canonici.
"""

from __future__ import annotations

import importlib.util
from collections import Counter
from pathlib import Path

import pytest

from wikimeet.archive.store import load_archive, load_source, source_to_toml, write_source

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DOCUMENT = PROJECT_ROOT / "docs" / "riferimenti" / "registro-fonti.md"
LIVE_REGISTRY = PROJECT_ROOT / "archivio" / "fonti"
LIVE_SOURCE_FILES = sorted(LIVE_REGISTRY.glob("*.toml"))
IMPORT_DATE = "2026-11-13"

EXPECTED = {
    "F03": {
        "nome": "Thermae Abano Montegrotto – eventi della settimana",
        "url": "https://www.visitabanomontegrotto.com/events/eventi-della-settimana/",
        "curatore": "Terme Colli Marketing; programma con riferimenti IAT Terme e Colli Euganei",
        "copertura": "Abano, Montegrotto, Colli Euganei e altre località della provincia.",
        "gruppo": "Calendari territoriali e reti di promozione",
        "priorita": "P1",
        "verifica": "D26",
        "raccolta": (
            "Pagina HTML con collegamenti a programmi settimanali PDF; "
            "lettura manuale delle singole voci."
        ),
        "note": (
            "Il PDF consultato copre il 9–15 novembre 2026. Il percorso del file contiene "
            "«2014/12», ma il documento è del 2026: usare le date nel contenuto, non quelle "
            "nell’URL."
        ),
        "ultimo_controllo": "2026-11-13",
        "contatto_testo": "info@experienceabanomontegrotto.com; tel. 049 8669055",
        "contatto_pagina": (
            "https://www.visitabanomontegrotto.com/wp-content/uploads/2014/12/"
            "Manifestazioni_dal_9_al_15_novembre_2026.pdf"
        ),
        "riscontro_titolo": "Mercato settimanale di Monselice",
        "riscontro_url": (
            "https://www.visitabanomontegrotto.com/wp-content/uploads/2014/12/"
            "Manifestazioni_dal_9_al_15_novembre_2026.pdf"
        ),
        "riscontro_quando": "9 novembre 2026, dalle 08:00",
    },
    "F21": {
        "nome": "Comune di Este – Cultura ed eventi",
        "url": "https://www.comune.este.pd.it/it/news",
        "curatore": "Comune di Este – Settore Cultura",
        "copertura": "Este; teatro, incontri, mostre, iniziative culturali e per famiglie.",
        "gruppo": "Presìdi della provincia e Colli Euganei",
        "priorita": "P2",
        "verifica": "IDX26",
        "raccolta": (
            "Notizie e programmi HTML/PDF; verificare manualmente la visualizzazione del portale "
            "prima di progettare un importatore."
        ),
        "note": (
            "Evento e contatti sono leggibili nell’indicizzazione della pagina ufficiale. "
            "L’apertura diretta ha restituito un guscio MyPortal senza il contenuto: "
            "verifica della fonte 2026 tramite indice, consultabilità diretta da ricontrollare."
        ),
        "ultimo_controllo": "2026-11-13",
        "contatto_testo": "cultura@comune.este.pd.it; IAT: iat@comune.este.pd.it",
        "contatto_pagina": (
            "https://www.comune.este.pd.it/home/dettaglio/news/"
            "rassegna-teatrale-metti-una-sera-ateatro-20262027"
        ),
        "riscontro_titolo": "Le ultime lune, con Alessandro Haber – Teatro Farinelli",
        "riscontro_url": (
            "https://www.comune.este.pd.it/home/dettaglio/news/"
            "rassegna-teatrale-metti-una-sera-ateatro-20262027"
        ),
        "riscontro_quando": "11 novembre 2026, ore 21:00",
    },
    "F27": {
        "nome": "PadovaOggi – Eventi",
        "url": "https://www.padovaoggi.it/eventi/",
        "curatore": "PadovaOggi / Citynews",
        "copertura": (
            "Padova e provincia; fonte editoriale generalista per scoprire manifestazioni "
            "e organizzatori."
        ),
        "gruppo": "Stampa locale e scoperta complementare",
        "priorita": "P2",
        "verifica": "R26",
        "raccolta": (
            "Consultazione del calendario e risalita all’organizzatore. Nessuna raccolta "
            "automatica validata: la lettura del dominio è bloccata da robots/accesso."
        ),
        "note": (
            "Inclusa esplicitamente su richiesta. La "
            "[rassegna stampa del progetto espositivo](https://www.1000facce.it/press.html) "
            "riporta il link alla scheda PadovaOggi e ne attribuisce la pubblicazione al 12 "
            "gennaio 2026; la stessa pagina conferma le date della mostra. È una prova indiretta "
            "di una pubblicazione di eventi 2026, non una lettura diretta del calendario attuale."
        ),
        "ultimo_controllo": "2026-11-13",
        "contatto_testo": (
            "Recapito redazionale da verificare sulla testata; non recuperato con sufficiente "
            "certezza in questa ricerca."
        ),
        "contatto_pagina": None,
        "riscontro_titolo": "Mille facce di una città, Galleria Civica Cavour",
        "riscontro_url": (
            "https://www.padovaoggi.it/eventi/"
            "mostra-mille-facce-citta-240mila-ritratti-padovani-galleria-cavour-16-gennaio-15-marzo-2026.html"
        ),
        "riscontro_quando": "16 gennaio – 15 marzo 2026",
    },
}


def _tool():
    spec = importlib.util.spec_from_file_location(
        "importa_registro_fonti", PROJECT_ROOT / "tools" / "importa_registro_fonti.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _import(destination: Path, *options: str) -> Path:
    code = _tool().main(["--registro", str(DOCUMENT), "--uscita", str(destination), *options])
    assert code == 0
    return destination


@pytest.fixture(scope="module")
def registry(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Il registro importato dal documento con la regola decisa in ADR-11."""
    return _import(tmp_path_factory.mktemp("fonti"), "--regola", "aperta")


def _sources(directory: Path):
    return [load_source(path) for path in sorted(directory.glob("*.toml"))]


def test_import_writes_twenty_seven_sources(registry: Path):
    assert [source.id for source in _sources(registry)] == [
        f"F{number:02d}" for number in range(1, 28)
    ]


def test_import_counts_match_the_document(registry: Path):
    sources = _sources(registry)
    assert Counter(source.priorita for source in sources) == {"P1": 8, "P2": 19}
    assert {source.id for source in sources if source.priorita == "P1"} == {
        "F01",
        "F02",
        "F03",
        "F04",
        "F05",
        "F07",
        "F10",
        "F11",
    }
    assert Counter(source.verifica for source in sources) == {"D26": 25, "IDX26": 1, "R26": 1}
    assert load_source(registry / "F21.toml").verifica == "IDX26"
    assert load_source(registry / "F27.toml").verifica == "R26"


@pytest.mark.parametrize("identifier", ["F03", "F21", "F27"])
def test_selected_sources_match_the_document_field_by_field(registry: Path, identifier: str):
    source = load_source(registry / f"{identifier}.toml")
    expected = EXPECTED[identifier]
    assert source.nome == expected["nome"]
    assert source.url == expected["url"]
    assert source.curatore == expected["curatore"]
    assert source.copertura == expected["copertura"]
    assert source.gruppo == expected["gruppo"]
    assert source.priorita == expected["priorita"]
    assert source.verifica == expected["verifica"]
    assert source.raccolta == expected["raccolta"]
    assert source.note == expected["note"]
    assert source.ultimo_controllo == expected["ultimo_controllo"]
    assert source.contatto.testo == expected["contatto_testo"]
    assert source.contatto.pagina == expected["contatto_pagina"]
    assert source.riscontro.titolo == expected["riscontro_titolo"]
    assert source.riscontro.url == expected["riscontro_url"]
    assert source.riscontro.quando == expected["riscontro_quando"]


def test_import_applies_the_requested_rule(registry: Path):
    """ADR-11: l'importazione del 2026-11-13 è stata fatta con ``--regola aperta``."""
    sources = _sources(registry)
    assert {source.pubblicazione.regola for source in sources} == {"aperta"}
    assert {source.pubblicazione.adesione for source in sources} == {"non_contattata"}
    assert {source.pubblicazione.aggiornato_il for source in sources} == {IMPORT_DATE}


def test_import_default_rule_is_the_prudent_one(tmp_path: Path):
    sources = _sources(_import(tmp_path))
    assert {source.pubblicazione.regola for source in sources} == {"su_adesione"}


def test_canonical_writer_matches_the_imported_file(registry: Path):
    source = load_source(registry / "F03.toml")
    assert source_to_toml(source) == (registry / "F03.toml").read_text(encoding="utf-8")


def test_absent_optional_keys_are_not_written(registry: Path):
    text = (registry / "F27.toml").read_text(encoding="utf-8")
    assert "pagina = " not in text
    assert "limiti = " not in text
    assert "referente = " not in text


def test_production_registry_loads():
    archive = load_archive(PROJECT_ROOT / "archivio")
    assert archive.sources_ok
    assert LIVE_SOURCE_FILES


@pytest.mark.parametrize("path", LIVE_SOURCE_FILES, ids=lambda path: path.stem)
def test_production_source_is_in_canonical_form(path: Path, tmp_path: Path):
    """Leggere e riscrivere una fonte non cambia un byte: diff sempre leggibili."""
    source = load_source(path)
    destination = tmp_path / path.name
    write_source(destination, source)
    assert destination.read_bytes() == path.read_bytes()
