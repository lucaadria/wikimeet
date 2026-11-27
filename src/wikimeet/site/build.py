"""Generatore del sito statico."""

from __future__ import annotations

import datetime as dt
import itertools
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from ..archive.models import Event
from ..archive.selection import PublishedItem, published_items
from ..archive.sources import is_publishable, source_by_id
from ..archive.store import Archive
from .config import SiteConfig, SiteError

TEMPLATES = Path(__file__).parent / "templates"
STYLE = Path(__file__).parent / "style.css"

WEEKDAYS = [
    "lunedì",
    "martedì",
    "mercoledì",
    "giovedì",
    "venerdì",
    "sabato",
    "domenica",
]
MONTHS = [
    "gennaio",
    "febbraio",
    "marzo",
    "aprile",
    "maggio",
    "giugno",
    "luglio",
    "agosto",
    "settembre",
    "ottobre",
    "novembre",
    "dicembre",
]


@dataclass(frozen=True)
class Voce:
    titolo: str
    url: str
    data: str
    ora_inizio: str = ""
    ora_fine: str = ""
    ora_testo: str = ""
    periodo_testo: str = ""
    luogo: str = ""
    categoria: str = ""
    nota: str = ""
    stato: str = ""
    nota_stato: str = ""
    fonte_via: str = ""


@dataclass(frozen=True)
class Giorno:
    data: str
    titolo: str
    voci: list[Voce]


@dataclass(frozen=True)
class Tipo:
    id: str
    etichetta: str


def format_day(value: str) -> str:
    date = dt.date.fromisoformat(value)
    return f"{WEEKDAYS[date.weekday()].capitalize()} {date.day} {MONTHS[date.month - 1]}"


def format_date(value: str) -> str:
    date = dt.date.fromisoformat(value)
    return f"{date.day} {MONTHS[date.month - 1]} {date.year}"


def format_period(dal: str, al: str) -> str:
    start = dt.date.fromisoformat(dal)
    end = dt.date.fromisoformat(al)
    left = f"{start.day} {MONTHS[start.month - 1]}"
    right = f"{end.day} {MONTHS[end.month - 1]}"
    if start.year != end.year:
        left += f" {start.year}"
        right += f" {end.year}"
    return f"dal {left} al {right}"


def _place_text(event: Event) -> str:
    if event.luogo is None:
        return ""
    parts: list[str] = []
    if event.luogo.nome is not None:
        parts.append(event.luogo.nome)
    zone = event.luogo.zona if event.luogo.zona is not None else event.luogo.comune
    if zone is not None:
        parts.append(zone)
    return ", ".join(parts)


def _status_text(status: str) -> str:
    if status == "annullato":
        return "Annullato"
    if status == "rinviato":
        return "Rinviato"
    return ""


def _voce(
    item: PublishedItem,
    categorie: dict[str, str],
    fonti: dict[str, str],
) -> Voce:
    event = item.event
    fonte_via = (
        fonti.get(event.fonte.id, event.fonte.id) if event.fonte.tipo_url == "aggregatore" else ""
    )
    categoria = categorie.get(event.categoria, "") if event.categoria is not None else ""
    comune = dict(
        titolo=event.titolo,
        url=event.fonte.url,
        data=item.data,
        luogo=_place_text(event),
        categoria=categoria,
        nota=event.nota or "",
        fonte_via=fonte_via,
    )

    if item.occurrence is not None:
        occurrence = item.occurrence
        if occurrence.tutto_il_giorno is True:
            ora_testo = "Tutto il giorno"
            ora_inizio = ""
            ora_fine = ""
        elif occurrence.ora_inizio is None:
            ora_testo = "Orario non indicato"
            ora_inizio = ""
            ora_fine = ""
        else:
            ora_testo = ""
            ora_inizio = occurrence.ora_inizio
            ora_fine = occurrence.ora_fine or ""
        return Voce(
            **comune,
            ora_inizio=ora_inizio,
            ora_fine=ora_fine,
            ora_testo=ora_testo,
            stato=_status_text(occurrence.stato),
            nota_stato=occurrence.nota_stato or "",
        )

    period = item.period
    return Voce(
        **comune,
        periodo_testo=format_period(period.dal, period.al),
        stato=_status_text(period.stato),
        nota_stato=period.nota_stato or "",
    )


