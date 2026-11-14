"""Test della selezione pubblicata in bacheca."""

from __future__ import annotations

import shutil
from pathlib import Path

from wikimeet.archive.selection import published_items
from wikimeet.archive.store import load_archive

ARCHIVE = Path(__file__).parent / "fixtures" / "archivio"
TODAY = "2026-11-13"


def _items(archive_path: Path = ARCHIVE):
    return published_items(load_archive(archive_path), TODAY)


def test_expected_order():
    identifiers = [item.event.id for item in _items()]
    assert identifiers == [
        "novembre-patavino-2026-o7p8",
        "donne-di-quadri-c3d4",
        "donne-di-quadri-c3d4",
        "autunno-in-piazza-k3l4",
        "artifacts-e5f6",
        "conosci-scegli-lavora-i9j2",
        "conosci-scegli-lavora-i9j2",
        "le-piante-non-sono-animali-verdi-a1b2",
        "alcesti-m5n6",
    ]


def test_past_event_is_excluded():
    assert "minnie-e-moskowitz-k7qd" not in [item.event.id for item in _items()]


def test_draft_is_excluded():
    assert "le-piante-non-sono-animali-verdi-bozza-s3t4" not in [item.event.id for item in _items()]


def test_two_occurrences_on_the_same_day_keep_their_order():
    items = [item for item in _items() if item.event.id == "donne-di-quadri-c3d4"]
    assert [item.ora_inizio for item in items] == ["15:30", "17:30"]


def test_periods_are_returned_as_periods():
    items = {item.event.id: item for item in _items()}
    for identifier in ("alcesti-m5n6", "novembre-patavino-2026-o7p8"):
        assert items[identifier].period is not None
        assert items[identifier].occurrence is None


def test_cancelled_occurrences_stay_visible(tmp_path: Path):
    archive_dir = tmp_path / "archivio"
    shutil.copytree(ARCHIVE, archive_dir)
    path = archive_dir / "eventi" / "2026" / "autunno-in-piazza-k3l4.toml"
    text = path.read_text(encoding="utf-8").replace('stato = "confermato"', 'stato = "annullato"')
    path.write_text(text, encoding="utf-8", newline="\n")

    item = next(item for item in _items(archive_dir) if item.event.id == "autunno-in-piazza-k3l4")
    assert item.occurrence is not None
    assert item.occurrence.stato == "annullato"


def _copy_archive(tmp_path: Path) -> Path:
    archive_dir = tmp_path / "archivio"
    shutil.copytree(ARCHIVE, archive_dir)
    return archive_dir


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, (path, old)
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")


def test_source_on_agreement_is_excluded_until_adherent():
    assert not any(
        item.event.id == "il-pasto-piu-importante-della-giornata-q9r2" for item in _items()
    )


def test_source_on_agreement_publishes_when_adherent(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    _edit(
        archive_dir / "fonti" / "F17.toml",
        'adesione = "non_contattata"',
        'adesione = "aderente"',
    )

    items = [
        item
        for item in _items(archive_dir)
        if item.event.id == "il-pasto-piu-importante-della-giornata-q9r2"
    ]
    assert len(items) == 2


def test_suspended_source_is_removed_without_touching_event_files(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    event_files = sorted((archive_dir / "eventi").glob("**/*.toml"))
    before = {path: path.read_bytes() for path in event_files}

    _edit(archive_dir / "fonti" / "F01.toml", 'regola = "aperta"', 'regola = "sospesa"')

    identifiers = [item.event.id for item in _items(archive_dir)]
    assert "novembre-patavino-2026-o7p8" not in identifiers
    assert {path: path.read_bytes() for path in event_files} == before


def test_event_of_an_unknown_source_is_not_published(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    (archive_dir / "fonti" / "F01.toml").unlink()

    identifiers = [item.event.id for item in _items(archive_dir)]
    assert "novembre-patavino-2026-o7p8" not in identifiers


def test_concluded_period_is_excluded(tmp_path: Path):
    archive_dir = _copy_archive(tmp_path)
    path = archive_dir / "eventi" / "2026" / "alcesti-m5n6.toml"
    _edit(path, 'dal = "2026-11-24"', 'dal = "2026-11-01"')
    _edit(path, 'al = "2026-11-29"', 'al = "2026-11-12"')

    identifiers = [item.event.id for item in _items(archive_dir)]
    assert "alcesti-m5n6" not in identifiers
