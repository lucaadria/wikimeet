"""Test del parser del registro delle fonti, inclusi i casi di errore."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _tool():
    spec = importlib.util.spec_from_file_location(
        "importa_registro_fonti", ROOT / "tools" / "importa_registro_fonti.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_parser_reads_the_real_document():
    tool = _tool()
    text = (ROOT / "docs" / "riferimenti" / "registro-fonti.md").read_text(encoding="utf-8")
    sources = tool.parse_registro(text, "aperta", "2026-11-13")
    assert len(sources) == 27
    assert [source.id for source in sources] == [f"F{n:02d}" for n in range(1, 28)]
    f27 = next(source for source in sources if source.id == "F27")
    assert f27.contatto.pagina is None


def test_table_with_missing_rows_is_reported():
    tool = _tool()
    text = (
        "## 1. Gruppo\n\n"
        "### F01 · Prova\n\n"
        "| Campo | Registro |\n"
        "|---|---|\n"
        "| Priorità e verifica | **P1 · D26** |\n\n"
        "Nota.\n"
    )
    with pytest.raises(tool.RegistroError, match="tabella"):
        tool.parse_registro(text, "aperta", "2026-11-13")


def test_entry_outside_a_section_is_reported():
    tool = _tool()
    with pytest.raises(tool.RegistroError, match="fuori da una sezione"):
        tool.parse_registro("### F01 · Prova\n", "aperta", "2026-11-13")


def test_empty_document_is_rejected():
    tool = _tool()
    with pytest.raises(tool.RegistroError, match="identificatori"):
        tool.parse_registro("", "aperta", "2026-11-13")
