"""Comando ``wm``."""

from __future__ import annotations

import argparse
import datetime as dt
import functools
import json
import random
import subprocess
import sys
import tempfile
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from .archive.checks import validate_archive
from .archive.editing import (
    EditingError,
    add_occurrence,
    approve,
    cancel,
    deadlines,
    find_duplicates,
    find_equivalent_event,
    find_loaded_event,
    first_date,
    make_event,
    mark_source_checked,
    postpone,
    retire,
    set_time,
    source_for_event,
    validate_replacement,
)
from .archive.models import SOURCE_ID_PATTERN, Source, normalize_date, normalize_time
from .archive.sources import (
    days_since_control,
    due_for_control,
    is_publishable,
    source_by_id,
)
from .archive.store import (
    Diagnostic,
    event_to_toml,
    load_archive,
    load_source,
    new_id,
    write_event,
    write_source,
)
from .ingest.cinema_rex import parse_cinema_rex
from .ingest.collect import collect
from .ingest.draft import (
    DraftError,
    build_draft,
    build_original_draft,
    draft_title,
    original_title,
    select_original,
    standard_note,
)
from .ingest.errors import IngestError
from .ingest.fetch import Fetcher
from .ingest.fonti import parse_source, title_problem_for
from .ingest.json_collect import JsonReport, save_json_source
from .ingest.settings import load_settings
from .ingest.snapshot import find_saved_event, from_file, load_saved_record
from .site.build import build_site
from .site.config import SiteError, load_config
from .site.verify import verify_site

DEFAULT_ARCHIVE = Path("archivio")
PROJECT_TIMEZONE = "Europe/Rome"


