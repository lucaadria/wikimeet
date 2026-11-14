"""Test di sicurezza: URL, escape e comandi esterni."""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

from wikimeet.archive.checks import validate_archive
from wikimeet.archive.store import load_archive, load_event, write_event
from wikimeet.cli import main

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"
ARCHIVE = FIXTURES / "archivio"
CONFIG = FIXTURES / "wikimeet.toml"
TODAY = "2026-11-13"


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "prova_ripristino", ROOT / "tools" / "prova_ripristino.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_clone_command_guards_against_option_injection():
    tool = _load_tool()
    command = tool.clone_command("git", "--upload-pack=maligno", Path("dest"))
    assert command == ["git", "clone", "--", "--upload-pack=maligno", "dest"]


def test_javascript_url_is_rejected(tmp_path: Path):
    archive = tmp_path / "archivio"
    shutil.copytree(ARCHIVE, archive)
    path = archive / "eventi" / "2026" / "le-piante-non-sono-animali-verdi-a1b2.toml"
    event = load_event(path)
    event.fonte.url = "javascript:alert(1)"
    write_event(path, event)

    diagnostics = validate_archive(load_archive(archive), TODAY)
    assert any(item.severity == "errore" and item.field == "fonte.url" for item in diagnostics)

    output = tmp_path / "site"
    code = main(
        [
            "costruisci",
            "--archivio",
            str(archive),
            "--oggi",
            TODAY,
            "--uscita",
            str(output),
            "--config",
            str(CONFIG),
        ]
    )
    assert code == 1
    assert not (output / "index.html").is_file()


def test_quotes_and_tags_in_a_title_do_not_escape_the_text(tmp_path: Path):
    archive = tmp_path / "archivio"
    shutil.copytree(ARCHIVE, archive)
    path = archive / "eventi" / "2026" / "le-piante-non-sono-animali-verdi-a1b2.toml"
    event = load_event(path)
    event.titolo = '"><img src="https://evil.example/x">'
    write_event(path, event)

    output = tmp_path / "site"
    code = main(
        [
            "costruisci",
            "--archivio",
            str(archive),
            "--oggi",
            TODAY,
            "--uscita",
            str(output),
            "--config",
            str(CONFIG),
        ]
    )
    assert code == 0
    home = (output / "index.html").read_text(encoding="utf-8")
    assert "<img" not in home
    assert "&lt;img" in home
    assert main(["verifica-sito", str(output)]) == 0


def test_control_workflow_ends_curl_options_before_the_url():
    text = (ROOT / ".github" / "workflows" / "controllo.yml").read_text(encoding="utf-8")
    assert "-w '%{http_code}' -- \"$SITO_URL\"" in text
