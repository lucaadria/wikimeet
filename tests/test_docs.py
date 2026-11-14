"""Coerenza tra la documentazione e i comandi disponibili."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from wikimeet.cli import build_parser

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = [
    "CLAUDE.md",
    "README.md",
    "docs/guida-curatore.md",
    "docs/operazioni.md",
]


def _subcommands() -> set[str]:
    parser = build_parser()
    action = next(item for item in parser._actions if isinstance(item, argparse._SubParsersAction))
    return set(action.choices)


def test_documented_commands_exist():
    commands = _subcommands()
    for relative in DOCUMENTS:
        text = (ROOT / relative).read_text(encoding="utf-8")
        for name in re.findall(r"\bwm ([a-z][a-z-]*)\b", text):
            assert name in commands, f"{relative}: comando «wm {name}» inesistente"


def test_operations_schedule_matches_the_workflows():
    text = (ROOT / "docs" / "operazioni.md").read_text(encoding="utf-8")
    publish = (ROOT / ".github" / "workflows" / "pubblica.yml").read_text(encoding="utf-8")
    control = (ROOT / ".github" / "workflows" / "controllo.yml").read_text(encoding="utf-8")
    assert "23:17" in text and "11:17" in text
    assert '"17 23 * * *"' in publish and '"17 11 * * *"' in publish
    assert '"23 */6 * * *"' in control
    assert "minuto 23" in text