def _day(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("data non valida: attesa la forma AAAA-MM-GG") from error


def _today() -> dt.date:
    """La data di oggi nel fuso del progetto, non nel fuso della macchina."""
    return dt.datetime.now(ZoneInfo(PROJECT_TIMEZONE)).date()


def _source_id(value: str) -> str:
    if not SOURCE_ID_PATTERN.fullmatch(value):
        raise argparse.ArgumentTypeError("id della fonte non conforme a F seguito da due cifre")
    return value


def _date(value: str) -> str:
    try:
        return normalize_date(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def _time(value: str) -> str:
    try:
        return normalize_time(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    every_row = [headers, *rows]
    widths = [max(len(str(row[index])) for row in every_row) for index in range(len(headers))]
    for row in every_row:
        print("  ".join(str(cell).ljust(width) for cell, width in zip(row, widths)).rstrip())


def _print_diagnostics(diagnostics: list[Diagnostic]) -> tuple[int, int]:
    errors = 0
    warnings = 0
    for diagnostic in diagnostics:
        field = f"{diagnostic.field}: " if diagnostic.field else ""
        if diagnostic.severity == "errore":
            errors += 1
            print(f"{diagnostic.path}: {field}{diagnostic.message}")
        else:
            warnings += 1
            print(f"{diagnostic.path}: {field}avviso: {diagnostic.message}")
    return errors, warnings


def _validate(archive_path: Path, today: dt.date, rigorous: bool) -> int:
    archive = load_archive(archive_path)
    diagnostics = validate_archive(archive, today)
    errors, warnings = _print_diagnostics(diagnostics)
    print(f"{errors} errori, {warnings} avvisi")
    if errors or (rigorous and warnings):
        return 1
    return 0


def _valida(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    return _validate(args.archivio, today, args.rigoroso)


def _source_load_diagnostics(archive, archive_path: Path) -> list[Diagnostic]:
    sources_dir = archive_path / "fonti"
    return [
        item
        for item in archive.diagnostics
        if item.path == sources_dir or sources_dir in item.path.parents
    ]


def _print_sources_table(sources: list[Source], today: dt.date) -> None:
    rows = [
        [
            source.id,
            source.nome,
            source.priorita,
            source.pubblicazione.regola,
            source.pubblicazione.adesione,
            source.ultimo_controllo,
            str(days_since_control(source.ultimo_controllo, today)),
        ]
        for source in sources
    ]
    _print_table(
        ["id", "nome", "priorità", "regola", "adesione", "ultimo controllo", "giorni"],
        rows,
    )


def _fonti(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    if not archive.sources_ok:
        _print_diagnostics(_source_load_diagnostics(archive, args.archivio))
        return 1
    sources = sorted(source_by_id(archive).values(), key=lambda source: source.id)
    if args.da_controllare:
        sources = due_for_control(sources, today, args.giorni)
    _print_sources_table(sources, today)
    if args.da_controllare and sources:
        return 1
    return 0


def _fonte_controllata(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    path = args.archivio / "fonti" / f"{args.fonte}.toml"
    if not path.is_file():
        print(f"{path}: fonte non trovata")
        return 1
    try:
        source = load_source(path)
    except (OSError, ValueError) as error:
        print(f"{path}: {error}")
        return 1
    source.ultimo_controllo = today.isoformat()
    write_source(path, source)
    print(f"{args.fonte}: ultimo controllo aggiornato al {source.ultimo_controllo}")
    return 0


def _ask(value: str | None, label: str) -> str:
    if value is not None:
        return value
    if not sys.stdin.isatty():
        raise EditingError(f"manca {label}")
    entered = input(f"{label}: ").strip()
    if not entered:
        raise EditingError(f"manca {label}")
    return entered


def _save_event(archive, path, event, today: dt.date) -> int:
    diagnostics = validate_replacement(archive, path, event, today)
    if diagnostics:
        _print_diagnostics(diagnostics)
        return 1
    write_event(path, event)
    return 0


def _new_identifier(archive, title: str) -> str:
    existing = {loaded.event.id for loaded in archive.events if loaded.event is not None}
    identifier = new_id(title, random.Random())
    while identifier in existing:
        identifier = new_id(title, random.Random())
    return identifier


def _nuovo(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    fonte = _ask(args.fonte, "--fonte")
    titolo = _ask(args.titolo, "--titolo")
    url = _ask(args.url, "--url")

    if args.data is None and args.dal is None:
        if not sys.stdin.isatty():
            raise EditingError("serve --data oppure --dal/--al")
        args.data = _ask(None, "data (AAAA-MM-GG)")
    if args.data is not None and (args.dal is not None or args.al is not None):
        raise EditingError("--data non si usa insieme a --dal/--al")
    if (args.dal is None) != (args.al is None):
        raise EditingError("--dal e --al vanno indicati insieme")
    if args.fine is not None and args.ora is None:
        raise EditingError("--fine richiede --ora")
    if args.dal is not None and (args.ora is not None or args.fine is not None):
        raise EditingError("--ora e --fine non si usano con un periodo")

    existing = find_equivalent_event(
        archive,
        fonte_id=fonte,
        url=url,
        titolo=titolo,
        data=args.data,
        ora=args.ora,
        fine=args.fine,
        dal=args.dal,
        al=args.al,
    )
    if existing is not None:
        print(existing.path)
        return 0

    identifier = _new_identifier(archive, titolo)
    luogo = {
        name: value
        for name, value in (
            ("nome", args.luogo),
            ("comune", args.comune),
            ("zona", args.zona),
        )
        if value is not None
    }
    occorrenze = None
    periodo = None
    if args.data is not None:
        occurrence: dict[str, str] = {
            "id": "o1",
            "data": args.data,
            "stato": "confermato",
        }
        if args.ora is not None:
            occurrence["ora_inizio"] = args.ora
        if args.fine is not None:
            occurrence["ora_fine"] = args.fine
        occorrenze = [occurrence]
    else:
        periodo = {"dal": args.dal, "al": args.al, "stato": "confermato"}

    event = make_event(
        identifier=identifier,
        titolo=titolo,
        fonte_id=fonte,
        url=url,
        tipo_url=args.tipo_url,
        controllato_il=today.isoformat(),
        categoria=args.categoria,
        nota=args.nota,
        luogo=luogo or None,
        occorrenze=occorrenze,
        periodo=periodo,
    )
    path = args.archivio / "eventi" / str(today.year) / f"{identifier}.toml"
    code = _save_event(archive, path, event, today)
    if code != 0:
        return code
    print(path)
    return 0


def _aggiungi_data(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    loaded = find_loaded_event(archive, args.id)
    result = add_occurrence(loaded.event, args.data, args.ora, args.fine)
    code = _save_event(archive, loaded.path, result.event, today)
    if code != 0:
        return code
    print("; ".join(result.notes))
    return 0


def _bozze(args: argparse.Namespace) -> int:
    archive = load_archive(args.archivio)
    rows: list[list[str]] = []
    for loaded in archive.events:
        event = loaded.event
        if event is None or event.revisione.stato != "bozza":
            continue
        rows.append([event.id, event.titolo, first_date(event) or "—", event.fonte.id])
    if not rows:
        print("nessuna bozza")
        return 0
    rows.sort(key=lambda row: (row[2], row[1], row[0]))
    _print_table(["id", "titolo", "prima data", "fonte"], rows)
    return 0


def _place_text(event) -> str:
    if event.luogo is None:
        return "luogo non indicato"
    text = ", ".join(value for value in (event.luogo.nome, event.luogo.comune) if value is not None)
    return text or "luogo non indicato"


def _board_line(event, occurrence) -> str:
    ora = occurrence.ora_inizio or "ora non indicata"
    if occurrence.ora_fine is not None:
        ora += f"–{occurrence.ora_fine}"
    return (
        f"{occurrence.data}  {ora}  {event.titolo}  "
        f"[{_place_text(event)}]  {event.fonte.id}  [{occurrence.stato}]"
    )


def _period_line(event) -> str:
    period = event.periodo
    return (
        f"dal {period.dal} al {period.al}  periodo  {event.titolo}  "
        f"[{_place_text(event)}]  {event.fonte.id}  [{period.stato}]"
    )


def _mostra(args: argparse.Namespace) -> int:
    archive = load_archive(args.archivio)
    loaded = find_loaded_event(archive, args.id)
    event = loaded.event

    if event.occorrenze:
        for occurrence in event.occorrenze:
            print(_board_line(event, occurrence))
    if event.periodo is not None:
        print(_period_line(event))
    print()
    print(f"file: {loaded.path}")
    print(f"id: {event.id}")
    print(f"tipo: {event.tipo}")
    print(f"titolo: {event.titolo}")
    for name in ("categoria", "organizzatore", "rassegna", "nota", "nota_interna"):
        value = getattr(event, name)
        if value is not None:
            print(f"{name}: {value}")
    if event.luogo is not None:
        print("luogo:")
        for name in ("nome", "indirizzo", "comune", "zona"):
            value = getattr(event.luogo, name)
            if value is not None:
                print(f"  {name}: {value}")
    fonte = event.fonte
    print(
        f"fonte: {fonte.id} · {fonte.url} ({fonte.tipo_url}, controllato il {fonte.controllato_il})"
    )
    revisione = event.revisione
    detail = f"revisione: {revisione.stato}"
    if revisione.da is not None:
        detail += f" da {revisione.da}"
    if revisione.il is not None:
        detail += f" il {revisione.il}"
    if revisione.motivo is not None:
        detail += f" — {revisione.motivo}"
    print(detail)
    if event.occorrenze:
        print("occorrenze:")
        for occurrence in event.occorrenze:
            line = f"  {occurrence.id}  {occurrence.data}  {occurrence.ora_inizio or '—'}"
            if occurrence.ora_fine is not None:
                line += f"–{occurrence.ora_fine}"
            line += f"  {occurrence.stato}"
            if occurrence.nota_stato is not None:
                line += f"  ({occurrence.nota_stato})"
            print(line)
    if event.periodo is not None:
        line = f"periodo: dal {event.periodo.dal} al {event.periodo.al}  {event.periodo.stato}"
        if event.periodo.nota_stato is not None:
            line += f"  ({event.periodo.nota_stato})"
        print(line)
    return 0


def _approva(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    loaded = find_loaded_event(archive, args.id)
    event = loaded.event
    source = source_for_event(archive, event)
    if source is None:
        print(f"{loaded.path}: fonte: {event.fonte.id} non presente in archivio/fonti")
        return 1
    if not is_publishable(source):
        print(
            f"{loaded.path}: fonte: {source.id} non pubblicabile "
            f"(regola «{source.pubblicazione.regola}», "
            f"adesione «{source.pubblicazione.adesione}»)"
        )
        return 1
    if event.revisione.stato == "approvato":
        print("evento già approvato")
        return 0

    events = [item.event for item in archive.events if item.event is not None]
    pairs = [
        pair for pair in find_duplicates(events) if event.id in (pair.first.id, pair.second.id)
    ]
    if pairs and not args.conferma:
        for pair in pairs:
            other = pair.second if pair.first.id == event.id else pair.first
            print(f"possibile duplicato con {other.id} «{other.titolo}»: {', '.join(pair.reasons)}")
        print("usa --conferma per approvare comunque")
        return 1

    result = approve(event, args.da, today.isoformat())
    code = _save_event(archive, loaded.path, result.event, today)
    if code != 0:
        return code
    print("; ".join(result.notes))
    return 0


def _orario(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    loaded = find_loaded_event(archive, args.id)
    if args.senza_ora and (args.ora is not None or args.fine is not None):
        raise EditingError("--senza-ora non si usa con --ora o --fine")
    if not args.senza_ora and args.ora is None:
        raise EditingError("serve --ora oppure --senza-ora")
    if args.fine is not None and args.ora is None:
        raise EditingError("--fine richiede --ora")
    result = set_time(loaded.event, args.occorrenza, args.ora, args.fine, args.senza_ora)
    code = _save_event(archive, loaded.path, result.event, today)
    if code != 0:
        return code
    print("; ".join(result.notes))
    return 0


def _annulla(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    loaded = find_loaded_event(archive, args.id)
    result = cancel(loaded.event, args.occorrenza, args.nota)
    code = _save_event(archive, loaded.path, result.event, today)
    if code != 0:
        return code
    print("; ".join(result.notes))
    return 0


def _rinvia(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    loaded = find_loaded_event(archive, args.id)
    result = postpone(
        loaded.event,
        args.occorrenza,
        args.al,
        args.ora,
        args.nota,
    )
    code = _save_event(archive, loaded.path, result.event, today)
    if code != 0:
        return code
    print("; ".join(result.notes))
    return 0


def _ritira(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    loaded = find_loaded_event(archive, args.id)
    result = retire(loaded.event, args.da, args.motivo, today.isoformat())
    code = _save_event(archive, loaded.path, result.event, today)
    if code != 0:
        return code
    print("; ".join(result.notes))
    return 0


def _controllato(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    loaded = find_loaded_event(archive, args.id)
    result = mark_source_checked(loaded.event, today.isoformat())
    code = _save_event(archive, loaded.path, result.event, today)
    if code != 0:
        return code
    print("; ".join(result.notes))
    return 0


def _duplicati(args: argparse.Namespace) -> int:
    archive = load_archive(args.archivio)
    events = [item.event for item in archive.events if item.event is not None]
    if args.id is not None:
        find_loaded_event(archive, args.id)
    pairs = find_duplicates(events)
    if args.id is not None:
        pairs = [pair for pair in pairs if args.id in (pair.first.id, pair.second.id)]
    if not pairs:
        print("nessun duplicato sospetto")
        return 0
    for pair in pairs:
        print(
            f"{pair.first.id} «{pair.first.titolo}» / "
            f"{pair.second.id} «{pair.second.titolo}»: {', '.join(pair.reasons)}"
        )
    return 0


def _scadenze(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    events = [item.event for item in archive.events if item.event is not None]
    items = deadlines(events, today, args.entro, args.piu_vecchi_di)
    if not items:
        print("nessuna scadenza")
        return 0
    rows = [
        [
            item.event.id,
            item.event.titolo,
            item.data,
            item.event.fonte.id,
            str(item.giorni_dal_controllo),
        ]
        for item in items
    ]
    _print_table(["id", "titolo", "data", "fonte", "giorni dal controllo"], rows)
    return 0


def _today_for(config) -> dt.date:
    return dt.datetime.now(ZoneInfo(config.fuso)).date()


def _build_to(archive, config, today, output: Path, config_path: Path) -> list[Path]:
    return build_site(
        archive,
        config,
        today,
        output,
        config_path.parent / "contenuti",
    )


def _costruisci(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    today = args.oggi or _today_for(config)
    archive = load_archive(args.archivio)
    diagnostics = validate_archive(archive, today)
    errors = [item for item in diagnostics if item.severity == "errore"]
    if errors:
        _print_diagnostics(errors)
        return 1
    written = _build_to(archive, config, today, args.uscita, args.config)
    print(f"sito costruito in {args.uscita} ({len(written)} file)")
    return 0


def _verifica_sito(args: argparse.Namespace) -> int:
    messages = verify_site(args.cartella)
    if messages:
        for message in messages:
            print(message)
        return 1
    print("sito valido")
    return 0


def _anteprima(args: argparse.Namespace) -> int:
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(args.uscita))
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.porta), handler)
    except OSError as error:
        print(f"wm: impossibile aprire la porta {args.porta}: {error}")
        return 1
    print(f"Anteprima su http://127.0.0.1:{args.porta}/ — Ctrl+C per fermare")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def _console_safe(text: str) -> str:
    encoding = sys.stdout.encoding or "utf-8"
    return text.encode(encoding, errors="replace").decode(encoding)


def _print_candidates(candidates) -> None:
    if not candidates:
        print("nessun candidato")
        return
    for card in candidates:
        print(_console_safe(f"- {card.titolo}"))
        print(_console_safe(f"  url: {card.evento_url}"))
        if card.luogo:
            detail = ", ".join(f"{name}={value}" for name, value in card.luogo.items())
            print(_console_safe(f"  luogo: {detail}"))
        for occurrence in card.occorrenze:
            time = occurrence.get("ora_inizio", "")
            print(_console_safe(f"  {occurrence['data']} {time}".rstrip()))


def _raccogli_json(args: argparse.Namespace) -> int:
    if args.fonte is not None or args.file is not None or args.url is not None:
        print("wm: --json non si usa insieme a fonte, --file o --url")
        return 1
    config = load_config(Path("wikimeet.toml"))
    settings = load_settings(args.config)
    source = settings.json_fonti.get(args.json_source)
    if source is None:
        print(f"{args.config}: [json_fonti.{args.json_source}] assente")
        return 1
    today = args.oggi or _today_for(config)
    zone = ZoneInfo(config.fuso)

    def now() -> str:
        return dt.datetime.now(zone).isoformat(timespec="seconds")

    contact = config.email_contatto or config.url_segnalazioni
    fetcher = Fetcher(
        settings,
        f"WikiMeet/0.1 (+{config.url_base}; {contact})",
        now=now,
        sleep=time.sleep,
        monotonic=time.monotonic,
        max_pages=args.max_pagine,
    )
    result = fetcher.get(source.url, kind="json")
    if result.snapshot is None:
        print(f"wm: {source.url}: {result.esito}: {result.motivo}")
        return 1
    raw = result.snapshot.contenuto
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as error:
        print(f"wm: {source.url}: JSON non valido: {error}")
        return 1
    candidates = ()
    if args.json_source == "CinemaRex":
        parsed = parse_cinema_rex(data, today.isoformat())
        films, showings, candidates = parsed.films, parsed.showings, parsed.candidates
    else:
        films = len(data.get("titoli") or [])
        showings = sum(
            len(film.get("eventi") or [])
            for film in data.get("titoli") or []
            if isinstance(film, dict)
        )
    report = JsonReport(
        nome=args.json_source,
        url=source.url,
        url_finale=result.snapshot.url_finale,
        momento=result.snapshot.momento,
        stato_http=result.snapshot.stato_http,
        films=films,
        showings=showings,
    )
    if args.a_secco:
        print(_console_safe(report.markdown()))
        _print_candidates(candidates)
        print("a secco: nessun file scritto")
        return 0
    output = args.uscita / args.json_source / today.isoformat()
    save_json_source(output, raw, report)
    print(f"film: {films}")
    print(f"spettacoli: {showings}")
    print(f"candidati: {len(candidates)}")
    print(f"rapporto: {output / 'rapporto.md'}")
    return 0


def _raccogli(args: argparse.Namespace) -> int:
    if args.json_source is not None:
        return _raccogli_json(args)
    if args.fonte is None:
        print("wm: serve una fonte oppure --json NOME")
        return 1
    path = args.archivio / "fonti" / f"{args.fonte}.toml"
    if not path.is_file():
        print(f"{path}: fonte non trovata")
        return 1
    load_source(path)
    if (args.file is None) == (args.url is None):
        print("wm: serve --file oppure --url (uno solo)")
        return 1
    if args.pagine_evento is not None and not args.pagine_evento.is_dir():
        print(f"wm: {args.pagine_evento}: cartella non trovata")
        return 1

    config = load_config(Path("wikimeet.toml"))
    settings = load_settings(args.config)
    zone = ZoneInfo(config.fuso)

    def now() -> str:
        return dt.datetime.now(zone).isoformat(timespec="seconds")

    today = args.oggi or _today_for(config)
    contact = config.email_contatto or config.url_segnalazioni
    fetcher = Fetcher(
        settings,
        f"WikiMeet/0.1 (+{config.url_base}; {contact})",
        now=now,
        sleep=time.sleep,
        monotonic=time.monotonic,
        max_pages=args.max_pagine,
    )
    if args.file is not None:
        index = from_file(args.file, now(), args.url_pagina)
    else:
        result = fetcher.get(args.url)
        if result.snapshot is None:
            print(f"wm: {args.url}: {result.esito}: {result.motivo}")
            return 1
        index = result.snapshot

    output = None
    if not args.a_secco:
        output = args.uscita / args.fonte / today.isoformat()
    report = collect(
        source_id=args.fonte,
        index=index,
        settings=settings,
        fetcher=fetcher,
        events_folder=args.pagine_evento,
        output=output,
        originals=args.originali,
        moment=now(),
    )
    if output is None:
        print(_console_safe(report.markdown()))
        print("a secco: nessun file scritto (le richieste di rete elencate sono state fatte)")
    else:
        print(f"link alle pagine evento: {report.link_evento}")
        print(f"pagine salvate: {len(report.salvate)}")
        print(f"da salvare a mano: {len(report.da_salvare)}")
        print(f"originali visitate: {len(report.originali)}")
        print(f"rifiutate o non raggiunte: {len(report.rifiutati)}")
        print(f"richieste di rete: {len(report.richieste)}")
        print(f"rapporto: {output / 'rapporto.md'}")
    return 0


def _touches_day(event, day: dt.date) -> bool:
    target = day.isoformat()
    for occurrence in event.occorrenze or []:
        if occurrence.data == target:
            return True
    period = event.periodo
    if period is not None and period.dal <= target <= period.al:
        return True
    return False


def _print_draft_warnings(event, today: dt.date) -> None:
    if event.occorrenze and all(item.ora_inizio is None for item in event.occorrenze):
        print("orario assente: leggere la pagina salvata prima di approvare")
    if _touches_day(event, today):
        print("evento di oggi: potrebbe essere già concluso")


def _print_outcome_notes(outcome, event, today: dt.date) -> None:
    for warning in outcome.warnings:
        print(warning)
    if outcome.missing:
        print("campi mancanti: " + ", ".join(outcome.missing))
    _print_draft_warnings(event, today)


def _save_new_draft(archive, args, event, today: dt.date) -> int:
    existing = [item.event for item in archive.events if item.event is not None]
    pairs = [
        pair
        for pair in find_duplicates([*existing, event])
        if event.id in (pair.first.id, pair.second.id)
    ]
    if pairs:
        for pair in pairs:
            other = pair.second if pair.first.id == event.id else pair.first
            print(f"possibile duplicato con {other.id} «{other.titolo}»: {', '.join(pair.reasons)}")
        print("bozza non creata: risolvi il duplicato")
        return 1
    first = first_date(event)
    target = args.archivio / "eventi" / first[:4] / f"{event.id}.toml"
    if target.exists():
        print(f"{target}: file già presente, non sovrascritto")
        return 1
    code = _save_event(archive, target, event, today)
    if code != 0:
        return code
    print("bozza creata; nessuna approvazione")
    print(target)
    return 0


def _bozza_da_raccolta(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    source_path = args.archivio / "fonti" / f"{args.fonte}.toml"
    if not source_path.is_file():
        print(f"{source_path}: fonte non trovata")
        return 1
    source = load_source(source_path)
    path = find_saved_event(args.snapshot, args.fonte, args.slug, args.data)
    record = load_saved_record(path)

    nota = args.nota
    if nota is None and args.tipo_url == "aggregatore":
        nota = standard_note(source.nome)

    try:
        identifier = _new_identifier(archive, args.titolo or draft_title(record))
        event = build_draft(
            record,
            identifier=identifier,
            source_id=args.fonte,
            oggi=today.isoformat(),
            tipo_url=args.tipo_url,
            nota=nota,
            titolo=args.titolo,
        )
    except DraftError as error:
        print(f"wm: {path}: {error}")
        return 1

    if args.a_secco:
        print(_console_safe(event_to_toml(event)), end="")
        _print_draft_warnings(event, today)
        return 0

    _print_draft_warnings(event, today)
    return _save_new_draft(archive, args, event, today)


def _bozza_da_originale(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    source_path = args.archivio / "fonti" / f"{args.fonte}.toml"
    if not source_path.is_file():
        print(f"{source_path}: fonte non trovata")
        return 1
    load_source(source_path)
    event_path = find_saved_event(args.snapshot, args.fonte, args.slug, args.data)
    record = load_saved_record(event_path)

    try:
        chosen = select_original(record)
        relative = Path(str(chosen.get("file")))
        original_path = event_path.parents[1] / relative.with_suffix(".json")
        original = load_saved_record(original_path)
        identifier = _new_identifier(archive, args.titolo or original_title(original))
        outcome = build_original_draft(
            record,
            original,
            identifier=identifier,
            source_id=args.fonte,
            oggi=today.isoformat(),
            tipo_url=args.tipo_url,
            nota=args.nota,
            titolo=args.titolo,
        )
    except DraftError as error:
        print(f"wm: {event_path}: {error}")
        return 1

    event = outcome.event
    _print_outcome_notes(outcome, event, today)
    if args.a_secco:
        print(_console_safe(event_to_toml(event)), end="")
        return 0
    print(f"fonte: {event.fonte.url}")
    return _save_new_draft(archive, args, event, today)


def _snapshot_folder(root: Path, source_id: str, date: str | None) -> Path | None:
    base = root / source_id
    if date is not None:
        folder = base / date
        return folder if (folder / "eventi").is_dir() else None
    if not base.is_dir():
        return None
    folders = sorted(
        path for path in base.iterdir() if path.is_dir() and (path / "eventi").is_dir()
    )
    return folders[-1] if folders else None


def _bozza_da_fonte(args: argparse.Namespace) -> int:
    today = args.oggi or _today()
    archive = load_archive(args.archivio)
    source_path = args.archivio / "fonti" / f"{args.fonte}.toml"
    if not source_path.is_file():
        print(f"{source_path}: fonte non trovata")
        return 1
    load_source(source_path)
    folder = _snapshot_folder(args.snapshot, args.fonte, args.data)
    if folder is None:
        print(f"wm: nessuna raccolta salvata per {args.fonte} in {args.snapshot}")
        return 1
    paths = sorted((folder / "eventi").glob("*.json"))
    if args.limite is not None:
        paths = paths[: args.limite]
    if not paths:
        print(f"wm: nessuna pagina evento in {folder / 'eventi'}")
        return 1
    pages = [(path.stem, load_saved_record(path)) for path in paths]
    outcomes = parse_source(args.fonte, pages, today.isoformat())
    cards = [outcome for outcome in outcomes if outcome.card is not None]
    if args.titolo is not None and len(cards) != 1:
        print("wm: --titolo vale solo quando la fonte produce una sola bozza")
        return 1

    existing = [item.event for item in archive.events if item.event is not None]
    created: list[str] = []
    created_events = []
    refused: list[str] = []
    warning_lines: list[str] = []
    for outcome in outcomes:
        warning_lines.extend(f"{outcome.file}: {warning}" for warning in outcome.warnings)
        if outcome.card is None:
            refused.append(f"{outcome.file}: {'; '.join(outcome.reasons)}")
            continue
        card = outcome.card
        title = args.titolo if args.titolo is not None else card.titolo
        problem = title_problem_for(args.fonte, title)
        if problem is not None:
            refused.append(f"{outcome.file}: {problem}: «{title}»")
            continue
        identifier = _new_identifier(archive, title)
        event = make_event(
            identifier=identifier,
            titolo=title,
            fonte_id=args.fonte,
            url=card.url,
            tipo_url=card.tipo_url,
            controllato_il=today.isoformat(),
            nota=card.nota,
            luogo=card.luogo,
            occorrenze=list(card.occorrenze) if card.occorrenze else None,
            periodo=card.periodo,
        )
        pairs = [
            pair
            for pair in find_duplicates([*existing, *created_events, event])
            if event.id in (pair.first.id, pair.second.id)
        ]
        if pairs:
            for pair in pairs:
                other = pair.second if pair.first.id == event.id else pair.first
                refused.append(
                    f"{outcome.file}: possibile duplicato con {other.id} «{other.titolo}»: "
                    f"{', '.join(pair.reasons)}"
                )
            continue
        _print_draft_warnings(event, today)
        first = first_date(event)
        target = args.archivio / "eventi" / first[:4] / f"{event.id}.toml"
        if target.exists():
            refused.append(f"{outcome.file}: {target}: file già presente, non sovrascritto")
            continue
        if args.a_secco:
            print(_console_safe(event_to_toml(event)), end="")
            print()
            created.append(f"{event.id} (a secco)")
            created_events.append(event)
            continue
        code = _save_event(archive, target, event, today)
        if code != 0:
            refused.append(f"{outcome.file}: bozza non valida, non scritta")
            continue
        created.append(str(target))
        created_events.append(event)

    for line in warning_lines:
        print(_console_safe(f"avviso: {line}"))
    print(f"create: {len(created)}")
    for item in created:
        print(f"- {item}")
    print(f"rifiutate: {len(refused)}")
    for item in refused:
        print(f"- {item}")
    print(f"avvisi: {len(warning_lines)}")
    return 0 if created else 1


def _run(command: list[str]) -> int:
    print(f"+ {' '.join(command)}")
    return subprocess.run(command, check=False).returncode


def _verifica(args: argparse.Namespace) -> int:
    if not args.solo_contenuti:
        commands = [
            [sys.executable, "-m", "ruff", "check"],
            [sys.executable, "-m", "ruff", "format", "--check"],
            [sys.executable, "-m", "pytest"],
        ]
        for command in commands:
            code = _run(command)
            if code != 0:
                return code
    code = _validate(DEFAULT_ARCHIVE, _today(), rigorous=False)
    if code != 0 or args.solo_contenuti:
        return code

    config_path = Path("wikimeet.toml")
    config = load_config(config_path)
    today = _today_for(config)
    archive = load_archive(DEFAULT_ARCHIVE)
    with tempfile.TemporaryDirectory() as directory:
        _build_to(archive, config, today, Path(directory), config_path)
        messages = verify_site(Path(directory))
    if messages:
        for message in messages:
            print(message)
        return 1
    print("sito valido")
    return 0


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--archivio",
        type=Path,
        default=DEFAULT_ARCHIVE,
        help="cartella dell'archivio (predefinita: archivio)",
    )
    parser.add_argument(
        "--oggi",
        type=_day,
        default=None,
        help="data di riferimento in forma AAAA-MM-GG (predefinita: oggi)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wm",
        description="WikiMeet: archivio e bacheca degli eventi di Padova e provincia.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    valida = subparsers.add_parser("valida", help="valida l'archivio")
    valida.add_argument(
        "--archivio",
        type=Path,
        default=DEFAULT_ARCHIVE,
        help="cartella dell'archivio (predefinita: archivio)",
    )
    valida.add_argument(
        "--oggi",
        type=_day,
        default=None,
        help="data di riferimento in forma AAAA-MM-GG (predefinita: oggi)",
    )
    valida.add_argument(
        "--rigoroso",
        action="store_true",
        help="tratta gli avvisi come errori",
    )
    valida.set_defaults(func=_valida)

    fonti = subparsers.add_parser("fonti", help="elenca il registro delle fonti")
    _add_common(fonti)
    fonti.add_argument(
        "--da-controllare",
        action="store_true",
        help="mostra solo le fonti P1 non controllate da più giorni",
    )
    fonti.add_argument(
        "--giorni",
        type=int,
        default=4,
        help="giorni oltre i quali una fonte P1 è da controllare (predefinito: 4)",
    )
    fonti.set_defaults(func=_fonti)

    fonte_controllata = subparsers.add_parser(
        "fonte-controllata", help="registra il controllo di una fonte"
    )
    fonte_controllata.add_argument(
        "fonte",
        type=_source_id,
        help="id della fonte, nella forma F01",
    )
    fonte_controllata.add_argument(
        "--archivio",
        type=Path,
        default=DEFAULT_ARCHIVE,
        help="cartella dell'archivio (predefinita: archivio)",
    )
    fonte_controllata.add_argument(
        "--oggi",
        type=_day,
        default=None,
        help="data del controllo in forma AAAA-MM-GG (predefinita: oggi)",
    )
    fonte_controllata.set_defaults(func=_fonte_controllata)

    nuovo = subparsers.add_parser("nuovo", help="crea una bozza di evento")
    _add_common(nuovo)
    nuovo.add_argument("--fonte", type=_source_id, default=None, help="id della fonte")
    nuovo.add_argument("--titolo", default=None)
    nuovo.add_argument("--url", default=None, help="pagina dell'evento sulla fonte")
    nuovo.add_argument("--data", type=_date, default=None)
    nuovo.add_argument("--ora", type=_time, default=None)
    nuovo.add_argument("--fine", type=_time, default=None)
    nuovo.add_argument("--dal", type=_date, default=None)
    nuovo.add_argument("--al", type=_date, default=None)
    nuovo.add_argument("--luogo", default=None)
    nuovo.add_argument("--comune", default=None)
    nuovo.add_argument("--zona", default=None)
    nuovo.add_argument("--categoria", default=None)
    nuovo.add_argument("--nota", default=None)
    nuovo.add_argument(
        "--tipo-url",
        choices=["organizzatore", "sede", "aggregatore"],
        default="organizzatore",
    )
    nuovo.set_defaults(func=_nuovo)

    aggiungi_data = subparsers.add_parser(
        "aggiungi-data", help="aggiunge un'occorrenza a un evento"
    )
    aggiungi_data.add_argument("id")
    aggiungi_data.add_argument("--data", type=_date, required=True)
    aggiungi_data.add_argument("--ora", type=_time, default=None)
    aggiungi_data.add_argument("--fine", type=_time, default=None)
    _add_common(aggiungi_data)
    aggiungi_data.set_defaults(func=_aggiungi_data)

    bozze = subparsers.add_parser("bozze", help="elenca le bozze")
    _add_common(bozze)
    bozze.set_defaults(func=_bozze)

    mostra = subparsers.add_parser("mostra", help="mostra un evento")
    mostra.add_argument("id")
    _add_common(mostra)
    mostra.set_defaults(func=_mostra)

    approva = subparsers.add_parser("approva", help="approva una bozza")
    approva.add_argument("id")
    approva.add_argument("--da", required=True)
    approva.add_argument("--conferma", action="store_true")
    _add_common(approva)
    approva.set_defaults(func=_approva)

    orario = subparsers.add_parser("orario", help="corregge l'orario di un'occorrenza")
    orario.add_argument("id")
    orario.add_argument("--occorrenza", required=True)
    orario.add_argument("--ora", type=_time, default=None)
    orario.add_argument("--fine", type=_time, default=None)
    orario.add_argument("--senza-ora", action="store_true")
    _add_common(orario)
    orario.set_defaults(func=_orario)

    annulla = subparsers.add_parser("annulla", help="annulla un'occorrenza o un periodo")
    annulla.add_argument("id")
    annulla.add_argument("--occorrenza", default=None)
    annulla.add_argument("--nota", default=None)
    _add_common(annulla)
    annulla.set_defaults(func=_annulla)

    rinvia = subparsers.add_parser("rinvia", help="rinvia un'occorrenza")
    rinvia.add_argument("id")
    rinvia.add_argument("--occorrenza", required=True)
    rinvia.add_argument("--al", type=_date, default=None)
    rinvia.add_argument("--ora", type=_time, default=None)
    rinvia.add_argument("--nota", default=None)
    _add_common(rinvia)
    rinvia.set_defaults(func=_rinvia)

    ritira = subparsers.add_parser("ritira", help="ritira una scheda")
    ritira.add_argument("id")
    ritira.add_argument("--da", required=True)
    ritira.add_argument("--motivo", required=True)
    _add_common(ritira)
    ritira.set_defaults(func=_ritira)

    controllato = subparsers.add_parser(
        "controllato", help="registra il controllo della pagina di un evento"
    )
    controllato.add_argument("id")
    _add_common(controllato)
    controllato.set_defaults(func=_controllato)

    duplicati = subparsers.add_parser("duplicati", help="elenca le coppie sospette")
    duplicati.add_argument("id", nargs="?", default=None)
    _add_common(duplicati)
    duplicati.set_defaults(func=_duplicati)

    scadenze = subparsers.add_parser("scadenze", help="eventi da ricontrollare prima della data")
    scadenze.add_argument("--entro", type=int, default=3)
    scadenze.add_argument("--piu-vecchi-di", type=int, default=4)
    _add_common(scadenze)
    scadenze.set_defaults(func=_scadenze)

    costruisci = subparsers.add_parser("costruisci", help="costruisce il sito statico")
    costruisci.add_argument(
        "--oggi",
        type=_day,
        default=None,
        help="data di riferimento in forma AAAA-MM-GG (predefinita: oggi a Roma)",
    )
    costruisci.add_argument(
        "--uscita",
        type=Path,
        default=Path("dist"),
        help="cartella di destinazione (predefinita: dist)",
    )
    costruisci.add_argument(
        "--archivio",
        type=Path,
        default=DEFAULT_ARCHIVE,
        help="cartella dell'archivio (predefinita: archivio)",
    )
    costruisci.add_argument(
        "--config",
        type=Path,
        default=Path("wikimeet.toml"),
        help="file di configurazione (predefinito: wikimeet.toml)",
    )
    costruisci.set_defaults(func=_costruisci)

    verifica_sito = subparsers.add_parser("verifica-sito", help="controlla il sito generato")
    verifica_sito.add_argument("cartella", type=Path)
    verifica_sito.set_defaults(func=_verifica_sito)

    anteprima = subparsers.add_parser("anteprima", help="serve il sito generato in locale")
    anteprima.add_argument(
        "--uscita",
        type=Path,
        default=Path("dist"),
        help="cartella del sito (predefinita: dist)",
    )
    anteprima.add_argument("--porta", type=int, default=8000)
    anteprima.set_defaults(func=_anteprima)

    raccogli = subparsers.add_parser(
        "raccogli",
        help="salva una pagina elenco, le pagine evento e le pagine originali in data/snapshot",
    )
    raccogli.add_argument(
        "fonte",
        type=_source_id,
        nargs="?",
        default=None,
        help="id della fonte, nella forma F27",
    )
    raccogli.add_argument(
        "--json",
        dest="json_source",
        default=None,
        help="salva una sorgente JSON configurata in raccolta.toml (per esempio CinemaRex)",
    )
    raccogli.add_argument("--file", type=Path, default=None, help="copia salvata a mano")
    raccogli.add_argument("--url", default=None, help="indirizzo della pagina elenco")
    raccogli.add_argument("--url-pagina", default=None, help="indirizzo di --file, se non dichiara")
    raccogli.add_argument(
        "--pagine-evento",
        type=Path,
        default=None,
        help="cartella con le pagine evento salvate a mano",
    )
    raccogli.add_argument("--originali", type=int, default=1, help="originali da visitare")
    raccogli.add_argument("--max-pagine", type=int, default=30, help="tetto di pagine in rete")
    raccogli.add_argument("--uscita", type=Path, default=Path("data/snapshot"))
    raccogli.add_argument("--config", type=Path, default=Path("raccolta.toml"))
    raccogli.add_argument(
        "--a-secco",
        action="store_true",
        help="non scrive file; le richieste di rete avvengono comunque",
    )
    _add_common(raccogli)
    raccogli.set_defaults(func=_raccogli)

    bozza = subparsers.add_parser(
        "bozza-da-raccolta",
        help="crea una bozza dai dati strutturati di un evento già salvato",
    )
    bozza.add_argument("fonte", type=_source_id, help="id della fonte, nella forma F27")
    bozza.add_argument("slug", help="nome del file JSON salvato, senza estensione")
    bozza.add_argument(
        "--data",
        type=_date,
        default=None,
        help="giorno della raccolta in forma AAAA-MM-GG (predefinito: la più recente)",
    )
    bozza.add_argument(
        "--tipo-url",
        choices=["organizzatore", "sede", "aggregatore"],
        default="aggregatore",
        help="tipo di pagina della fonte (predefinito: aggregatore)",
    )
    bozza.add_argument(
        "--nota",
        default=None,
        help="nota pubblica; obbligatoria per l'aggregatore, altrimenti quella standard",
    )
    bozza.add_argument(
        "--titolo",
        default=None,
        help="titolo vero dell'evento, quando quello della pagina è un titolo di giornale",
    )
    bozza.add_argument(
        "--snapshot",
        type=Path,
        default=Path("data/snapshot"),
        help="cartella della raccolta (predefinita: data/snapshot)",
    )
    bozza.add_argument(
        "--a-secco",
        action="store_true",
        help="stampa la bozza senza scriverla",
    )
    _add_common(bozza)
    bozza.set_defaults(func=_bozza_da_raccolta)

    originale = subparsers.add_parser(
        "bozza-da-originale",
        help="crea una bozza dalla pagina dell'organizzatore già salvata",
    )
    originale.add_argument("fonte", type=_source_id, help="id della fonte, nella forma F27")
    originale.add_argument("slug", help="nome del file JSON dell'evento, senza estensione")
    originale.add_argument(
        "--data",
        type=_date,
        default=None,
        help="giorno della raccolta in forma AAAA-MM-GG (predefinito: la più recente)",
    )
    originale.add_argument(
        "--tipo-url",
        choices=["organizzatore", "sede"],
        default="organizzatore",
        help="tipo di pagina (predefinito: organizzatore)",
    )
    originale.add_argument("--nota", default=None, help="nota pubblica facoltativa")
    originale.add_argument(
        "--titolo",
        default=None,
        help="titolo vero dell'evento, quando quello della pagina non va bene",
    )
    originale.add_argument(
        "--snapshot",
        type=Path,
        default=Path("data/snapshot"),
        help="cartella della raccolta (predefinita: data/snapshot)",
    )
    originale.add_argument(
        "--a-secco",
        action="store_true",
        help="stampa la bozza senza scriverla",
    )
    _add_common(originale)
    originale.set_defaults(func=_bozza_da_originale)

    fonte = subparsers.add_parser(
        "bozza-da-fonte",
        help="crea bozze dalle pagine salvate di una fonte (F01, F05, F10, F11)",
    )
    fonte.add_argument("fonte", type=_source_id, help="id della fonte, nella forma F01")
    fonte.add_argument(
        "--data",
        type=_date,
        default=None,
        help="giorno della raccolta in forma AAAA-MM-GG (predefinito: la più recente)",
    )
    fonte.add_argument("--limite", type=int, default=None, help="numero massimo di pagine lette")
    fonte.add_argument(
        "--titolo",
        default=None,
        help="titolo vero, quando la fonte produce una sola bozza",
    )
    fonte.add_argument(
        "--snapshot",
        type=Path,
        default=Path("data/snapshot"),
        help="cartella della raccolta (predefinita: data/snapshot)",
    )
    fonte.add_argument(
        "--a-secco",
        action="store_true",
        help="stampa le bozze senza scriverle",
    )
    _add_common(fonte)
    fonte.set_defaults(func=_bozza_da_fonte)

    verifica = subparsers.add_parser(
        "verifica", help="esegue ruff, pytest e la validazione dell'archivio"
    )
    verifica.add_argument(
        "--solo-contenuti",
        action="store_true",
        help="esegue solo la validazione dell'archivio",
    )
    verifica.set_defaults(func=_verifica)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except EditingError as error:
        print(f"wm: {error}")
        return 1
    except SiteError as error:
        print(f"wm: {error}")
        return 1
    except IngestError as error:
        print(f"wm: {error}")
        return 1
    except ValidationError as error:
        first = error.errors()[0]
        field = ".".join(str(part) for part in first["loc"])
        print(f"wm: valore non valido in «{field}»")
        return 1


if __name__ == "__main__":
    sys.exit(main())
