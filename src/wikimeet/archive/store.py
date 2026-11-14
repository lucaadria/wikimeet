"""Lettura e scrittura dell'archivio e generazione degli identificatori."""

from __future__ import annotations

import random
import re
import tomllib
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from pydantic import ValidationError

from .models import Category, Event, Source

ID_ALPHABET = "abcdefghijklmnopqrstuvwxyz234567"
ID_SUFFIX_LENGTH = 4
ID_SLUG_MAX_LENGTH = 40


@dataclass(frozen=True)
class Diagnostic:
    """Un errore o un avviso, con il file e il campo che lo riguarda."""

    path: Path
    field: str | None
    message: str
    severity: Literal["errore", "avviso"] = "errore"


@dataclass
class LoadedEvent:
    path: Path
    event: Event | None


@dataclass
class LoadedSource:
    path: Path
    source: Source | None


@dataclass
class Archive:
    root: Path
    events: list[LoadedEvent] = field(default_factory=list)
    categories: list[Category] = field(default_factory=list)
    categories_ok: bool = False
    sources: list[LoadedSource] = field(default_factory=list)
    sources_ok: bool = False
    diagnostics: list[Diagnostic] = field(default_factory=list)


def _field_path(parts: tuple[object, ...]) -> str:
    return ".".join(str(part) for part in parts)


def _validation_diagnostics(path: Path, error: ValidationError) -> list[Diagnostic]:
    """Traduce gli errori pydantic in messaggi italiani con percorso e campo."""
    diagnostics: list[Diagnostic] = []
    for item in error.errors():
        kind = item["type"]
        field_name = _field_path(item["loc"])
        if kind == "extra_forbidden":
            message = "chiave sconosciuta"
        elif kind == "missing":
            message = "campo obbligatorio assente"
        elif kind == "value_error":
            cause = item.get("ctx", {}).get("error")
            message = str(cause) if cause is not None else "valore non valido"
        elif kind == "literal_error":
            message = "valore non ammesso"
        elif kind == "string_type":
            message = "valore non valido: attesa una stringa"
        elif kind in {"bool_type", "bool_parsing"}:
            message = "valore non valido: atteso vero o falso"
        elif kind in {"int_type", "int_parsing"}:
            message = "valore non valido: atteso un numero intero"
        elif kind == "list_type":
            message = "valore non valido: attesa una lista"
        elif kind == "model_type":
            message = "valore non valido: attesa una tabella"
        else:
            message = "valore non valido"
        diagnostics.append(Diagnostic(path=path, field=field_name, message=message))
    return diagnostics


def _load_categories(root: Path, archive: Archive) -> None:
    path = root / "categorie.toml"
    if not path.is_file():
        archive.diagnostics.append(
            Diagnostic(path=path, field=None, message="file delle categorie assente")
        )
        return
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        archive.diagnostics.append(
            Diagnostic(path=path, field=None, message=f"errore di sintassi TOML: {error}")
        )
        return
    unknown = set(data) - {"categorie"}
    if unknown:
        for key in sorted(unknown):
            archive.diagnostics.append(
                Diagnostic(path=path, field=key, message="chiave sconosciuta")
            )
        return
    entries = data.get("categorie", [])
    if not isinstance(entries, list):
        archive.diagnostics.append(
            Diagnostic(path=path, field="categorie", message="valore non valido: attesa una lista")
        )
        return
    try:
        archive.categories = [Category.model_validate(entry) for entry in entries]
    except ValidationError as error:
        archive.diagnostics.extend(_validation_diagnostics(path, error))
        return
    archive.categories_ok = True


def _load_sources(root: Path, archive: Archive) -> None:
    sources_dir = root / "fonti"
    if not sources_dir.is_dir():
        archive.diagnostics.append(
            Diagnostic(path=sources_dir, field=None, message="cartella delle fonti assente")
        )
        return
    ok = True
    for path in sorted(sources_dir.glob("*.toml")):
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as error:
            archive.diagnostics.append(
                Diagnostic(path=path, field=None, message=f"errore di sintassi TOML: {error}")
            )
            archive.sources.append(LoadedSource(path=path, source=None))
            ok = False
            continue
        try:
            source = Source.model_validate(data)
        except ValidationError as error:
            archive.diagnostics.extend(_validation_diagnostics(path, error))
            archive.sources.append(LoadedSource(path=path, source=None))
            ok = False
            continue
        archive.sources.append(LoadedSource(path=path, source=source))
    archive.sources_ok = ok


def load_archive(root: Path | str) -> Archive:
    """Carica tutti i file dell'archivio senza fermarsi al primo errore."""
    root = Path(root)
    archive = Archive(root=root)
    _load_categories(root, archive)
    _load_sources(root, archive)

    events_dir = root / "eventi"
    if not events_dir.is_dir():
        archive.diagnostics.append(
            Diagnostic(path=events_dir, field=None, message="cartella degli eventi assente")
        )
        return archive

    for path in sorted(events_dir.glob("**/*.toml")):
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as error:
            archive.diagnostics.append(
                Diagnostic(path=path, field=None, message=f"errore di sintassi TOML: {error}")
            )
            archive.events.append(LoadedEvent(path=path, event=None))
            continue
        try:
            event = Event.model_validate(data)
        except ValidationError as error:
            archive.diagnostics.extend(_validation_diagnostics(path, error))
            archive.events.append(LoadedEvent(path=path, event=None))
            continue
        archive.events.append(LoadedEvent(path=path, event=event))

    return archive


