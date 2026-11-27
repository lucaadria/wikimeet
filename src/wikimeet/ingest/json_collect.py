"""Salvataggio di una risorsa JSON della raccolta, con un piccolo rapporto."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class JsonReport:
    nome: str
    url: str
    url_finale: str
    momento: str
    stato_http: int | None
    films: int
    showings: int

    def markdown(self) -> str:
        return "\n".join(
            [
                f"# Raccolta JSON {self.nome}",
                "",
                f"Indirizzo: {self.url}",
                f"Indirizzo finale: {self.url_finale}",
                f"Momento: {self.momento}",
                f"Stato HTTP: {self.stato_http}",
                f"film: {self.films}",
                f"spettacoli: {self.showings}",
                "",
            ]
        )


def save_json_source(output: Path | str, raw: bytes, report: JsonReport) -> None:
    """Scrive i byte intatti e il rapporto in ``output``."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    (output / "dati.json").write_bytes(raw)
    (output / "rapporto.md").write_text(report.markdown(), encoding="utf-8", newline="\n")
