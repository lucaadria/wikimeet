"""Test dei workflow di CI."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
NAMES = ("verifica.yml", "pubblica.yml", "controllo.yml")


def _load(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def _triggers(data: dict) -> object:
    return data.get("on", data.get(True))


def _uses(data: object) -> list[str]:
    found: list[str] = []
    if isinstance(data, dict):
        for key, value in data.items():
            if key == "uses" and isinstance(value, str):
                found.append(value)
            found.extend(_uses(value))
    elif isinstance(data, list):
        for item in data:
            found.extend(_uses(item))
    return found


def _runs(data: object) -> list[str]:
    found: list[str] = []
    if isinstance(data, dict):
        for key, value in data.items():
            if key == "run" and isinstance(value, str):
                found.append(value)
    if isinstance(data, dict):
        for value in data.values():
            found.extend(_runs(value))
    elif isinstance(data, list):
        for item in data:
            found.extend(_runs(item))
    return found


def test_yaml_is_valid_and_declares_permissions():
    for name in NAMES:
        data = _load(name)
        assert isinstance(data, dict), name
        assert "permissions" in data, name
        assert "jobs" in data, name


def test_permissions_are_minimal():
    assert _load("verifica.yml")["permissions"] == {"contents": "read"}
    assert _load("pubblica.yml")["permissions"] == {
        "contents": "read",
        "pages": "write",
        "id-token": "write",
    }
    assert _load("controllo.yml")["permissions"] == {
        "contents": "read",
        "issues": "write",
    }


def test_actions_are_pinned_to_exact_versions():
    for name in NAMES:
        for action in _uses(_load(name)):
            assert re.fullmatch(r"[^@]+@v[0-9]+\.[0-9]+\.[0-9]+", action), (name, action)


def test_publish_has_concurrency_and_schedule():
    data = _load("pubblica.yml")
    assert data["concurrency"] == {"group": "pages", "cancel-in-progress": False}
    triggers = _triggers(data)
    crons = [item["cron"] for item in triggers["schedule"]]
    assert len(crons) == 2
    for cron in crons:
        assert not cron.startswith("0 ")


def test_control_has_manual_thresholds_and_schedule():
    data = _load("controllo.yml")
    triggers = _triggers(data)
    inputs = triggers["workflow_dispatch"]["inputs"]
    assert inputs["soglia_giorni"]["default"] == "2"
    assert inputs["giorni_fonti"]["default"] == "10"
    assert len(triggers["schedule"]) == 1
    assert data["concurrency"] == {"group": "controllo", "cancel-in-progress": False}

    text = (WORKFLOWS / "controllo.yml").read_text(encoding="utf-8")
    assert "%{http_code}" in text
    assert '"200"' in text


def test_shell_snippets_are_valid_bash():
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("bash non disponibile")

    for name in NAMES:
        for script in _runs(_load(name)):
            result = subprocess.run([bash, "-n"], input=script, text=True, capture_output=True)
            assert result.returncode == 0, f"{name}: {result.stderr}"


def test_workflows_use_frozen_sync_and_the_project_commands():
    for name in NAMES:
        text = (WORKFLOWS / name).read_text(encoding="utf-8")
        assert "uv sync --frozen" in text, name
        assert "secrets." not in text, name
        assert 'version: "0.13.8"' in text, name
        assert 'python-version: "3.11"' in text, name

    verifica = (WORKFLOWS / "verifica.yml").read_text(encoding="utf-8")
    assert "uv run wm verifica" in verifica

    pubblica = (WORKFLOWS / "pubblica.yml").read_text(encoding="utf-8")
    assert "uv run wm verifica --solo-contenuti" in pubblica
    assert "uv run wm costruisci" in pubblica
    assert "uv run wm verifica-sito dist" in pubblica

    controllo = (WORKFLOWS / "controllo.yml").read_text(encoding="utf-8")
    assert "wikimeet.monitoring" in controllo
    assert "wm fonti --da-controllare" in controllo
    assert "gh issue create" in controllo
    assert "allarme" in controllo
