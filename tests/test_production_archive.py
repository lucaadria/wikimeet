"""Integrità dell'archivio di produzione.

Il controllo non fissa una data di calendario né un elenco di eventi: l'archivio
cresce e viene corretto ogni settimana. Si valida «alla data più recente che
l'archivio stesso registra», così un controllo fatto ieri non risulta nel futuro.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

from wikimeet.archive.checks import validate_archive
from wikimeet.archive.store import load_archive, load_event, write_event
from wikimeet.site.build import last_revision

ROOT = Path(__file__).resolve().parents[1]
EVENT_FILES = sorted((ROOT / "archivio" / "eventi").glob("**/*.toml"))


def test_production_archive_has_no_errors():
    archive = load_archive(ROOT / "archivio")
    events = [item.event for item in archive.events if item.event is not None]
    assert len(events) == len(archive.events) == len(EVENT_FILES)
    assert archive.sources_ok and archive.categories_ok

    latest = last_revision(archive, dt.date(2026, 11, 13))
    errors = [item for item in validate_archive(archive, latest) if item.severity == "errore"]
    assert errors == []


def test_production_events_are_in_canonical_form(tmp_path: Path):
    """Leggere e riscrivere un evento non cambia un byte: diff sempre leggibili."""
    for path in EVENT_FILES:
        destination = tmp_path / path.name
        write_event(destination, load_event(path))
        assert destination.read_bytes() == path.read_bytes(), path.name
