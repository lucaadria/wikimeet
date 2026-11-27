"""Recupero in rete: robots.txt, domini solo manuali, ritmo, tipi di contenuto."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from wikimeet.ingest.fetch import (
    MANUAL_ONLY,
    NOT_HTML,
    OK,
    PAGE_LIMIT,
    ROBOTS_DENIED,
    TOO_LARGE,
    Fetcher,
)
from wikimeet.ingest.settings import CollectionSettings

ROBOTS = "User-agent: *\nDisallow: /privato/\n"


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        self.server.hits.append(self.path)
        routes = self.server.routes
        status, kind, body, extra = routes.get(self.path, (404, "text/plain", b"no", {}))
        self.send_response(status)
        self.send_header("Content-Type", kind)
        for name, value in extra.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    httpd.hits = []
    httpd.routes = {
        "/robots.txt": (200, "text/plain", ROBOTS.encode(), {}),
        "/pagina.html": (200, "text/html; charset=utf-8", "<p>ciao è</p>".encode(), {}),
        "/privato/x.html": (200, "text/html", b"<p>segreto</p>", {}),
        "/immagine": (200, "image/png", b"\x89PNG", {}),
        "/dati.json": (200, "application/json; charset=utf-8", b'{"ok": true}', {}),
        "/grande.html": (200, "text/html", b"<p>" + b"a" * 200 + b"</p>", {}),
        "/vai": (302, "text/html", b"", {"Location": "http://blocked.example/x"}),
        "/vai-locale": (302, "text/html", b"", {"Location": "/pagina.html"}),
    }
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


class _Clock:
    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds

    def monotonic(self):
        return self.now


def _fetcher(server, clock=None, **options):
    clock = clock or _Clock()
    settings = CollectionSettings.model_validate(
        {"domini": {"solo_manuale": ["blocked.example", "127.0.0.2"]}}
    )
    fetcher = Fetcher(
        settings,
        "WikiMeet/test (+https://eventi.example; prova@example.org)",
        now=lambda: "2026-11-24T10:00:00+01:00",
        sleep=clock.sleep,
        monotonic=clock.monotonic,
        min_interval=options.pop("min_interval", 5.0),
        **options,
    )
    return fetcher, clock, f"http://127.0.0.1:{server.server_address[1]}"


def test_fetch_saves_the_page_with_hash_and_moment(server):
    fetcher, _, base = _fetcher(server)
    result = fetcher.get(f"{base}/pagina.html")
    assert result.esito == OK
    snap = result.snapshot
    assert snap.provenienza == "rete" and snap.stato_http == 200
    assert snap.decode()[0] == "<p>ciao è</p>"
    assert len(snap.sha256) == 64
    assert snap.momento == "2026-11-24T10:00:00+01:00"


def test_path_excluded_by_robots_gets_no_request(server):
    fetcher, _, base = _fetcher(server)
    result = fetcher.get(f"{base}/privato/x.html")
    assert result.esito == ROBOTS_DENIED
    assert "/privato/x.html" not in server.hits
    assert server.hits == ["/robots.txt"]


def test_requests_to_the_same_site_keep_the_interval(server):
    fetcher, clock, base = _fetcher(server, min_interval=5.0)
    fetcher.get(f"{base}/pagina.html")
    fetcher.get(f"{base}/pagina.html")
    # robots.txt, pagina, pagina: due attese fra tre richieste
    assert len(fetcher.requests) == 3
    assert sum(clock.sleeps) >= 10.0
    assert all(item >= 4.99 for item in clock.sleeps)


def test_manual_only_domain_is_never_contacted(server):
    fetcher, _, base = _fetcher(server)
    result = fetcher.get("http://blocked.example/pagina.html")
    assert result.esito == MANUAL_ONLY
    assert fetcher.requests == []
    assert fetcher.get("http://www.blocked.example/a").esito == MANUAL_ONLY
    assert fetcher.get("http://sub.blocked.example/a").esito == MANUAL_ONLY
    assert fetcher.requests == []


def test_redirect_to_a_manual_only_domain_stops_before_the_request(server):
    fetcher, _, base = _fetcher(server)
    result = fetcher.get(f"{base}/vai")
    assert result.esito == MANUAL_ONLY
    assert all("blocked.example" not in url for url in fetcher.requests)


def test_local_redirect_is_followed_and_checked(server):
    fetcher, _, base = _fetcher(server)
    result = fetcher.get(f"{base}/vai-locale")
    assert result.esito == OK
    assert result.snapshot.url_finale == f"{base}/pagina.html"
    assert result.snapshot.url == f"{base}/vai-locale"


def test_non_html_content_is_refused(server):
    fetcher, _, base = _fetcher(server)
    assert fetcher.get(f"{base}/immagine").esito == NOT_HTML


def test_json_is_refused_by_default(server):
    fetcher, _, base = _fetcher(server)
    assert fetcher.get(f"{base}/dati.json").esito == NOT_HTML


def test_json_is_allowed_only_when_requested(server):
    fetcher, _, base = _fetcher(server)
    result = fetcher.get(f"{base}/dati.json", kind="json")
    assert result.esito == OK
    assert result.snapshot.decode()[0] == '{"ok": true}'


def test_json_kind_still_refuses_html(server):
    fetcher, _, base = _fetcher(server)
    assert fetcher.get(f"{base}/pagina.html", kind="json").esito == NOT_HTML


def test_json_request_checks_robots(server):
    server.routes["/privato/x.json"] = (200, "application/json", b"{}", {})
    fetcher, _, base = _fetcher(server)
    assert fetcher.get(f"{base}/privato/x.json", kind="json").esito == ROBOTS_DENIED


def test_json_request_to_a_manual_only_domain_is_refused(server):
    fetcher, _, base = _fetcher(server)
    result = fetcher.get("http://blocked.example/dati.json", kind="json")
    assert result.esito == MANUAL_ONLY
    assert fetcher.requests == []


def test_size_limit(server):
    fetcher, _, base = _fetcher(server, max_bytes=50)
    assert fetcher.get(f"{base}/grande.html").esito == TOO_LARGE


def test_page_limit(server):
    fetcher, _, base = _fetcher(server, max_pages=1)
    assert fetcher.get(f"{base}/pagina.html").esito == OK
    assert fetcher.get(f"{base}/pagina.html").esito == PAGE_LIMIT


def test_missing_page_is_an_error_and_unreachable_robots_stops(server):
    fetcher, _, base = _fetcher(server)
    result = fetcher.get(f"{base}/non-esiste.html")
    assert result.esito == "errore" and "404" in result.motivo
    server.routes["/robots.txt"] = (500, "text/plain", b"", {})
    other, _, base = _fetcher(server)
    assert other.get(f"{base}/pagina.html").esito == ROBOTS_DENIED
