# WikiMeet

Bacheca non profit degli eventi locali di Padova e provincia: poche informazioni essenziali e il link alla fonte più ufficiale disponibile.

**Sito:** <https://lucaadria.github.io/wikimeet/> · **Dati aperti:** [`eventi.json`](https://lucaadria.github.io/wikimeet/eventi.json)

Fase 1 (MVP): archivio in file TOML e sito statico. Niente account, niente server applicativo, niente LLM in esecuzione, niente JavaScript, nessun tracciamento.

## Segnalare un errore o chiedere una rimozione

Scrivi a <luca@lucaadria.it>, oppure apri una [segnalazione](https://github.com/lucaadria/wikimeet/issues/new). Se organizzi un evento e vuoi una correzione, o preferisci non comparire in bacheca, basta dirlo: correggiamo o rimuoviamo.

## Come funziona

1. Ogni evento è un file di testo in `archivio/eventi/`, con la fonte e la data dell'ultimo controllo.
2. Una scheda nasce come bozza e si pubblica solo dopo essere stata verificata sulla pagina della fonte e approvata.
3. A ogni modifica, e due volte al giorno, GitHub Actions valida l'archivio, costruisce il sito e lo pubblica su GitHub Pages. Se un controllo fallisce resta online la versione precedente.

## Requisiti

- Python 3.11 o successivo
- [uv](https://docs.astral.sh/uv/)

## Comandi

```bash
uv sync                          # installa le dipendenze
uv run wm valida                 # valida l'archivio
uv run wm valida --rigoroso      # tratta gli avvisi come errori
uv run wm verifica               # ruff, pytest, archivio, build e controlli del sito
uv run wm verifica --solo-contenuti
uv run wm costruisci --uscita dist
uv run wm verifica-sito dist
uv run wm anteprima              # serve dist/ su http://127.0.0.1:8000/
```

La cura quotidiana (nuova bozza, approvazione, orari, annullamenti, rinvii) è descritta in `docs/guida-curatore.md`; pubblicazione, ritorno indietro e allarmi in `docs/operazioni.md`.

## Struttura

- `archivio/eventi/AAAA/<id>.toml` — un file per evento
- `archivio/fonti/Fnn.toml` — un file per fonte del registro, con la preferenza di pubblicazione
- `archivio/categorie.toml` — elenco chiuso delle categorie
- `src/wikimeet/archive/` — modelli, lettura e scrittura, controlli, selezione, revisione
- `src/wikimeet/site/` — generatore, template, stile, controlli del sito
- `src/wikimeet/cli.py` — comando `wm`
- `tests/` — test e fixture
- `contenuti/` — testi delle pagine fisse (regole, chi siamo)
- `wikimeet.toml` — configurazione del sito (nome, città, indirizzo, contatto, finestra dei giorni)
- `docs/` — piano, decisioni, modello dati, guida del curatore, operazioni

## Regole e decisioni

Le regole permanenti del progetto sono in `CLAUDE.md`. Il piano è in `docs/PIANO.md`, lo schema in `docs/modello-dati.md`, le decisioni in `docs/decisioni.md`.

## Licenza

- **Codice:** [GNU AGPL versione 3](LICENSE) (`AGPL-3.0-only`).
- **Dati e testi:** [Creative Commons BY-SA 4.0](LICENSE-CC-BY-SA-4.0.txt) — archivio, `eventi.json`, testi del sito e documentazione. Per citare: «WikiMeet, https://lucaadria.github.io/wikimeet/, CC BY-SA 4.0».

Che cosa copre ciascuna licenza, e che cosa non è coperto, è spiegato in [`LICENZE.md`](LICENZE.md).