def load_event(path: Path | str) -> Event:
    """Carica e valida un singolo file evento."""
    path = Path(path)
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return Event.model_validate(data)


def load_source(path: Path | str) -> Source:
    """Carica e valida un singolo file del registro delle fonti."""
    path = Path(path)
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return Source.model_validate(data)


def _quote(value: str) -> str:
    """Racchiude una stringa in virgolette TOML, con gli escape necessari."""
    escaped: list[str] = ['"']
    for char in value:
        if char == '"':
            escaped.append('\\"')
        elif char == "\\":
            escaped.append("\\\\")
        elif char == "\n":
            escaped.append("\\n")
        elif char == "\r":
            escaped.append("\\r")
        elif char == "\t":
            escaped.append("\\t")
        elif char == "\b":
            escaped.append("\\b")
        elif char == "\f":
            escaped.append("\\f")
        elif ord(char) < 0x20 or ord(char) == 0x7F:
            escaped.append(f"\\u{ord(char):04X}")
        else:
            escaped.append(char)
    escaped.append('"')
    return "".join(escaped)


def _scalar(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    return _quote(str(value))


def _key_values(names: tuple[str, ...], item: object) -> list[str]:
    lines: list[str] = []
    for name in names:
        value = getattr(item, name)
        if value is not None:
            lines.append(f"{name} = {_scalar(value)}")
    return lines


def event_to_toml(event: Event) -> str:
    """Serializza l'evento nella forma canonica, nell'ordine dello schema."""
    head = [
        f"schema = {_scalar(event.schema_version)}",
        f"id = {_scalar(event.id)}",
        f"tipo = {_scalar(event.tipo)}",
        f"titolo = {_scalar(event.titolo)}",
    ]
    head.extend(
        _key_values(
            ("categoria", "organizzatore", "rassegna", "nota", "nota_interna"),
            event,
        )
    )
    blocks: list[str] = ["\n".join(head)]

    if event.luogo is not None:
        place_lines = _key_values(("nome", "indirizzo", "comune", "zona"), event.luogo)
        if place_lines:
            blocks.append("\n".join(["[luogo]", *place_lines]))

    blocks.append(
        "\n".join(
            [
                "[fonte]",
                *_key_values(("id", "url", "tipo_url", "controllato_il"), event.fonte),
            ]
        )
    )
    blocks.append(
        "\n".join(
            [
                "[revisione]",
                *_key_values(("stato", "da", "il", "motivo"), event.revisione),
            ]
        )
    )

    for occurrence in event.occorrenze or []:
        occurrence_lines = _key_values(
            ("id", "data", "ora_inizio", "ora_fine", "tutto_il_giorno"), occurrence
        )
        occurrence_lines.append(f"stato = {_scalar(occurrence.stato)}")
        occurrence_lines.extend(_key_values(("nota_stato",), occurrence))
        blocks.append("\n".join(["[[occorrenze]]", *occurrence_lines]))

    if event.periodo is not None:
        blocks.append(
            "\n".join(
                [
                    "[periodo]",
                    *_key_values(("dal", "al", "stato", "nota_stato"), event.periodo),
                ]
            )
        )

    return "\n\n".join(blocks) + "\n"


def write_event(path: Path | str, event: Event) -> None:
    """Scrive l'evento nella forma canonica."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(event_to_toml(event), encoding="utf-8", newline="\n")


def source_to_toml(source: Source) -> str:
    """Serializza la fonte nella forma canonica, nell'ordine dello schema."""
    blocks: list[str] = [
        "\n".join(
            [
                f"schema = {_scalar(source.schema_version)}",
                f"id = {_scalar(source.id)}",
                f"nome = {_scalar(source.nome)}",
                f"url = {_scalar(source.url)}",
                f"curatore = {_scalar(source.curatore)}",
                f"copertura = {_scalar(source.copertura)}",
                f"gruppo = {_scalar(source.gruppo)}",
                f"priorita = {_scalar(source.priorita)}",
                f"verifica = {_scalar(source.verifica)}",
                f"raccolta = {_scalar(source.raccolta)}",
                f"note = {_scalar(source.note)}",
                f"ultimo_controllo = {_scalar(source.ultimo_controllo)}",
            ]
        ),
        "\n".join(["[contatto]", *_key_values(("testo", "pagina"), source.contatto)]),
        "\n".join(["[riscontro]", *_key_values(("titolo", "url", "quando"), source.riscontro)]),
        "\n".join(
            [
                "[pubblicazione]",
                *_key_values(
                    ("regola", "adesione", "limiti", "referente", "aggiornato_il"),
                    source.pubblicazione,
                ),
            ]
        ),
    ]
    return "\n\n".join(blocks) + "\n"


def write_source(path: Path | str, source: Source) -> None:
    """Scrive la fonte nella forma canonica."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source_to_toml(source), encoding="utf-8", newline="\n")


def slugify(title: str) -> str:
    """Riduce il titolo a minuscole ASCII separate da trattini singoli."""
    decomposed = unicodedata.normalize("NFKD", title)
    without_marks = "".join(char for char in decomposed if not unicodedata.combining(char))
    slug = re.sub(r"[^a-z0-9]+", "-", without_marks.lower())
    return slug.strip("-")


def new_id(title: str, rng: random.Random) -> str:
    """Genera un identificatore dal titolo più un suffisso casuale."""
    slug = slugify(title)[:ID_SLUG_MAX_LENGTH].strip("-") or "evento"
    suffix = "".join(rng.choice(ID_ALPHABET) for _ in range(ID_SUFFIX_LENGTH))
    return f"{slug}-{suffix}"
