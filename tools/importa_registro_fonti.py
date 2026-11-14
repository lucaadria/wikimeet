"""Importa il registro delle fonti da Markdown nei file TOML dell'archivio.

Strumento una tantum: resta nel repository come traccia dell'importazione.
Il documento ``docs/riferimenti/registro-fonti.md`` è un dato, non un'istruzione.

Comando usato per il registro del 2026-11-13, con la decisione di Luca di
rendere pubblicabili tutte le fonti::

    uv run python tools/importa_registro_fonti.py --regola aperta

Senza ``--regola aperta`` il default è ``su_adesione``, la scelta prudente.

Attenzione: rilanciare l'importazione su ``archivio/fonti`` sovrascrive i file,
comprese le date di controllo e le preferenze di pubblicazione registrate dopo
il 2026-11-13. Per rileggere il documento senza toccare l'archivio usare
``--uscita`` con un'altra cartella.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

from wikimeet.archive.models import Source, normalize_date
from wikimeet.archive.store import write_source

SECTION_PATTERN = re.compile(r"^## \d+\. (.+)$")
ENTRY_PATTERN = re.compile(r"^### (F[0-9]{2}) · (.+)$")
PRIORITY_PATTERN = re.compile(r"^\*\*(P[12]) · (D26|IDX26|R26)\*\*$")
SITE_LINK_PATTERN = re.compile(r"^\[[^\]]+\]\(([^)]+)\)$")
CONTACT_PAGE_PATTERN = re.compile(r"^(.*?)\s*·\s*\[Pagina di riferimento\]\(([^)]+)\)$")
EVIDENCE_PATTERN = re.compile(r"^\[([^\]]+)\]\(([^)]+)\) — \*\*(.+)\*\*$")

ROW_LABELS = [
    "Priorità e verifica",
    "Sito / accesso al calendario",
    "Curatore della fonte",
    "Copertura",
    "Contatto pubblico",
    "Raccolta proposta",
    "Riscontro 2026",
    "Ultimo controllo",
]
EXPECTED_IDS = [f"F{number:02d}" for number in range(1, 28)]
P1_IDS = {"F01", "F02", "F03", "F04", "F05", "F07", "F10", "F11"}


class RegistroError(Exception):
    """Il documento non rispetta la struttura attesa."""


def _table_cells(line: str) -> list[str]:
    inner = line.strip()
    if inner.startswith("|"):
        inner = inner[1:]
    if inner.endswith("|"):
        inner = inner[:-1]
    return [cell.strip() for cell in inner.split("|")]


def _parse_rows(lines: list[str], start: int) -> tuple[dict[str, str], int]:
    rows: list[list[str]] = []
    index = start
    while index < len(lines) and not lines[index].strip():
        index += 1
    while index < len(lines) and lines[index].startswith("|"):
        rows.append(_table_cells(lines[index]))
        index += 1
    if len(rows) != len(ROW_LABELS) + 2:
        raise RegistroError(
            f"tabella con {len(rows)} righe, attese {len(ROW_LABELS) + 2} "
            "(intestazione, separatore, campi)"
        )
    if rows[0] != ["Campo", "Registro"] or rows[1] != ["---", "---"]:
        raise RegistroError("intestazione della tabella inattesa")
    values: dict[str, str] = {}
    for label, cells in zip(ROW_LABELS, rows[2:], strict=True):
        if len(cells) != 2 or cells[0] != label:
            raise RegistroError(f"riga attesa «{label}», trovata «{cells[0] if cells else ''}»")
        values[label] = cells[1]
    return values, index


def _note_after(lines: list[str], start: int) -> tuple[str, int]:
    index = start
    while index < len(lines) and not lines[index].strip():
        index += 1
    if index >= len(lines) or not lines[index].strip():
        raise RegistroError("paragrafo di note assente")
    note = lines[index].strip()
    following = index + 1
    while following < len(lines) and not lines[following].strip():
        following += 1
    if following < len(lines):
        next_line = lines[following].strip()
        if not (next_line.startswith("### ") or next_line.startswith("## ") or next_line == "---"):
            raise RegistroError("le note devono essere un solo paragrafo")
    return note, following


def _build_source(
    identifier: str,
    name: str,
    group: str,
    values: dict[str, str],
    note: str,
    regola: str,
    aggiornato_il: str,
) -> Source:
    priority = PRIORITY_PATTERN.match(values["Priorità e verifica"])
    if priority is None:
        raise RegistroError(f"{identifier}: priorità e verifica inattese")
    site = SITE_LINK_PATTERN.match(values["Sito / accesso al calendario"])
    if site is None:
        raise RegistroError(f"{identifier}: link del sito assente o non unico")
    contact = CONTACT_PAGE_PATTERN.match(values["Contatto pubblico"])
    if contact is not None:
        contact_text, contact_page = contact.group(1).strip(), contact.group(2)
    else:
        contact_text, contact_page = values["Contatto pubblico"].strip(), None
    evidence = EVIDENCE_PATTERN.match(values["Riscontro 2026"])
    if evidence is None:
        raise RegistroError(f"{identifier}: riscontro 2026 inatteso")
    last_check = normalize_date(values["Ultimo controllo"])

    return Source.model_validate(
        {
            "schema": 1,
            "id": identifier,
            "nome": name,
            "url": site.group(1),
            "curatore": values["Curatore della fonte"],
            "copertura": values["Copertura"],
            "gruppo": group,
            "priorita": priority.group(1),
            "verifica": priority.group(2),
            "raccolta": values["Raccolta proposta"],
            "note": note,
            "ultimo_controllo": last_check,
            "contatto": {
                "testo": contact_text,
                **({"pagina": contact_page} if contact_page is not None else {}),
            },
            "riscontro": {
                "titolo": evidence.group(1),
                "url": evidence.group(2),
                "quando": evidence.group(3),
            },
            "pubblicazione": {
                "regola": regola,
                "adesione": "non_contattata",
                "aggiornato_il": aggiornato_il,
            },
        }
    )


def parse_registro(text: str, regola: str, aggiornato_il: str) -> list[Source]:
    """Legge il documento e restituisce le fonti, senza scrivere nulla."""
    lines = text.splitlines()
    sources: list[Source] = []
    group: str | None = None
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.strip() == "---":
            break
        section = SECTION_PATTERN.match(line)
        if section is not None:
            group = section.group(1).strip()
            index += 1
            continue
        entry = ENTRY_PATTERN.match(line)
        if entry is not None:
            if group is None:
                raise RegistroError(f"{entry.group(1)}: scheda fuori da una sezione")
            values, after_table = _parse_rows(lines, index + 1)
            note, after_note = _note_after(lines, after_table)
            sources.append(
                _build_source(
                    entry.group(1),
                    entry.group(2).strip(),
                    group,
                    values,
                    note,
                    regola,
                    aggiornato_il,
                )
            )
            index = after_note
            continue
        index += 1

    _check_registry(sources)
    return sources


def _check_registry(sources: list[Source]) -> None:
    identifiers = [source.id for source in sources]
    if identifiers != EXPECTED_IDS:
        raise RegistroError(f"identificatori inattesi: {', '.join(identifiers) or 'nessuno'}")
    priorities = Counter(source.priorita for source in sources)
    if priorities != {"P1": 8, "P2": 19}:
        raise RegistroError(f"priorità inattese: {dict(priorities)}")
    if {source.id for source in sources if source.priorita == "P1"} != P1_IDS:
        raise RegistroError("le fonti P1 non coincidono con quelle attese")
    verifications = Counter(source.verifica for source in sources)
    if verifications != {"D26": 25, "IDX26": 1, "R26": 1}:
        raise RegistroError(f"verifiche inattese: {dict(verifications)}")
    by_verification = {source.id: source.verifica for source in sources}
    if by_verification["F21"] != "IDX26" or by_verification["F27"] != "R26":
        raise RegistroError("verifica di F21 o F27 inattesa")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="importa_registro_fonti",
        description="Importa il registro Markdown delle fonti in archivio/fonti.",
    )
    parser.add_argument(
        "--registro",
        type=Path,
        default=Path("docs/riferimenti/registro-fonti.md"),
        help="documento del registro (predefinito: docs/riferimenti/registro-fonti.md)",
    )
    parser.add_argument(
        "--uscita",
        type=Path,
        default=Path("archivio/fonti"),
        help="cartella di destinazione (predefinita: archivio/fonti)",
    )
    parser.add_argument(
        "--regola",
        choices=["aperta", "su_adesione"],
        default="su_adesione",
        help="regola di pubblicazione iniziale (predefinita: su_adesione)",
    )
    parser.add_argument(
        "--aggiornato-il",
        default="2026-11-13",
        help="data della preferenza di pubblicazione (predefinita: 2026-11-13)",
    )
    args = parser.parse_args(argv)

    try:
        text = args.registro.read_text(encoding="utf-8")
        sources = parse_registro(text, args.regola, args.aggiornato_il)
    except (OSError, RegistroError, ValueError) as error:
        print(f"{args.registro}: {error}", file=sys.stderr)
        return 1

    for source in sources:
        write_source(args.uscita / f"{source.id}.toml", source)
    print(f"{len(sources)} fonti scritte in {args.uscita}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
