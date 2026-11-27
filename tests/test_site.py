"""Test del generatore e dei controlli del sito."""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
from pathlib import Path
from urllib.parse import urljoin

import pytest

from wikimeet.archive.store import load_archive, load_event, write_event
from wikimeet.cli import main
from wikimeet.site.build import build_site
from wikimeet.site.config import SiteConfig, SiteError, load_config
from wikimeet.site.verify import verify_site

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"
ARCHIVE = FIXTURES / "archivio"
CONFIG = FIXTURES / "wikimeet.toml"
TODAY = "2026-11-13"


def _build(output: Path, archive: Path = ARCHIVE, today: str = TODAY) -> list[Path]:
    config = load_config(CONFIG)
    written = build_site(
        load_archive(archive),
        config,
        dt.date.fromisoformat(today),
        output,
        CONFIG.parent / "contenuti",
    )
    return written


def _copy_archive(tmp_path: Path) -> Path:
    destination = tmp_path / "archivio"
    shutil.copytree(ARCHIVE, destination)
    return destination


def _home(tmp_path: Path, archive: Path = ARCHIVE, today: str = TODAY) -> str:
    output = tmp_path / "site"
    _build(output, archive, today)
    return (output / "index.html").read_text(encoding="utf-8")


def test_build_creates_every_page(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    for relative in (
        "index.html",
        "tutti/index.html",
        "fonti/index.html",
        "regole/index.html",
        "chi-siamo/index.html",
        "404.html",
        "robots.txt",
        "eventi.json",
    ):
        assert (output / relative).is_file(), relative
    assert verify_site(output) == []


def _set_category(archive: Path, identifier: str, category: str) -> None:
    path = archive / "eventi" / "2026" / f"{identifier}.toml"
    event = load_event(path)
    event.categoria = category
    write_event(path, event)


def test_type_filter_builds_a_static_page_for_each_type(tmp_path: Path):
    archive = _copy_archive(tmp_path)
    _set_category(archive, "artifacts-e5f6", "musica")
    _set_category(archive, "alcesti-m5n6", "teatro")

    output = tmp_path / "site"
    _build(output, archive)
    home = (output / "index.html").read_text(encoding="utf-8")

    assert 'class="filtro"' in home
    assert "Tipo di evento" in home
    assert 'href="./tipi/musica/"' in home
    assert 'href="./tipi/teatro/"' in home
    assert 'href="./tutti/"' in home
    assert 'href="./tipi/cinema/"' not in home

    tutti = (output / "tutti" / "index.html").read_text(encoding="utf-8")
    assert 'href="../tutti/" aria-current="page"' in tutti

    musica = (output / "tipi" / "musica" / "index.html").read_text(encoding="utf-8")
    assert "<h1>Musica</h1>" in musica
    assert "Artifacts" in musica
    assert "Alcesti" not in musica
    assert 'href="../../tutti/"' in musica
    assert 'href="../../tipi/musica/" aria-current="page"' in musica

    teatro = (output / "tipi" / "teatro" / "index.html").read_text(encoding="utf-8")
    assert "<h1>Teatro</h1>" in teatro
    assert "Alcesti" in teatro
    assert "Mostre, rassegne e periodi" in teatro
    assert "Artifacts" not in teatro
    assert 'href="../../tipi/teatro/" aria-current="page"' in teatro

    assert verify_site(output) == []


def test_type_filter_is_hidden_without_categorised_events(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    home = (output / "index.html").read_text(encoding="utf-8")
    assert 'class="filtro"' not in home
    assert not (output / "tipi").exists()


def test_type_filter_ignores_unpublished_events(tmp_path: Path):
    archive = _copy_archive(tmp_path)
    _set_category(archive, "artifacts-e5f6", "musica")
    _set_category(archive, "le-piante-non-sono-animali-verdi-bozza-s3t4", "cinema")

    output = tmp_path / "site"
    _build(output, archive)
    home = (output / "index.html").read_text(encoding="utf-8")

    assert 'href="./tipi/musica/"' in home
    assert 'href="./tipi/cinema/"' not in home
    assert not (output / "tipi" / "cinema").exists()


def test_home_excludes_past_draft_and_unpublishable(tmp_path: Path):
    home = _home(tmp_path)
    assert "Minnie e Moskowitz" not in home
    assert "le-piante-non-sono-animali-verdi-bozza-s3t4" not in home
    assert "Il pasto più importante della giornata" not in home


def test_day_order_and_missing_times(tmp_path: Path):
    home = _home(tmp_path)
    assert home.count("Donne di quadri") == 2
    assert home.index("15:30") < home.index("17:30") < home.index("Autunno in Piazza")
    assert "Autunno in Piazza" in home
    assert "Orario non indicato" in home
    assert "Artifacts" in home
    assert "00:00" not in home

    for relative in ("tutti/index.html", "fonti/index.html", "404.html"):
        assert "00:00" not in (tmp_path / "site" / relative).read_text(encoding="utf-8")


def test_periods_stay_out_of_the_days(tmp_path: Path):
    home = _home(tmp_path)
    marker = home.index("Mostre, rassegne e periodi")
    assert home.index("Novembre Patavino 2026") > marker
    assert home.index("Alcesti") > marker


def test_stale_warning_depends_on_the_date(tmp_path: Path):
    stale = _home(tmp_path / "stale", today="2026-11-25")
    assert "La bacheca non viene rivista da 12 giorni." in stale
    fresh = _home(tmp_path / "fresh", today="2026-11-14")
    assert "La bacheca non viene rivista" not in fresh


def test_script_in_a_title_is_escaped(tmp_path: Path):
    archive = _copy_archive(tmp_path)
    path = archive / "eventi" / "2026" / "le-piante-non-sono-animali-verdi-a1b2.toml"
    event = load_event(path)
    event.titolo = "<script>alert(1)</script>"
    write_event(path, event)

    output = tmp_path / "site"
    _build(output, archive)
    home = (output / "index.html").read_text(encoding="utf-8")
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in home
    assert "<script" not in home
    assert verify_site(output) == []


def test_cancelled_occurrence_is_written_in_words(tmp_path: Path):
    archive = _copy_archive(tmp_path)
    path = archive / "eventi" / "2026" / "donne-di-quadri-c3d4.toml"
    event = load_event(path)
    event.occorrenze[0].stato = "annullato"
    event.occorrenze[0].nota_stato = "Annullato dall'organizzatore"
    write_event(path, event)

    home = _home(tmp_path / "site", archive=archive)
    assert "Annullato — Annullato dall&#39;organizzatore" in home


def test_two_builds_are_identical(tmp_path: Path):
    first = tmp_path / "one"
    second = tmp_path / "two"
    _build(first)
    _build(second)
    files = sorted(path.relative_to(first) for path in first.rglob("*") if path.is_file())
    assert files == sorted(path.relative_to(second) for path in second.rglob("*") if path.is_file())
    for relative in files:
        assert (first / relative).read_bytes() == (second / relative).read_bytes(), relative


def test_home_matches_the_snapshot(tmp_path: Path):
    """Confronto con la pagina attesa, approvata da Luca il 2026-11-13.

    Lo snapshot è stato rigenerato dopo la correzione dei collegamenti
    relativi: il contenuto non cambia, cambiano le destinazioni dei link.
    """
    output = tmp_path / "site"
    _build(output)
    expected = FIXTURES / "sito" / "index.html"
    assert (output / "index.html").read_bytes() == expected.read_bytes()


def test_eventi_json_has_only_public_fields(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    payload = json.loads((output / "eventi.json").read_text(encoding="utf-8"))
    text = (output / "eventi.json").read_text(encoding="utf-8")
    assert "nota_interna" not in text
    assert '"da"' not in text
    assert isinstance(payload["voci"], list)
    assert payload["revisione"] == TODAY


def test_verifica_sito_reports_violations(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    index = output / "index.html"
    text = index.read_text(encoding="utf-8")
    text = text.replace('<html lang="it">', "<html>")
    text = text.replace("</main>", "<h1>Doppio</h1><script>alert(1)</script></main>")
    text = text.replace('href="./tutti/"', 'href="./manca/"', 1)
    text = text.replace('datetime="15:30"', 'datetime="99:99"', 1)
    index.write_text(text, encoding="utf-8", newline="\n")

    data_path = output / "eventi.json"
    payload = json.loads(data_path.read_text(encoding="utf-8"))
    payload["da"] = "luca"
    data_path.write_text(json.dumps(payload), encoding="utf-8", newline="\n")

    messages = "\n".join(verify_site(output))
    assert "manca lang" in messages
    assert "elemento <script>" in messages
    assert "collegamento interno rotto" in messages
    assert "elementi h1" in messages
    assert "non valido" in messages
    assert "campo riservato «da»" in messages


def test_verifica_sito_respects_the_size_budget(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    index = output / "index.html"
    index.write_text(
        '<!doctype html><html lang="it">' + os.urandom(200_000).hex() + "</html>",
        encoding="utf-8",
    )
    messages = "\n".join(verify_site(output))
    assert "oltre il limite di 50 KB" in messages


def test_cli_build_and_verify(tmp_path: Path):
    output = tmp_path / "site"
    code = main(
        [
            "costruisci",
            "--archivio",
            str(ARCHIVE),
            "--oggi",
            TODAY,
            "--uscita",
            str(output),
            "--config",
            str(CONFIG),
        ]
    )
    assert code == 0
    assert (output / "index.html").is_file()
    assert main(["verifica-sito", str(output)]) == 0


def test_internal_links_are_relative_to_the_site(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    for page in (
        "index.html",
        "tutti/index.html",
        "fonti/index.html",
        "regole/index.html",
        "chi-siamo/index.html",
        "404.html",
    ):
        text = (output / page).read_text(encoding="utf-8")
        assert 'href="/' not in text, page

    tutti = (output / "tutti" / "index.html").read_text(encoding="utf-8")
    assert 'href="../"' in tutti
    assert 'href="../fonti/"' in tutti

    base = "https://utente.github.io/wikimeet/tutti/"
    assert urljoin(base, "../tutti/") == "https://utente.github.io/wikimeet/tutti/"
    assert urljoin(base, "../fonti/") == "https://utente.github.io/wikimeet/fonti/"


def test_404_uses_the_public_base_url(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    text = (output / "404.html").read_text(encoding="utf-8")
    assert 'href="https://wikimeet.example/"' in text
    assert 'href="https://wikimeet.example/tutti/"' in text
    assert 'href="https://wikimeet.example/fonti/"' in text


def test_verifica_sito_catches_relative_and_fragment_links(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    index = output / "index.html"
    text = index.read_text(encoding="utf-8").replace(
        "</main>",
        '<a href="manca.html">Rotto</a><a href="#inesistente">Rotto</a></main>',
    )
    index.write_text(text, encoding="utf-8", newline="\n")

    messages = "\n".join(verify_site(output))
    assert "collegamento interno rotto" in messages
    assert "frammento inesistente" in messages


def test_verifica_sito_checks_every_html_page(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    (output / "extra.html").write_text(
        '<!doctype html><html lang="it"><head></head><body>'
        "<h1>Extra</h1><script>alert(1)</script></body></html>",
        encoding="utf-8",
    )
    messages = "\n".join(verify_site(output))
    assert "elemento <script>" in messages


def test_verifica_sito_rejects_self_closing_headings(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    index = output / "index.html"
    index.write_text(
        index.read_text(encoding="utf-8").replace("</main>", "<h1/></main>"),
        encoding="utf-8",
        newline="\n",
    )
    messages = "\n".join(verify_site(output))
    assert "tag autochiuso non ammesso" in messages
    assert "elementi h1" in messages


def test_verifica_sito_reports_stale_json_occurrences(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    data_path = output / "eventi.json"
    payload = json.loads(data_path.read_text(encoding="utf-8"))
    entry = next(item for item in payload["voci"] if "data" in item)
    entry["data"] = "2026-11-01"
    data_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8", newline="\n")

    messages = "\n".join(verify_site(output))
    assert "precedente al build" in messages


def test_verifica_sito_reports_heading_jumps(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    index = output / "index.html"
    index.write_text(
        index.read_text(encoding="utf-8").replace("</main>", "<h4>Salto</h4></main>"),
        encoding="utf-8",
        newline="\n",
    )
    messages = "\n".join(verify_site(output))
    assert "salto di livello" in messages


def test_verifica_sito_reports_stale_html_occurrences(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    index = output / "index.html"
    index.write_text(
        index.read_text(encoding="utf-8").replace(
            'datetime="2026-11-15"', 'datetime="2026-11-01"', 1
        ),
        encoding="utf-8",
        newline="\n",
    )
    messages = "\n".join(verify_site(output))
    assert "precedente al build" in messages


def test_verifica_sito_reports_links_without_text(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    index = output / "index.html"
    index.write_text(
        index.read_text(encoding="utf-8").replace("</main>", '<a href="./"></a></main>'),
        encoding="utf-8",
        newline="\n",
    )
    messages = "\n".join(verify_site(output))
    assert "collegamento senza testo" in messages


def test_verifica_sito_rejects_remote_resources_and_event_attributes(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    index = output / "index.html"
    text = index.read_text(encoding="utf-8").replace(
        "</head>",
        '<link rel="stylesheet" href="https://example.org/x.css"></head>',
    )
    text = text.replace(
        "</main>",
        '<img src="https://example.org/x.png" alt="x"><p onclick="alert(1)">x</p></main>',
    )
    index.write_text(text, encoding="utf-8", newline="\n")

    messages = "\n".join(verify_site(output))
    assert "elemento <link> non ammesso" in messages
    assert "immagine con sorgente remota" in messages
    assert "attributo evento «onclick»" in messages


def test_csp_is_exact_and_the_style_has_no_external_requests(tmp_path: Path):
    home = _home(tmp_path)
    assert (
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'\">" in home
    )
    style = (PROJECT_ROOT / "src" / "wikimeet" / "site" / "style.css").read_text(encoding="utf-8")
    assert "@import" not in style
    assert "url(" not in style


def _config_with(**changes: object) -> SiteConfig:
    data = load_config(CONFIG).model_dump()
    data.update(changes)
    return SiteConfig.model_validate(data)


def test_contact_is_the_mailbox_when_there_is_one(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    home = (output / "index.html").read_text(encoding="utf-8")
    about = (output / "chi-siamo" / "index.html").read_text(encoding="utf-8")
    assert '<a href="mailto:recapiti@wikimeet.example">Segnala un errore</a>' in home
    assert '<a href="mailto:recapiti@wikimeet.example">recapiti@wikimeet.example</a>' in about


def test_contact_falls_back_to_the_report_page(tmp_path: Path):
    config = _config_with(email_contatto=None, url_segnalazioni="https://example.org/segnala")
    output = tmp_path / "site"
    build_site(
        load_archive(ARCHIVE),
        config,
        dt.date.fromisoformat(TODAY),
        output,
        CONFIG.parent / "contenuti",
    )
    home = (output / "index.html").read_text(encoding="utf-8")
    about = (output / "chi-siamo" / "index.html").read_text(encoding="utf-8")
    assert '<a href="https://example.org/segnala">Segnala un errore</a>' in home
    assert "mailto:" not in home
    assert '<a href="https://example.org/segnala">apri una segnalazione</a>' in about
    assert verify_site(output) == []


def test_config_without_any_contact_is_rejected(tmp_path: Path):
    path = tmp_path / "wikimeet.toml"
    path.write_text(
        'nome_sito = "WikiMeet"\ncitta = "Padova"\nurl_base = "https://wikimeet.example/"\n',
        encoding="utf-8",
        newline="\n",
    )
    with pytest.raises(SiteError, match="serve un contatto"):
        load_config(path)


def test_config_rejects_a_report_page_that_is_not_http(tmp_path: Path):
    path = tmp_path / "wikimeet.toml"
    path.write_text(
        'nome_sito = "WikiMeet"\ncitta = "Padova"\nurl_base = "https://wikimeet.example/"\n'
        'url_segnalazioni = "javascript:alert(1)"\n',
        encoding="utf-8",
        newline="\n",
    )
    with pytest.raises(SiteError, match="url_segnalazioni"):
        load_config(path)


def test_optional_footer_fragment_appears_on_every_page(tmp_path: Path):
    contents = tmp_path / "contenuti"
    shutil.copytree(CONFIG.parent / "contenuti", contents)
    (contents / "piede.html").write_text(
        '<p>Dati: <a href="https://example.org/licenza">licenza di prova</a></p>\n',
        encoding="utf-8",
        newline="\n",
    )
    output = tmp_path / "site"
    build_site(
        load_archive(ARCHIVE),
        load_config(CONFIG),
        dt.date.fromisoformat(TODAY),
        output,
        contents,
    )
    for page in (
        "index.html",
        "tutti/index.html",
        "fonti/index.html",
        "regole/index.html",
        "chi-siamo/index.html",
        "404.html",
    ):
        text = (output / page).read_text(encoding="utf-8")
        assert '<a href="https://example.org/licenza">licenza di prova</a>' in text, page
    assert verify_site(output) == []


def test_eventi_json_declares_the_data_licence_when_configured(tmp_path: Path):
    output = tmp_path / "site"
    build_site(
        load_archive(ARCHIVE),
        _config_with(licenza_dati="CC-BY-SA-4.0"),
        dt.date.fromisoformat(TODAY),
        output,
        CONFIG.parent / "contenuti",
    )
    payload = json.loads((output / "eventi.json").read_text(encoding="utf-8"))
    assert payload["licenza"] == "CC-BY-SA-4.0"
    assert list(payload) == ["revisione", "licenza", "voci"]
    assert verify_site(output) == []


def test_eventi_json_has_no_licence_key_by_default(tmp_path: Path):
    output = tmp_path / "site"
    _build(output)
    payload = json.loads((output / "eventi.json").read_text(encoding="utf-8"))
    assert list(payload) == ["revisione", "voci"]
