"""Link alle pagine evento e candidati «pagina originale».

Funzioni pure: lavorano su ``PageInfo``, senza rete.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin, urlsplit

from .page import PageInfo, json_ld_events, normalize
from .settings import CollectionSettings, domain_matches, host_of


@dataclass(frozen=True)
class EventLink:
    url: str
    titolo: str
    contesto: tuple[str, ...]


@dataclass(frozen=True)
class Candidate:
    url: str
    testo: str
    punteggio: int
    motivi: tuple[str, ...]


def resolve(base: str, href: str) -> str | None:
    """Indirizzo assoluto http(s) senza frammento, oppure None."""
    absolute = urldefrag(urljoin(base, href.strip()))[0]
    if urlsplit(absolute).scheme not in {"http", "https"} or not host_of(absolute):
        return None
    return absolute


def url_key(url: str) -> str:
    """Chiave di confronto: host senza www, percorso senza barra finale, query."""
    parts = urlsplit(url)
    path = parts.path.rstrip("/") or "/"
    query = f"?{parts.query}" if parts.query else ""
    return f"{host_of(url)}{path}{query}"


def event_links(page: PageInfo, base_url: str, pattern: str) -> list[EventLink]:
    """Link dello stesso sito il cui percorso corrisponde all'espressione regolare."""
    regex = re.compile(pattern)
    base_host = host_of(base_url)
    found: dict[str, EventLink] = {}
    for link in page.link:
        if link.in_nav:
            continue
        url = resolve(base_url, link.href)
        if url is None or host_of(url) != base_host:
            continue
        if not regex.search(urlsplit(url).path):
            continue
        title = link.testo or (link.contesto[0] if link.contesto else "")
        known = found.get(url)
        if known is None:
            found[url] = EventLink(url, title, link.contesto)
        elif not known.titolo and title:
            found[url] = EventLink(url, title, known.contesto or link.contesto)
    return list(found.values())


def _structured_urls(value: object) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _structured_urls(item)
    elif isinstance(value, dict) and isinstance(value.get("url"), str):
        yield value["url"]


def original_candidates(
    page: PageInfo, page_url: str, settings: CollectionSettings
) -> list[Candidate]:
    """Link verso altri siti che potrebbero essere la pagina dell'organizzatore."""
    own = host_of(page_url)
    keywords = [normalize(word) for word in settings.originale.parole_chiave]
    scored: dict[str, tuple[int, str, list[str]]] = {}

    def add(url: str, text: str, score: int, reason: str) -> None:
        if host_of(url) == own:
            return
        if any(domain_matches(url, domain) for domain in settings.domini.non_originali):
            return
        current = scored.get(url)
        if current is None:
            scored[url] = (score, text, [reason])
        else:
            best = max(current[0], score)
            scored[url] = (best, current[1] or text, [*current[2], reason])

    for event in json_ld_events(page):
        for field in ("url", "organizer", "offers", "sameAs"):
            for raw in _structured_urls(event.get(field)):
                url = resolve(page_url, raw)
                if url:
                    add(url, "", 100, f"dati strutturati ({field})")
    for link in page.link:
        if link.in_nav:
            continue
        url = resolve(page_url, link.href)
        if url is None:
            continue
        text = normalize(link.testo)
        word = next((item for item in keywords if item and item in text), None)
        if word:
            add(url, link.testo, 50, f"testo del link contiene «{word}»")
        else:
            add(url, link.testo, 10, "link verso un altro sito")

    order = {url: index for index, url in enumerate(scored)}
    ranked = sorted(scored.items(), key=lambda item: (-item[1][0], order[item[0]]))
    return [
        Candidate(url, text, score, tuple(dict.fromkeys(reasons)))
        for url, (score, text, reasons) in ranked
    ]
