"""Prova di ripristino: clona il repository e ricostruisce il sito.

Uso:
    python3 tools/prova_ripristino.py --sorgente <indirizzo-git>

Lo strumento non modifica il repository di partenza: lavora in una cartella
temporanea che cancella alla fine.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


def _run(command: list[str], cwd: Path) -> int:
    print(f"+ {' '.join(command)}")
    return subprocess.run(command, cwd=cwd, check=False).returncode


def clone_command(git: str, source: str, destination: Path) -> list[str]:
    """Comando di clone; ``--`` impedisce che la sorgente sia presa per un'opzione."""
    return [git, "clone", "--", source, str(destination)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="prova_ripristino",
        description="Clona il repository, installa le dipendenze e ricostruisce il sito.",
    )
    parser.add_argument("--sorgente", required=True, help="indirizzo git da clonare")
    parser.add_argument("--uv", default="uv", help="eseguibile di uv (predefinito: uv)")
    parser.add_argument("--git", default="git", help="eseguibile di git (predefinito: git)")
    args = parser.parse_args(argv)

    with tempfile.TemporaryDirectory(prefix="wikimeet-ripristino-") as directory:
        base = Path(directory)
        clone = base / "repo"
        steps: list[tuple[str, list[str], Path]] = [
            ("clone", clone_command(args.git, args.sorgente, clone), base),
            ("dipendenze", [args.uv, "sync", "--frozen"], clone),
            ("validazione", [args.uv, "run", "wm", "verifica", "--solo-contenuti"], clone),
            (
                "costruzione",
                [args.uv, "run", "wm", "costruisci", "--uscita", str(base / "dist")],
                clone,
            ),
        ]
        for label, command, cwd in steps:
            print(f"== {label} ==")
            code = _run(command, cwd)
            if code != 0:
                print(f"ripristino fallito: {label} (codice {code})")
                return 1

        if not (base / "dist" / "index.html").is_file():
            print("ripristino fallito: index.html non prodotto")
            return 1
        print("ripristino riuscito")
        return 0


if __name__ == "__main__":
    sys.exit(main())
