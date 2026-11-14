"""Controlli sul sito generato."""

from __future__ import annotations

import datetime as dt
import gzip
import json
import os
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

REQUIRED_PAGES = [
    "index.html",
    "tutti/index.html",
    "fonti/index.html",
    "regole/index.html",
    "chi-siamo/index.html",
    "404.html",
]

VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}

HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
DATE_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
TIME_PATTERN = re.compile(r"^[0-9]{2}:[0-9]{2}$")
EXTERNAL_PREFIXES = ("mailto:", "tel:", "http://", "https://", "//")


class PageParser(HTMLParser):
    """Raccoglie struttura e anomalie di una pagina."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.errors: list[str] = []
        self.tags: list[tuple[str, dict[str, str]]] = []
        self.headings: list[int] = []
        self.links: list[tuple[str | None, str]] = []
        self.times: list[tuple[str, str]] = []
        self.ids: set[str] = set()
        self.lang: str | None = None
        self._in_link = False
        self._link_href: str | None = None
        self._link_text: list[str] = []

    def _record(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: value or "" for name, value in attrs}
        self.tags.append((tag, attributes))
        if attributes.get("id"):
            self.ids.add(attributes["id"])
        if tag == "html":
            self.lang = attributes.get("lang")
        if tag in HEADING_TAGS:
            self.headings.append(int(tag[1]))
        if tag == "time":
            self.times.append((attributes.get("datetime", ""), attributes.get("class", "")))
        if tag == "a":
            self._in_link = True
            self._link_href = attributes.get("href")
            self._link_text = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._record(tag, attrs)
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._record(tag, attrs)
        if tag not in VOID_TAGS:
            self.errors.append(f"tag autochiuso non ammesso: <{tag}/>")

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._in_link:
            self.links.append((self._link_href, "".join(self._link_text).strip()))
            self._in_link = False
            self._link_href = None
            self._link_text = []
        if tag in VOID_TAGS:
            return
        if not self.stack:
            self.errors.append(f"chiusura inattesa di </{tag}>")
            return
        if self.stack[-1] == tag:
            self.stack.pop()
            return
        if tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.errors.append(f"tag <{self.stack.pop()}> non chiuso prima di </{tag}>")
            if self.stack:
                self.stack.pop()
            return
        self.errors.append(f"chiusura inattesa di </{tag}>")

    def handle_data(self, data: str) -> None:
        if self._in_link:
            self._link_text.append(data)


def _parse_page(path: Path) -> tuple[PageParser | None, list[str]]:
    messages: list[str] = []
    if not path.is_file():
        return None, [f"{path}: pagina mancante"]
    parser = PageParser()
    try:
        parser.feed(path.read_text(encoding="utf-8"))
        parser.close()
    except Exception as error:  # noqa: BLE001 - un parser non deve fermare i controlli
        return None, [f"{path}: HTML non analizzabile: {error}"]
    if parser.stack:
        parser.errors.extend(f"tag <{tag}> non chiuso" for tag in parser.stack)
    for error in parser.errors:
        messages.append(f"{path}: {error}")
    return parser, messages


def _valid_datetime(value: str) -> bool:
    if DATE_PATTERN.fullmatch(value):
        try:
            dt.date.fromisoformat(value)
        except ValueError:
            return False
        return True
    if TIME_PATTERN.fullmatch(value):
        try:
            dt.time.fromisoformat(value)
        except ValueError:
            return False
        return True
    try:
        dt.datetime.fromisoformat(value)
    except ValueError:
        return False
    return True


def _link_target(root: Path, page: Path, href: str) -> tuple[Path | None, str]:
    if href.startswith(EXTERNAL_PREFIXES):
        return None, ""
    path_part, _, fragment = href.partition("#")
    path_part = path_part.split("?", 1)[0]
    if path_part == "":
        target = page
    elif path_part.startswith("/"):
        target = root / path_part.lstrip("/")
    else:
        target = page.parent / path_part
    if path_part.endswith("/") or target.is_dir():
        target = target / "index.html"
    return Path(os.path.normpath(target)).resolve(), fragment


def _check_reserved(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"nota_interna", "da"}:
                found.append(key)
            found.extend(_check_reserved(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_check_reserved(item))
    return found


def verify_site(root: Path | str) -> list[str]:
    """Restituisce i problemi trovati; lista vuota se il sito è valido."""
    root = Path(root).resolve()
    messages: list[str] = []

    index_path = root / "index.html"
    if index_path.is_file():
        size = len(gzip.compress(index_path.read_bytes(), compresslevel=9))
        if size > 50 * 1024:
            messages.append(f"{index_path}: {size} byte compressi, oltre il limite di 50 KB")

    for page in REQUIRED_PAGES:
        if not (root / page).is_file():
            messages.append(f"{root / page}: pagina mancante")

    html_files = sorted(path.resolve() for path in root.rglob("*.html") if path.is_file())
    parsers: dict[Path, PageParser] = {}
    for path in html_files:
        parser, page_messages = _parse_page(path)
        messages.extend(page_messages)
        if parser is not None:
            parsers[path] = parser

    build_date: str | None = None
    for path, parser in parsers.items():
        for tag, attributes in parser.tags:
            if tag in {"script", "iframe"}:
                messages.append(f"{path}: elemento <{tag}> non ammesso")
            if tag == "img" and not attributes.get("src", "").startswith("data:"):
                messages.append(f"{path}: immagine con sorgente remota")
            if tag == "link":
                messages.append(f"{path}: elemento <link> non ammesso")
            for name in attributes:
                if name.startswith("on"):
                    messages.append(f"{path}: attributo evento «{name}» non ammesso")
            if tag == "meta" and attributes.get("name") == "wikimeet:build":
                if path == index_path:
                    build_date = attributes.get("content")

        if parser.lang is None:
            messages.append(f"{path}: manca lang su <html>")
        h1_count = parser.headings.count(1)
        if h1_count != 1:
            messages.append(f"{path}: {h1_count} elementi h1 invece di uno")
        previous = 0
        for level in parser.headings:
            if previous and level > previous + 1:
                messages.append(f"{path}: salto di livello da h{previous} a h{level}")
            previous = level
        for value, _ in parser.times:
            if not _valid_datetime(value):
                messages.append(f'{path}: <time datetime="{value}"> non valido')

    if index_path in parsers and build_date is None:
        messages.append(f"{index_path}: manca meta wikimeet:build")

    for path, parser in parsers.items():
        for href, text in parser.links:
            if not text:
                messages.append(f"{path}: collegamento senza testo verso {href or '(vuoto)'}")
            if href is None:
                messages.append(f"{path}: collegamento senza attributo href")
                continue
            target, fragment = _link_target(root, path, href)
            if target is None:
                continue
            try:
                target.relative_to(root)
            except ValueError:
                messages.append(f"{path}: collegamento fuori dal sito: {href}")
                continue
            if not target.is_file():
                messages.append(f"{path}: collegamento interno rotto: {href}")
                continue
            if fragment:
                target_parser = parsers.get(target)
                if target_parser is not None and fragment not in target_parser.ids:
                    messages.append(f"{path}: frammento inesistente «#{fragment}» verso {href}")

    if build_date is not None and DATE_PATTERN.fullmatch(build_date):
        for path, parser in parsers.items():
            for value, classes in parser.times:
                if "data-evento" in classes.split() and value < build_date:
                    messages.append(
                        f"{path}: occorrenza del {value} precedente al build {build_date}"
                    )
    elif build_date is not None:
        messages.append(f"{index_path}: meta wikimeet:build non valido")

    json_path = root / "eventi.json"
    if not json_path.is_file():
        messages.append(f"{json_path}: file mancante")
    else:
        try:
            payload = json.loads(json_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            messages.append(f"{json_path}: JSON non valido: {error}")
        else:
            reserved = _check_reserved(payload)
            for key in sorted(set(reserved)):
                messages.append(f"{json_path}: campo riservato «{key}»")
            if build_date is not None and isinstance(payload, dict):
                for entry in payload.get("voci", []):
                    if not isinstance(entry, dict):
                        continue
                    data = entry.get("data")
                    if isinstance(data, str) and DATE_PATTERN.fullmatch(data):
                        if data < build_date:
                            messages.append(
                                f"{json_path}: occorrenza del {data} "
                                f"precedente al build {build_date}"
                            )

    return messages
