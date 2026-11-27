"""Raccolta a tre livelli e controlli di isolamento della rete."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from wikimeet.cli import main
from wikimeet.ingest.collect import collect
from wikimeet.ingest.errors import SettingsError
from wikimeet.ingest.settings import CollectionSettings, load_settings
from wikimeet.ingest.snapshot import from_file

FIXTURES = Path(__file__).parent / "fixtures" / "raccolta"
MOMENT = "2026-11-24T10:00:00+01:00"


class _FakeResult:
    def __init__(self, esito, motivo="", snapshot=None):
        self.esito, self.motivo, self.snapshot = esito, motivo, snapshot


class _FakeFetcher:
    """Registra le richieste e risponde con pagine finte."""

    def __init__(self, pages=None):
        self.pages = pages or {}
        self.requests: list[str] = []

    def get(self, url):
        from wikimeet.ingest.snapshot import from_network

        self.requests.append(url)
        if url in self.pages:
            body = self.pages[url].encode("utf-8")
            return _FakeResult("ok", "", from_network(body, url, url, 200, MOMENT, "utf-8"))
        return _FakeResult("errore", "risposta HTTP 404")


def _settings(**extra):
    data = {
        "domini": {"solo_manuale": ["eventi.example"], "non_originali": ["facebook.com"]},
        "originale": {"parole_chiave": ["sito ufficiale"]},
        "fonti": {"F99": {"link_evento": r"^/evento/[^/]+\.html$"}},
    }
    data.update(extra)
    return CollectionSettings.model_validate(data)


@pytest.fixture
def folder(tmp_path):
    pages = tmp_path / "pagine"
    pages.mkdir()
    shutil.copy(FIXTURES / "indice.html", pages / "indice.html")
    shutil.copy(FIXTURES / "evento-due.html", pages / "due.html")
    uno = (FIXTURES / "evento-uno.html").read_text(encoding="utf-8")
    (pages / "uno.html").write_text(uno.replace("{PORTA}", "9"), encoding="utf-8")
    return pages


def _run(folder, tmp_path, fetcher=None, settings=None, originals=1, output=True):
    index = from_file(folder / "indice.html", MOMENT)
    out = tmp_path / "out" if output else None
    fetcher = fetcher or _FakeFetcher({"http://127.0.0.1:9/originale/uno.html": "<p>Originale</p>"})
    report = collect(
        source_id="F99",
        index=index,
        settings=settings or _settings(),
        fetcher=fetcher,
        events_folder=folder,
        output=out,
        originals=originals,
        moment=MOMENT,
    )
    return report, out, fetcher


def test_three_levels_write_the_expected_tree(folder, tmp_path):
    report, out, fetcher = _run(folder, tmp_path)
    assert report.link_evento == 3
    assert sorted(path.name for path in (out / "indice").iterdir()) == [
        "elenco.html",
        "elenco.json",
    ]
    assert (out / "eventi" / "uno.json").is_file()
    assert (out / "eventi" / "due.html").is_file()
    assert report.da_salvare == ["https://eventi.example/evento/promo.html"]
    assert fetcher.requests == ["http://127.0.0.1:9/originale/uno.html"]
    original_json = next((out / "originali").glob("*.json"))
    assert json.loads(original_json.read_text(encoding="utf-8"))["tipo"] == "originale"
    event = json.loads((out / "eventi" / "uno.json").read_text(encoding="utf-8"))
    assert event["originale"][0]["esito"] == "ok"
    assert event["candidati_originale"][0]["punteggio"] == 100
    assert (out / "rapporto.md").is_file()


def test_manual_only_site_is_never_requested(folder, tmp_path):
    report, _, fetcher = _run(folder, tmp_path)
    assert all("eventi.example" not in url for url in fetcher.requests)
    assert "https://eventi.example/evento/promo.html" in report.da_salvare


def test_page_without_candidates_is_reported(folder, tmp_path):
    report, _, _ = _run(folder, tmp_path)
    assert "https://eventi.example/evento/due.html" in report.senza_candidati


def test_original_already_saved_is_not_requested_twice(folder, tmp_path):
    extra = (
        (folder / "uno.html")
        .read_text(encoding="utf-8")
        .replace("evento/uno.html", "evento/promo.html")
    )
    (folder / "promo.html").write_text(extra, encoding="utf-8")
    _, _, fetcher = _run(folder, tmp_path)
    assert fetcher.requests == ["http://127.0.0.1:9/originale/uno.html"]


def test_dry_run_writes_nothing(folder, tmp_path):
    report, out, _ = _run(folder, tmp_path, output=False)
    assert out is None and not (tmp_path / "out").exists()
    assert report.salvate


def test_excluded_phrases_are_applied_and_counted(folder, tmp_path):
    settings = _settings(escludi={"frasi": ["Leggi anche"]})
    report, out, _ = _run(folder, tmp_path, settings=settings)
    assert report.link_evento == 2
    assert report.esclusioni["Leggi anche"] == (1, 1)
    saved = json.loads((out / "indice" / "elenco.json").read_text(encoding="utf-8"))
    assert not any("Leggi anche" in line for line in saved["testo"])
    assert "Leggi anche" in (out / "indice" / "elenco.html").read_text(encoding="utf-8")
    assert "Leggi anche" in (out / "rapporto.md").read_text(encoding="utf-8")


def test_missing_source_rules_is_a_clear_error(folder, tmp_path):
    index = from_file(folder / "indice.html", MOMENT)
    with pytest.raises(SettingsError, match="F77"):
        collect(
            source_id="F77",
            index=index,
            settings=_settings(),
            fetcher=_FakeFetcher(),
            events_folder=None,
            output=None,
            originals=1,
            moment=MOMENT,
        )


def test_file_without_declared_address_needs_url_pagina(tmp_path):
    path = tmp_path / "x.html"
    path.write_text("<p>niente canonical</p>", encoding="utf-8")
    from wikimeet.ingest.errors import SnapshotError

    with pytest.raises(SnapshotError, match="--url-pagina"):
        from_file(path, MOMENT)
    assert from_file(path, MOMENT, "https://a.example/x").url == "https://a.example/x"


def test_settings_errors_name_file_and_field(tmp_path):
    path = tmp_path / "raccolta.toml"
    path.write_text('[escludi]\nfrasi = ["no"]\n', encoding="utf-8")
    with pytest.raises(SettingsError, match=r"escludi\.frasi"):
        load_settings(path)
    path.write_text("[altro]\nx = 1\n", encoding="utf-8")
    with pytest.raises(SettingsError, match="altro"):
        load_settings(path)
    path.write_text('[fonti.F01]\nlink_evento = "("\n', encoding="utf-8")
    with pytest.raises(SettingsError, match="espressione regolare"):
        load_settings(path)


def test_production_settings_are_valid():
    settings = load_settings(Path(__file__).resolve().parents[1] / "raccolta.toml")
    assert "F27" in settings.fonti


@pytest.mark.parametrize(
    ("source", "samples", "rejected"),
    [
        (
            "F01",
            [
                "/it/attivita-culturali/novembre-patavino-2026",
                "/it/musei/incontri-dautunno-2026",
            ],
            [
                "/it/attivita-culturali/didattica",
                "/it/attivita-culturali/video",
                "/it/calendar/month/2026-11",
            ],
        ),
        ("F02", ["/evento/amici-della-musica-concerti-per-lavvento-3/"], ["/eventi/"]),
        ("F05", ["/it/events/aircampus-padova"], ["/it/events/aircampus-padova/2026-11-27"]),
        ("F10", ["/film/hexe-il-regno-delle-streghe"], ["/questa-settimana/"]),
        (
            "F11",
            [
                "/proiezione/look-back-koreeda-hirokazu-giappone-2026-100-vos/",
                "/proiezione/look-back-koreeda-hirokazu-giappone-2026-100/2026-11-27/",
            ],
            ["/proiezioni/elenco/", "/series/look-back-koreeda-hirokazu-giappone-2026-100/"],
        ),
    ],
)
def test_production_link_patterns(source, samples, rejected):
    settings = load_settings(Path(__file__).resolve().parents[1] / "raccolta.toml")
    rules = settings.fonti[source]
    regex = re.compile(rules.link_evento)
    for path in samples:
        assert regex.search(path), f"{source}: non trova {path}"
    for path in rejected:
        assert not regex.search(path), f"{source}: trova anche {path}"


def test_only_fetch_module_touches_the_network():
    folder = Path(__file__).resolve().parents[1] / "src" / "wikimeet" / "ingest"
    forbidden = (
        "urllib.request",
        "http.client",
        "import socket",
        "urlopen",
        "import requests",
        "import httpx",
    )
    offenders = []
    for path in sorted(folder.glob("*.py")):
        if path.name == "fetch.py":
            continue
        text = path.read_text(encoding="utf-8")
        offenders += [f"{path.name}: {token}" for token in forbidden if token in text]
    assert offenders == []


def test_command_reports_unknown_source_and_missing_choice(tmp_path, capsys):
    assert main(["raccogli", "F98", "--file", str(tmp_path / "x.html")]) == 1
    assert "fonte non trovata" in capsys.readouterr().out
