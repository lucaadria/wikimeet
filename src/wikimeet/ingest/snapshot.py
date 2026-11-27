"""Copia di una pagina: contenuto, indirizzi, provenienza, impronta."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urldefrag

from .errors import SnapshotError
from .page import parse_page

_META_CHARSET = re.compile(rb"""<meta[^>]+charset\s*=\s*["']?\s*([A-Za-z0-9_\-]+)""", re.I)


@dataclass(frozen=True)
class Snapshot:
    contenuto: bytes
    url: str
    url_finale: str
    provenienza: str  # "file" oppure "rete"
    file_origine: str | None
    stato_http: int | None
    momento: str
    sha256: str
    charset: str | None = None

    def decode(self) -> tuple[str, list[str]]:
        return decode_html(self.contenuto, self.charset)


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def decode_html(raw: bytes, declared: str | None = None) -> tuple[str, list[str]]:
    """Decodifica da BOM, intestazione o meta; in ultimo UTF-8, poi cp1252 con avviso."""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace"), []
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace"), []
    candidates = []
    if declared:
        candidates.append(declared)
    found = _META_CHARSET.search(raw[:4096])
    if found:
        candidates.append(found.group(1).decode("ascii", errors="ignore"))
    for name in candidates:
        try:
            return raw.decode(name), []
        except (LookupError, UnicodeDecodeError):
            continue
    try:
        return raw.decode("utf-8"), []
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace"), [
            "codifica non dichiarata e non UTF-8: letta come cp1252"
        ]


def from_network(
    content: bytes,
    url: str,
    final_url: str,
    status: int,
    moment: str,
    charset: str | None,
) -> Snapshot:
    return Snapshot(content, url, final_url, "rete", None, status, moment, digest(content), charset)


def find_saved_event(
    root: Path | str,
    source_id: str,
    slug: str,
    date: str | None = None,
) -> Path:
    """Trova il JSON di un evento salvato; senza data prende la raccolta più recente."""
    name = slug[:-5] if slug.endswith(".json") else slug
    base = Path(root) / source_id
    if date is not None:
        candidates = [base / date / "eventi" / f"{name}.json"]
    else:
        candidates = sorted(base.glob(f"*/eventi/{name}.json"))
    existing = [path for path in candidates if path.is_file()]
    if not existing:
        where = f"{base / date}" if date is not None else str(base)
        raise SnapshotError(f"{where}: evento salvato «{name}» non trovato")
    return existing[-1]


def load_saved_record(path: Path | str) -> dict:
    """Legge il JSON di una pagina salvata dalla raccolta."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise SnapshotError(f"{path}: file illeggibile: {error}") from error
    try:
        data = json.loads(text)
    except ValueError as error:
        raise SnapshotError(f"{path}: JSON non valido: {error}") from error
    if not isinstance(data, dict):
        raise SnapshotError(f"{path}: atteso un oggetto JSON")
    return data


def from_file(path: Path | str, moment: str, page_url: str | None = None) -> Snapshot:
    """Copia salvata a mano. L'indirizzo è quello dichiarato nella pagina (canonical)."""
    path = Path(path)
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise SnapshotError(f"{path}: file illeggibile: {error}") from error
    text, _ = decode_html(raw)
    url = page_url
    if not url:
        info = parse_page(text)
        declared = info.canonico or info.og_url
        if not declared:
            raise SnapshotError(
                f"{path}: la pagina non dichiara il proprio indirizzo (canonical o og:url): "
                "indicalo con --url-pagina"
            )
        if not declared.startswith(("http://", "https://")):
            raise SnapshotError(f"{path}: indirizzo dichiarato non assoluto: {declared}")
        url = urldefrag(declared)[0]
    return Snapshot(raw, url, url, "file", str(path), None, moment, digest(raw))
