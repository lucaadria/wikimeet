"""Da HTML a informazioni di base: titolo, testo a blocchi, link, JSON-LD.

Funzioni pure: niente rete, niente orologio, niente scritture. Il contenuto
della pagina è un dato: nessun testo letto qui viene mai trattato come istruzione.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from html.parser import HTMLParser

VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
SKIP = frozenset({"script", "style", "noscript", "template", "svg"})
BLOCK = frozenset(
    "address article aside blockquote body dd details div dl dt fieldset figcaption figure "
    "footer form h1 h2 h3 h4 h5 h6 header hr li main nav ol p pre section table tbody td "
    "tfoot th thead tr ul button".split()
)
ROOTS = frozenset({"#root", "html", "body"})
NAV = frozenset({"nav", "footer"})
CONTEXT_LINES = 8
CONTEXT_CHARS = 200


def normalize(text: str) -> str:
    """Forma di confronto: minuscole, spazi unici, apostrofi tipografici equiparati."""
    text = text.replace("’", "'").replace("‘", "'").replace(" ", " ")
    return " ".join(text.casefold().split())


class _Node:
    __slots__ = ("tag", "attrs", "children", "parent", "_text", "_norm")

    def __init__(self, tag: str, attrs: dict[str, str], parent: _Node | None):
        self.tag = tag
        self.attrs = attrs
        self.children: list[_Node | str] = []
        self.parent = parent
        self._text: str | None = None
        self._norm: str | None = None

    def nodes(self) -> list[_Node]:
        return [child for child in self.children if isinstance(child, _Node)]

    def text(self) -> str:
        if self._text is None:
            parts: list[str] = []
            for child in self.children:
                if isinstance(child, str):
                    parts.append(child)
                else:
                    inner = child.text()
                    parts.append(f" {inner} " if child.tag in BLOCK or child.tag == "br" else inner)
            self._text = "".join(parts)
        return self._text

    def norm(self) -> str:
        if self._norm is None:
            self._norm = normalize(self.text())
        return self._norm

    def reset(self) -> None:
        self._text = None
        self._norm = None
        for child in self.nodes():
            child.reset()


class _Builder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("#root", {}, None)
        self.stack = [self.root]
        self.skip_tag: str | None = None
        self.skip_depth = 0
        self.ld_buffer: list[str] | None = None
        self.ld_blocks: list[str] = []
        self.title_parts: list[str] = []
        self.in_title = False
        self.canonical: str | None = None
        self.og_url: str | None = None

    def handle_starttag(self, tag, attrs):
        values = {name: (value or "") for name, value in attrs}
        if self.skip_tag is not None:
            if tag == self.skip_tag:
                self.skip_depth += 1
            return
        if tag in SKIP:
            self.skip_tag, self.skip_depth = tag, 1
            if tag == "script" and "ld+json" in values.get("type", "").lower():
                self.ld_buffer = []
            return
        if tag == "link":
            if "canonical" in values.get("rel", "").lower().split() and values.get("href"):
                self.canonical = self.canonical or values["href"].strip()
            return
        if tag == "meta":
            if values.get("property", "").lower() == "og:url" and values.get("content"):
                self.og_url = self.og_url or values["content"].strip()
            return
        if tag == "title":
            self.in_title = True
            return
        self._auto_close(tag)
        node = _Node(tag, values, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def _auto_close(self, tag: str) -> None:
        if tag == "li":
            for index in range(len(self.stack) - 1, 0, -1):
                if self.stack[index].tag in {"ul", "ol"}:
                    break
                if self.stack[index].tag == "li":
                    del self.stack[index:]
                    break
        elif tag in BLOCK and self.stack[-1].tag == "p":
            self.stack.pop()

    def handle_endtag(self, tag):
        if self.skip_tag is not None:
            if tag == self.skip_tag:
                self.skip_depth -= 1
                if self.skip_depth == 0:
                    if self.ld_buffer is not None:
                        self.ld_blocks.append("".join(self.ld_buffer))
                        self.ld_buffer = None
                    self.skip_tag = None
            return
        if tag == "title":
            self.in_title = False
            return
        if tag in VOID:
            return
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        if self.skip_tag is not None:
            if self.ld_buffer is not None:
                self.ld_buffer.append(data)
            return
        if self.in_title:
            self.title_parts.append(data)
            return
        self.stack[-1].children.append(data)


@dataclass(frozen=True)
class Link:
    href: str
    testo: str
    contesto: tuple[str, ...]
    in_nav: bool


@dataclass(frozen=True)
class Exclusion:
    frase: str
    blocchi: int
    link: int


@dataclass(frozen=True)
class PageInfo:
    titolo: str
    canonico: str | None
    og_url: str | None
    blocchi: tuple[str, ...]
    link: tuple[Link, ...]
    json_ld: tuple[object, ...]
    esclusioni: tuple[Exclusion, ...]
    avvisi: tuple[str, ...]


def _find(node: _Node, phrase: str) -> list[_Node]:
    """Il blocco più piccolo che contiene la frase."""
    if phrase not in node.norm():
        return []
    hits: list[_Node] = []
    for child in node.nodes():
        if phrase in child.norm():
            hits.extend(_find(child, phrase))
    if not hits:
        return [node]
    if node.tag in BLOCK or node.tag in ROOTS:
        if any(hit.tag not in BLOCK and hit.tag not in ROOTS for hit in hits):
            return [node]
    return hits


def _count_links(node: _Node) -> int:
    total = 1 if node.tag == "a" and node.attrs.get("href") else 0
    return total + sum(_count_links(child) for child in node.nodes())


def _exclude(root: _Node, phrases: Iterable[str]) -> tuple[list[Exclusion], list[str]]:
    results: list[Exclusion] = []
    warnings: list[str] = []
    for phrase in phrases:
        key = normalize(phrase)
        root.reset()
        targets = _find(root, key) if key else []
        removed = 0
        lost = 0
        seen: set[int] = set()
        for target in targets:
            if id(target) in seen:
                continue
            seen.add(id(target))
            if target.tag in ROOTS or target.parent is None:
                warnings.append(
                    f"la frase «{phrase}» si trova nel testo diretto di <{target.tag}>: "
                    "nessun blocco da togliere"
                )
                continue
            lost += _count_links(target)
            target.parent.children = [
                child for child in target.parent.children if child is not target
            ]
            removed += 1
        results.append(Exclusion(phrase, removed, lost))
    root.reset()
    return results, warnings


def _lines(node: _Node) -> list[str]:
    """Righe di testo: ogni blocco chiude la riga; i tag in linea restano nella stessa riga."""
    lines: list[str] = []
    buffer: list[str] = []

    def flush() -> None:
        text = " ".join(" ".join(buffer).split())
        buffer.clear()
        if text:
            lines.append(text)

    def walk(current: _Node) -> None:
        for child in current.children:
            if isinstance(child, str):
                buffer.append(child)
            elif child.tag in BLOCK or child.tag == "br":
                flush()
                walk(child)
                flush()
            else:
                walk(child)

    walk(node)
    flush()
    return lines


def _links(node: _Node, nav: bool, found: list[Link]) -> None:
    nav = nav or node.tag in NAV
    href = node.attrs.get("href", "").strip()
    if node.tag == "a" and href and not href.startswith(("#", "javascript:")):
        text = " ".join(node.text().split()) or node.attrs.get("aria-label", "").strip()
        scope: _Node | None = node.parent
        while scope is not None and scope.tag not in {"article", "li"}:
            scope = scope.parent
        if scope is None:
            scope = node.parent
            while scope is not None and scope.tag not in BLOCK:
                scope = scope.parent
        context = tuple(
            line[:CONTEXT_CHARS] for line in (_lines(scope) if scope else [])[:CONTEXT_LINES]
        )
        found.append(Link(href, text, context, nav))
    for child in node.nodes():
        _links(child, nav, found)


def _event_objects(value: object) -> Iterable[dict]:
    if isinstance(value, list):
        for item in value:
            yield from _event_objects(item)
    elif isinstance(value, dict):
        kinds = value.get("@type")
        kinds = kinds if isinstance(kinds, list) else [kinds]
        if any(isinstance(kind, str) and kind.endswith("Event") for kind in kinds):
            yield value
        for key in ("@graph", "itemListElement", "item"):
            if key in value:
                yield from _event_objects(value[key])


def json_ld_events(page: PageInfo) -> list[dict]:
    """Gli oggetti ``Event`` presenti nei dati strutturati della pagina."""
    return [event for block in page.json_ld for event in _event_objects(block)]


def parse_page(html: str, exclusions: Iterable[str] = ()) -> PageInfo:
    """Legge una pagina. Le frasi escluse tolgono il blocco più piccolo che le contiene."""
    builder = _Builder()
    builder.feed(html)
    builder.close()
    warnings: list[str] = []
    ld: list[object] = []
    for raw in builder.ld_blocks:
        try:
            ld.append(json.loads(raw))
        except ValueError:
            warnings.append("dati strutturati JSON-LD non validi: ignorati")
    done, extra = _exclude(builder.root, exclusions)
    warnings.extend(extra)
    found: list[Link] = []
    _links(builder.root, False, found)
    return PageInfo(
        titolo=" ".join("".join(builder.title_parts).split()),
        canonico=builder.canonical,
        og_url=builder.og_url,
        blocchi=tuple(_lines(builder.root)),
        link=tuple(found),
        json_ld=tuple(ld),
        esclusioni=tuple(done),
        avvisi=tuple(warnings),
    )
