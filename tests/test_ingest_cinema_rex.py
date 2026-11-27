"""Cinema Rex: JSON pubblico, parser e salvataggio (pacchetto 14)."""

from __future__ import annotations

import datetime as dt
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from wikimeet.cli import main
from wikimeet.ingest.cinema_rex import cinema_rex_slug, parse_cinema_rex
from wikimeet.ingest.json_collect import JsonReport, save_json_source

TODAY = "2026-11-27"
ROME = ZoneInfo("Europe/Rome")


def _ms(value: dt.datetime) -> int:
    return int(value.timestamp() * 1000)


def _film(title: str, moments: list[dt.datetime]) -> dict:
    return {"titolo": title, "eventi": [{"inizio": _ms(moment)} for moment in moments]}


def test_slug_matches_the_page_scheme():
    assert cinema_rex_slug("La verità di Freud") == "la_verit__di_freud"


def test_parser_keeps_only_future_showings_and_counts_everything():
    data = {
        "titoli": [
            _film(
                "Film futuro",
                [
                    dt.datetime(2026, 11, 26, 21, 0, tzinfo=ROME),
                    dt.datetime(2026, 11, 28, 21, 0, tzinfo=ROME),
                ],
            ),
            _film("Film passato", [dt.datetime(2026, 11, 25, 18, 0, tzinfo=ROME)]),
        ]
    }
    result = parse_cinema_rex(data, TODAY)
    assert result.films == 2
    assert result.showings == 3
    assert [card.titolo for card in result.candidates] == ["Film futuro"]
    card = result.candidates[0]
    assert [(item["data"], item["ora_inizio"]) for item in card.occorrenze] == [
        ("2026-11-28", "21:00")
    ]
    assert card.luogo == {"nome": "Cinema Rex"}
    assert card.evento_url == "https://www.cinemarex.it/evento?eventName=film_futuro"


def test_parser_drops_a_film_without_future_showings():
    data = {"titoli": [_film("Passato", [dt.datetime(2026, 11, 25, 18, 0, tzinfo=ROME)])]}
    result = parse_cinema_rex(data, TODAY)
    assert result.candidates == ()


def test_dst_change_converts_to_the_right_local_time():
    before = dt.datetime(2026, 3, 29, 0, 30, tzinfo=ZoneInfo("UTC"))
    after = dt.datetime(2026, 3, 29, 1, 30, tzinfo=ZoneInfo("UTC"))
    data = {"titoli": [_film("Ora legale", [before, after])]}
    result = parse_cinema_rex(data, "2026-03-01")
    assert [item["ora_inizio"] for item in result.candidates[0].occorrenze] == [
        "01:30",
        "03:30",
    ]


def test_parser_tolerates_missing_event_lists():
    result = parse_cinema_rex({"titoli": [{"titolo": "Senza eventi"}]}, TODAY)
    assert result.films == 1
    assert result.showings == 0
    assert result.candidates == ()


def test_save_writes_raw_bytes_and_a_report(tmp_path):
    raw = b'{"titoli": []}'
    report = JsonReport(
        nome="CinemaRex",
        url="https://www.cinemarex.it/pages/rexJsonCompact.php",
        url_finale="https://www.cinemarex.it/pages/rexJsonCompact.php",
        momento="2026-11-27T12:00:00+01:00",
        stato_http=200,
        films=1,
        showings=2,
    )
    save_json_source(tmp_path, raw, report)
    assert (tmp_path / "dati.json").read_bytes() == raw
    text = (tmp_path / "rapporto.md").read_text(encoding="utf-8")
    assert "CinemaRex" in text
    assert "film: 1" in text
    assert "spettacoli: 2" in text


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        self.server.hits.append(self.path)
        routes = self.server.routes
        status, kind, body = routes.get(self.path, (404, "text/plain", b"no"))
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    httpd.hits = []
    body = json.dumps(
        {
            "titoli": [
                _film("Film", [dt.datetime(2026, 11, 28, 21, 0, tzinfo=ROME)]),
            ]
        }
    ).encode()
    httpd.routes = {
        "/robots.txt": (200, "text/plain", b"User-agent: *\nDisallow:\n"),
        "/dati.json": (200, "application/json", body),
    }
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


def _config(tmp_path: Path, server) -> Path:
    path = tmp_path / "raccolta.toml"
    path.write_text(
        f'[json_fonti.CinemaRex]\nurl = "http://127.0.0.1:{server.server_address[1]}/dati.json"\n',
        encoding="utf-8",
    )
    return path


def test_cli_json_mode_saves_untouched_bytes(server, tmp_path, capsys):
    config = _config(tmp_path, server)
    out = tmp_path / "snapshot"
    code = main(
        [
            "raccogli",
            "--json",
            "CinemaRex",
            "--config",
            str(config),
            "--uscita",
            str(out),
            "--oggi",
            TODAY,
        ]
    )
    output = capsys.readouterr().out
    assert code == 0, output
    assert server.hits == ["/robots.txt", "/dati.json"]
    saved = out / "CinemaRex" / TODAY / "dati.json"
    assert saved.read_bytes() == server.routes["/dati.json"][2]
    assert (out / "CinemaRex" / TODAY / "rapporto.md").is_file()


def test_cli_json_mode_a_secco_prints_and_writes_nothing(server, tmp_path, capsys):
    config = _config(tmp_path, server)
    out = tmp_path / "snapshot"
    code = main(
        [
            "raccogli",
            "--json",
            "CinemaRex",
            "--config",
            str(config),
            "--uscita",
            str(out),
            "--oggi",
            TODAY,
            "--a-secco",
        ]
    )
    output = capsys.readouterr().out
    assert code == 0, output
    assert "Film" in output
    assert not out.exists()
    assert server.hits == ["/robots.txt", "/dati.json"]


def test_production_config_has_the_cinema_rex_endpoint():
    from wikimeet.ingest.settings import load_settings

    settings = load_settings(Path(__file__).resolve().parents[1] / "raccolta.toml")
    assert "CinemaRex" in settings.json_fonti
    assert settings.json_fonti["CinemaRex"].url.endswith("rexJsonCompact.php")
