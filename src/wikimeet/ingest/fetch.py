"""Recupero delle pagine in rete: l'unico modulo della raccolta che la usa.

Regole: User-Agent identificabile, robots.txt rispettato, domini «solo manuale»
mai contattati (nemmeno come destinazione di un reindirizzamento), almeno
``min_interval`` secondi fra due richieste allo stesso sito, una sola ripetizione,
tetto di pagine per esecuzione. Orologio e pausa arrivano da fuori.
"""

from __future__ import annotations

import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from .settings import CollectionSettings, host_of, is_manual_only
from .snapshot import Snapshot, from_network

ROBOTS_TOKEN = "WikiMeet"
MAX_REDIRECTS = 3
HTML_TYPES = ("text/html", "application/xhtml+xml")
JSON_TYPES = ("application/json",)

# Esiti
OK = "ok"
MANUAL_ONLY = "solo_manuale"
ROBOTS_DENIED = "accesso_non_consentito"
NOT_HTML = "non_html"
TOO_LARGE = "troppo_grande"
PAGE_LIMIT = "tetto_pagine"
ERROR = "errore"


@dataclass(frozen=True)
class FetchResult:
    esito: str
    motivo: str
    url: str
    snapshot: Snapshot | None = None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass
class _Response:
    status: int | None
    headers: dict[str, str]
    body: bytes
    error: str | None = None


class Fetcher:
    def __init__(
        self,
        settings: CollectionSettings,
        user_agent: str,
        now: Callable[[], str],
        sleep: Callable[[float], None],
        monotonic: Callable[[], float],
        min_interval: float = 5.0,
        timeout: float = 20.0,
        max_pages: int = 30,
        max_bytes: int = 3_000_000,
    ):
        self.settings = settings
        self.user_agent = user_agent
        self.now = now
        self.sleep = sleep
        self.monotonic = monotonic
        self.min_interval = min_interval
        self.timeout = timeout
        self.max_pages = max_pages
        self.max_bytes = max_bytes
        self.pages = 0
        self.requests: list[str] = []
        self._last: dict[str, float] = {}
        self._robots: dict[str, RobotFileParser | str] = {}
        self._opener = urllib.request.build_opener(_NoRedirect)

    def _wait(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            remaining = self.min_interval - (self.monotonic() - last)
            if remaining > 0:
                self.sleep(remaining)

    def _request(self, url: str, limit: int, accept: str = "text/html,*/*;q=0.5") -> _Response:
        host = host_of(url)
        attempts = 0
        while True:
            attempts += 1
            self._wait(host)
            self.requests.append(url)
            request = urllib.request.Request(
                url, headers={"User-Agent": self.user_agent, "Accept": accept}
            )
            try:
                with self._opener.open(request, timeout=self.timeout) as reply:
                    body = reply.read(limit + 1)
                    response = _Response(
                        reply.status, {k.lower(): v for k, v in reply.headers.items()}, body
                    )
            except urllib.error.HTTPError as error:
                headers = {k.lower(): v for k, v in error.headers.items()}
                body = b"" if 300 <= error.code < 400 else error.read(limit + 1)
                response = _Response(error.code, headers, body)
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                response = _Response(None, {}, b"", str(error))
            finally:
                self._last[host] = self.monotonic()
            retry = response.status is None or response.status >= 500
            if retry and attempts < 2:
                continue
            return response

    def _robots_allow(self, url: str) -> tuple[bool, str]:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            response = self._request(f"{origin}/robots.txt", 500_000)
            status = response.status
            if status is None or status >= 500:
                self._robots[origin] = "robots.txt non raggiungibile: per prudenza non si procede"
            elif status in (401, 403):
                self._robots[origin] = "robots.txt vieta l'accesso"
            elif status == 200:
                parser = RobotFileParser()
                parser.parse(response.body.decode("utf-8", errors="replace").splitlines())
                self._robots[origin] = parser
            else:
                parser = RobotFileParser()
                parser.parse([])
                self._robots[origin] = parser
        entry = self._robots[origin]
        if isinstance(entry, str):
            return False, entry
        if entry.can_fetch(ROBOTS_TOKEN, url):
            return True, ""
        return False, "il percorso è escluso da robots.txt"

    def get(self, url: str, kind: str = "html") -> FetchResult:
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            parts = urlsplit(current)
            if parts.scheme not in {"http", "https"} or not parts.netloc:
                return FetchResult(ERROR, "indirizzo non valido", current)
            if is_manual_only(self.settings, current):
                return FetchResult(
                    MANUAL_ONLY,
                    f"{host_of(current)}: dominio riservato alla copia manuale, nessuna richiesta",
                    current,
                )
            allowed, reason = self._robots_allow(current)
            if not allowed:
                return FetchResult(ROBOTS_DENIED, reason, current)
            if self.pages >= self.max_pages:
                return FetchResult(
                    PAGE_LIMIT, f"raggiunto il tetto di {self.max_pages} pagine", current
                )
            self.pages += 1
            accept = "application/json" if kind == "json" else "text/html,*/*;q=0.5"
            response = self._request(current, self.max_bytes, accept)
            if response.status is None:
                return FetchResult(ERROR, f"richiesta fallita: {response.error}", current)
            if response.status in (301, 302, 303, 307, 308) and response.headers.get("location"):
                current = urljoin(current, response.headers["location"])
                continue
            if response.status != 200:
                return FetchResult(ERROR, f"risposta HTTP {response.status}", current)
            content_type = response.headers.get("content-type", "").split(";")[0].strip().lower()
            accepted = JSON_TYPES if kind == "json" else HTML_TYPES
            if content_type not in accepted:
                return FetchResult(
                    NOT_HTML, f"tipo di contenuto «{content_type or 'assente'}»", current
                )
            if len(response.body) > self.max_bytes:
                return FetchResult(TOO_LARGE, f"oltre {self.max_bytes} byte", current)
            charset = None
            for item in response.headers.get("content-type", "").split(";")[1:]:
                name, _, value = item.partition("=")
                if name.strip().lower() == "charset":
                    charset = value.strip().strip("\"'")
            snapshot = from_network(response.body, url, current, 200, self.now(), charset)
            return FetchResult(OK, "", current, snapshot)
        return FetchResult(ERROR, "troppi reindirizzamenti", current)
