"""Raccolta a tre livelli: indice, pagine evento, pagina originale.

Salva copie e informazioni di base in ``data/snapshot``. Non crea bozze
nell'archivio e non interpreta date, orari o luoghi.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from .errors import SettingsError, SnapshotError
from .fetch import OK, Fetcher
from .links import Candidate, EventLink, event_links, original_candidates, url_key
from .page import PageInfo, json_ld_events, parse_page
from .settings import CollectionSettings, host_of, is_manual_only
from .snapshot import Snapshot, from_file


@dataclass
class Report:
    fonte: str
    indice_url: str
    link_evento: int = 0
    salvate: list[str] = field(default_factory=list)
    da_salvare: list[str] = field(default_factory=list)
    originali: list[str] = field(default_factory=list)
    rifiutati: list[str] = field(default_factory=list)
    senza_candidati: list[str] = field(default_factory=list)
    esclusioni: dict[str, tuple[int, int]] = field(default_factory=dict)
    avvisi: list[str] = field(default_factory=list)
    richieste: list[str] = field(default_factory=list)

    def markdown(self) -> str:
        def section(title: str, rows: list[str]) -> list[str]:
            return [f"## {title} ({len(rows)})", "", *(rows or ["nessuno"]), ""]

        lines = [f"# Raccolta {self.fonte}", "", f"Indice: {self.indice_url}", ""]
        lines += [f"Link alle pagine evento trovati: {self.link_evento}", ""]
        lines += section("Pagine salvate", [f"- {item}" for item in self.salvate])
        lines += section("Da salvare a mano", [f"- {item}" for item in self.da_salvare])
        lines += section("Pagine originali visitate", [f"- {item}" for item in self.originali])
        lines += section("Rifiutate o non raggiunte", [f"- {item}" for item in self.rifiutati])
        lines += section(
            "Nessun candidato originale (la pagina potrebbe essere già l'originale)",
            [f"- {item}" for item in self.senza_candidati],
        )
        lines += section(
            "Esclusioni applicate",
            [
                f"- «{phrase}»: {blocks} blocchi tolti, {links} link persi"
                for phrase, (blocks, links) in self.esclusioni.items()
            ],
        )
        lines += section("Avvisi", [f"- {item}" for item in self.avvisi])
        lines += section("Richieste di rete fatte", [f"- {item}" for item in self.richieste])
        return "\n".join(lines)


def _slug(url: str) -> str:
    parts = urlsplit(url)
    last = parts.path.rstrip("/").rsplit("/", 1)[-1]
    last = re.sub(r"\.html?$", "", last)
    text = re.sub(r"[^a-z0-9]+", "-", last.lower()).strip("-")
    return (text or "indice")[:80]


def _page_dict(kind: str, snap: Snapshot, page: PageInfo) -> dict:
    return {
        "tipo": kind,
        "url": snap.url,
        "url_finale": snap.url_finale,
        "provenienza": snap.provenienza,
        "file_origine": snap.file_origine,
        "momento": snap.momento,
        "stato_http": snap.stato_http,
        "sha256": snap.sha256,
        "titolo": page.titolo,
        "canonico": page.canonico,
        "testo": list(page.blocchi),
        "json_ld_eventi": json_ld_events(page),
        "esclusioni": [
            {"frase": item.frase, "blocchi": item.blocchi, "link": item.link}
            for item in page.esclusioni
        ],
        "avvisi": list(page.avvisi),
    }


class _Writer:
    def __init__(self, root: Path | None):
        self.root = root
        self.names: dict[str, str] = {}

    def name(self, folder: str, url: str, base: str) -> str:
        key = f"{folder}/{base}"
        if self.names.get(key, url) != url:
            base = f"{base}-{hashlib.sha256(url.encode('utf-8')).hexdigest()[:8]}"
            key = f"{folder}/{base}"
        self.names[key] = url
        return base

    def save(self, folder: str, name: str, snap: Snapshot, data: dict) -> None:
        if self.root is None:
            return
        target = self.root / folder
        target.mkdir(parents=True, exist_ok=True)
        (target / f"{name}.html").write_bytes(snap.contenuto)
        text = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        (target / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")


def _local_pages(folder: Path | None, moment: str, skip: Path | None, report: Report):
    pages: dict[str, Snapshot] = {}
    if folder is None:
        return pages
    for path in sorted(folder.rglob("*.htm*")):
        if skip is not None and path.resolve() == skip.resolve():
            continue
        try:
            snap = from_file(path, moment)
        except SnapshotError as error:
            report.avvisi.append(str(error))
            continue
        pages.setdefault(url_key(snap.url), snap)
    return pages


def collect(
    *,
    source_id: str,
    index: Snapshot,
    settings: CollectionSettings,
    fetcher: Fetcher,
    events_folder: Path | None,
    output: Path | None,
    originals: int,
    moment: str,
) -> Report:
    rules = settings.fonti.get(source_id)
    if rules is None:
        raise SettingsError(f"raccolta.toml: nessuna regola [fonti.{source_id}] con link_evento")
    phrases = settings.phrases_for(source_id)
    report = Report(source_id, index.url_finale)
    writer = _Writer(output)

    text, notes = index.decode()
    report.avvisi.extend(notes)
    index_page = parse_page(text, phrases)
    base = index_page.canonico or index.url_finale
    links: list[EventLink] = event_links(index_page, base, rules.link_evento)
    report.link_evento = len(links)
    report.avvisi.extend(index_page.avvisi)
    for item in index_page.esclusioni:
        report.esclusioni[item.frase] = (item.blocchi, item.link)

    index_data = _page_dict("indice", index, index_page)
    index_data["link_evento"] = [
        {"url": link.url, "titolo": link.titolo, "contesto": list(link.contesto)} for link in links
    ]
    index_file = Path(index.file_origine) if index.file_origine else None
    writer.save("indice", writer.name("indice", index.url, _slug(index.url)), index, index_data)

    local = _local_pages(events_folder, moment, index_file, report)
    local.pop(url_key(index.url), None)
    saved_originals: dict[str, str] = {}

    for link in links:
        key = url_key(link.url)
        if key in local:
            snap = local[key]
        elif is_manual_only(settings, link.url):
            report.da_salvare.append(link.url)
            continue
        else:
            result = fetcher.get(link.url)
            if result.snapshot is None:
                report.rifiutati.append(f"{link.url}: {result.esito}: {result.motivo}")
                continue
            snap = result.snapshot

        page_text, notes = snap.decode()
        page = parse_page(page_text, phrases)
        for item in page.esclusioni:
            blocks, lost = report.esclusioni.get(item.frase, (0, 0))
            report.esclusioni[item.frase] = (blocks + item.blocchi, lost + item.link)
        report.avvisi.extend(f"{link.url}: {note}" for note in [*notes, *page.avvisi])
        candidates: list[Candidate] = original_candidates(page, snap.url_finale, settings)
        name = writer.name("eventi", snap.url, _slug(snap.url))
        data = _page_dict("evento", snap, page)
        data["candidati_originale"] = [
            {"url": c.url, "testo": c.testo, "punteggio": c.punteggio, "motivi": list(c.motivi)}
            for c in candidates
        ]
        data["originale"] = []
        report.salvate.append(f"{link.url} ({snap.provenienza})")

        if not candidates:
            report.senza_candidati.append(link.url)
        attempts = 0
        for cand in candidates:
            if attempts >= originals:
                break
            ckey = url_key(cand.url)
            if ckey in saved_originals:
                data["originale"].append({"url": cand.url, "esito": "gia_salvata"})
                attempts += 1
                continue
            if ckey in local:
                original = local[ckey]
            elif is_manual_only(settings, cand.url):
                report.rifiutati.append(f"{cand.url}: solo_manuale: copia manuale necessaria")
                data["originale"].append({"url": cand.url, "esito": "solo_manuale"})
                continue
            else:
                attempts += 1
                result = fetcher.get(cand.url)
                if result.snapshot is None:
                    report.rifiutati.append(f"{cand.url}: {result.esito}: {result.motivo}")
                    data["originale"].append(
                        {"url": cand.url, "esito": result.esito, "motivo": result.motivo}
                    )
                    continue
                original = result.snapshot
            original_text, original_notes = original.decode()
            original_page = parse_page(original_text, phrases)
            oname = writer.name(
                "originali",
                original.url,
                f"{host_of(original.url)}-{original.sha256[:8]}",
            )
            writer.save(
                "originali",
                oname,
                original,
                _page_dict("originale", original, original_page),
            )
            saved_originals[url_key(original.url)] = oname
            saved_originals[ckey] = oname
            data["originale"].append(
                {"url": cand.url, "esito": OK, "file": f"originali/{oname}.html"}
            )
            report.originali.append(f"{cand.url} (da {link.url})")
            report.avvisi.extend(f"{cand.url}: {note}" for note in original_page.avvisi)
            report.avvisi.extend(f"{cand.url}: {note}" for note in original_notes)
            if ckey in local:
                attempts += 1

        writer.save("eventi", name, snap, data)

    report.richieste = list(fetcher.requests)
    if output is not None:
        output.mkdir(parents=True, exist_ok=True)
        (output / "rapporto.md").write_text(report.markdown(), encoding="utf-8", newline="\n")
    return report