def _group_days(voci: list[Voce], oggi: dt.date) -> list[Giorno]:
    days: list[Giorno] = []
    for data, group in itertools.groupby(voci, key=lambda item: item.data):
        title = format_day(data)
        if data == oggi.isoformat():
            title = f"Oggi · {title}"
        days.append(Giorno(data=data, titolo=title, voci=list(group)))
    return days


def last_revision(archive: Archive, oggi: dt.date) -> str:
    values: list[str] = []
    for loaded in archive.events:
        if loaded.event is None:
            continue
        values.append(loaded.event.fonte.controllato_il)
        if loaded.event.revisione.il is not None:
            values.append(loaded.event.revisione.il)
    for loaded in archive.sources:
        if loaded.source is not None:
            values.append(loaded.source.ultimo_controllo)
    return max(values) if values else oggi.isoformat()


def revision_warning(revision: str, oggi: dt.date, config: SiteConfig) -> str:
    days = (oggi - dt.date.fromisoformat(revision)).days
    if days > config.giorni_avviso_revisione:
        return (
            f"La bacheca non viene rivista da {days} giorni. Verifica sempre sulla fonte ufficiale."
        )
    return ""


def _json_entry(item: PublishedItem, fonti: dict[str, str]) -> dict[str, Any]:
    event = item.event
    entry: dict[str, Any] = {
        "id": event.id,
        "titolo": event.titolo,
        "tipo": event.tipo,
        "fonte": {
            "id": event.fonte.id,
            "nome": fonti.get(event.fonte.id, event.fonte.id),
            "url": event.fonte.url,
            "tipo_url": event.fonte.tipo_url,
            "controllato_il": event.fonte.controllato_il,
        },
    }
    for name in ("categoria", "organizzatore", "rassegna", "nota"):
        value = getattr(event, name)
        if value is not None:
            entry[name] = value
    if event.luogo is not None:
        place = {
            name: value
            for name in ("nome", "indirizzo", "comune", "zona")
            if (value := getattr(event.luogo, name)) is not None
        }
        if place:
            entry["luogo"] = place
    if item.occurrence is not None:
        occurrence = item.occurrence
        entry["data"] = occurrence.data
        entry["stato"] = occurrence.stato
        for name in ("ora_inizio", "ora_fine"):
            value = getattr(occurrence, name)
            if value is not None:
                entry[name] = value
        if occurrence.tutto_il_giorno is not None:
            entry["tutto_il_giorno"] = occurrence.tutto_il_giorno
        if occurrence.nota_stato is not None:
            entry["nota_stato"] = occurrence.nota_stato
    elif item.period is not None:
        period = item.period
        entry["periodo"] = {"dal": period.dal, "al": period.al, "stato": period.stato}
        if period.nota_stato is not None:
            entry["periodo"]["nota_stato"] = period.nota_stato
    return entry


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def build_site(
    archive: Archive,
    config: SiteConfig,
    oggi: dt.date,
    output: Path,
    contenuti_dir: Path,
) -> list[Path]:
    """Costruisce il sito in ``output`` e restituisce i file scritti."""
    environment = Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    style = Markup(STYLE.read_text(encoding="utf-8"))
    sources = source_by_id(archive)
    fonti_nomi = {identifier: source.nome for identifier, source in sources.items()}
    categorie = {category.id: category.etichetta for category in archive.categories}

    items = published_items(archive, oggi)
    presenti = {item.event.categoria for item in items if item.event.categoria is not None}
    tipi = [
        Tipo(id=category.id, etichetta=category.etichetta)
        for category in archive.categories
        if category.id in presenti
    ]
    occurrence_items = [item for item in items if item.occurrence is not None]
    period_items = [item for item in items if item.period is not None]
    occurrence_voci = [_voce(item, categorie, fonti_nomi) for item in occurrence_items]
    period_voci = [_voce(item, categorie, fonti_nomi) for item in period_items]

    revision = last_revision(archive, oggi)
    warning = revision_warning(revision, oggi, config)
    # Frammento facoltativo in fondo a ogni pagina (per esempio la licenza).
    footer_fragment = contenuti_dir / "piede.html"
    footer = (
        Markup(footer_fragment.read_text(encoding="utf-8")) if footer_fragment.is_file() else ""
    )
    common = {
        "config": config,
        "style": style,
        "build_date": oggi.isoformat(),
        "revision_date": revision,
        "revision_human": format_date(revision),
        "piede": footer,
        "tipi": tipi,
    }
    pages_with_events = bool(items)
    list_warning = warning if pages_with_events else ""

    limit = oggi + dt.timedelta(days=config.giorni_in_home)
    home_voci = [
        voce for voce in occurrence_voci if oggi.isoformat() <= voce.data < limit.isoformat()
    ]
    home_days = _group_days(home_voci, oggi)
    all_days = _group_days(occurrence_voci, oggi)

    home_dates = {day.data for day in home_days}
    today = oggi.isoformat()
    tomorrow = (oggi + dt.timedelta(days=1)).isoformat()
    fallback = "./tutti/"

    def anchor(date: str) -> str:
        return f"#giorno-{date}" if date in home_dates else fallback

    week_anchor = fallback
    for offset in range(6, -1, -1):
        candidate = (oggi + dt.timedelta(days=offset)).isoformat()
        if candidate in home_dates:
            week_anchor = f"#giorno-{candidate}"
            break

    written: list[Path] = []

    def render(template_name: str, destination: Path, **context: Any) -> None:
        text = environment.get_template(template_name).render(**context)
        _write(destination, text)
        written.append(destination)

    render(
        "home.html",
        output / "index.html",
        **common,
        root=".",
        page_title=config.citta,
        heading=config.citta,
        warning=list_warning,
        giorni=home_days,
        periodi=period_voci,
        corrente="",
        oggi_anchor=anchor(today),
        domani_anchor=anchor(tomorrow),
        settimana_anchor=week_anchor,
        oggi_ha_eventi=today in home_dates,
    )
    render(
        "tutti.html",
        output / "tutti" / "index.html",
        **common,
        root="..",
        page_title="Tutti gli eventi",
        heading="Tutti gli eventi",
        warning=list_warning,
        giorni=all_days,
        periodi=period_voci,
        corrente="tutti",
    )

    for tipo in tipi:
        tipo_items = [item for item in items if item.event.categoria == tipo.id]
        tipo_occurrences = [item for item in tipo_items if item.occurrence is not None]
        tipo_periods = [item for item in tipo_items if item.period is not None]
        tipo_voci = [_voce(item, categorie, fonti_nomi) for item in tipo_occurrences]
        render(
            "tutti.html",
            output / "tipi" / tipo.id / "index.html",
            **common,
            root="../..",
            page_title=tipo.etichetta,
            heading=tipo.etichetta,
            warning=list_warning,
            giorni=_group_days(tipo_voci, oggi),
            periodi=[_voce(item, categorie, fonti_nomi) for item in tipo_periods],
            corrente=tipo.id,
        )

    public_sources = sorted(
        (source for source in sources.values() if is_publishable(source)),
        key=lambda source: source.id,
    )
    render(
        "fonti.html",
        output / "fonti" / "index.html",
        **common,
        root="..",
        page_title="Fonti",
        heading="Fonti",
        warning="",
        fonti=[
            {
                "nome": source.nome,
                "url": source.url,
                "curatore": source.curatore,
                "controllo_iso": source.ultimo_controllo,
                "controllo_testo": format_date(source.ultimo_controllo),
            }
            for source in public_sources
        ],
    )

    for slug, title in (("regole", "Regole"), ("chi-siamo", "Chi siamo")):
        fragment = contenuti_dir / f"{slug}.html"
        if not fragment.is_file():
            raise SiteError(f"contenuto mancante: {fragment}")
        render(
            "pagina.html",
            output / slug / "index.html",
            **common,
            root="..",
            page_title=title,
            heading=title,
            warning="",
            contenuto=Markup(fragment.read_text(encoding="utf-8")),
            mostra_contatto=slug == "chi-siamo",
        )

    render(
        "404.html",
        output / "404.html",
        **common,
        root=config.url_base.rstrip("/"),
        page_title="Pagina non trovata",
        heading="Pagina non trovata",
        warning="",
    )

    _write(output / "robots.txt", "User-agent: *\nAllow: /\n")
    written.append(output / "robots.txt")

    payload: dict[str, Any] = {"revisione": revision}
    if config.licenza_dati is not None:
        payload["licenza"] = config.licenza_dati
    payload["voci"] = [_json_entry(item, fonti_nomi) for item in items]
    _write(
        output / "eventi.json",
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
    )
    written.append(output / "eventi.json")

    return written
