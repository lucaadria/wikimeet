"""Comando ``wm``."""

from __future__ import annotations

import argparse
import datetime as dt
import functools
import random
import subprocess
import sys
import tempfile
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
from .archive.store import Diagnostic, load_archive, load_source, new_id, write_event, write_source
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
    except ValidationError as error:
        first = error.errors()[0]
        field = ".".join(str(part) for part in first["loc"])
        print(f"wm: valore non valido in «{field}»")
        return 1


if __name__ == "__main__":
    sys.exit(main())
