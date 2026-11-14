# 01 · Fondamenta e modello dati

Microprogetti: **G1** archivio e modello dati minimo · **B4** informazioni essenziali dell'evento
Dipende da: nulla. Segui il protocollo di lavoro di `CLAUDE.md`.

## Contesto

WikiMeet parte da un archivio di file TOML, uno per evento, modificabili a mano e versionati in git. Questo pacchetto crea il progetto, lo schema dell'evento, la lettura e la scrittura dei file e il primo comando. Tutto il resto del piano poggia su questo schema: la cura qui vale più della velocità.

Leggi prima `docs/PIANO.md` (§3) e `docs/riferimenti/estrazione-eventi.md` (§3, «Rendere visibili anche gli errori silenziosi»).

## Risultato atteso

1. Progetto Python installabile con layout `src/`, pacchetto `wikimeet`, comando `wm`.
   Dipendenze: `pydantic`, `tomli-w`, `tzdata`. Sviluppo: `pytest`, `ruff`.
   Se nella cartella esiste già un `pyproject.toml`, non ricrearlo: aggiungi ciò che manca e non toccare il codice presente (per esempio `src/wikimeet/localllm.py`, `tools/`).
2. `src/wikimeet/archive/models.py` — modelli pydantic dello schema qui sotto.
3. `src/wikimeet/archive/store.py` — caricare tutto l'archivio, scrivere un evento in forma canonica, generare un `id`.
4. `src/wikimeet/archive/checks.py` — controlli che riguardano più file.
5. `src/wikimeet/cli.py` — `wm valida` e `wm verifica`.
6. `archivio/categorie.toml`, `archivio/eventi/` (vuota, con un file `.gitkeep`).
7. `tests/fixtures/archivio/` con i casi della tabella «Casi di prova».
8. `docs/modello-dati.md`, `docs/decisioni.md`, `README.md`, `.gitignore`.

## Schema dell'evento

Percorso: `archivio/eventi/AAAA/<id>.toml`, dove `AAAA` è l'anno di creazione. La cartella è solo organizzativa: il caricamento legge `archivio/eventi/**/*.toml`.

```toml
schema = 1
id = "titolo-in-minuscolo-k7qd"   # obbligatorio, immutabile, uguale al nome del file
tipo = "ufficiale"                # "ufficiale" | "ritrovo"
titolo = "…"                      # obbligatorio
categoria = "cinema"              # facoltativa
organizzatore = "…"               # facoltativo
rassegna = "…"                    # facoltativa: nome della rassegna di cui fa parte
nota = "…"                        # facoltativa, pubblica, scritta dal curatore
nota_interna = "…"                # facoltativa, mai pubblicata

[luogo]                           # facoltativo; ogni campo è facoltativo
nome = "…"
indirizzo = "…"
comune = "…"
zona = "…"

[fonte]                           # obbligatoria
id = "F11"
url = "https://…"
tipo_url = "organizzatore"        # "organizzatore" | "sede" | "aggregatore"
controllato_il = "2026-11-13"

[revisione]                       # obbligatoria
stato = "bozza"                   # "bozza" | "approvato" | "ritirato"
da = "…"
il = "2026-11-13"
motivo = "…"

[[occorrenze]]                    # una o più, in alternativa a [periodo]
id = "o1"
data = "2026-11-20"
ora_inizio = "18:00"
ora_fine = "19:30"
tutto_il_giorno = false
stato = "confermato"              # "confermato" | "annullato" | "rinviato"
nota_stato = "…"

[periodo]                         # in alternativa a [[occorrenze]]
dal = "2026-11-05"
al = "2026-12-04"
stato = "confermato"
nota_stato = "…"
```

Forma canonica: date `"AAAA-MM-GG"` e ore `"HH:MM"` come stringhe; in lettura accetta anche date e ore native di TOML. Ordine delle chiavi fisso, quello dello schema. I campi assenti non si scrivono. La storia delle modifiche sta in git: niente date di creazione o modifica nei file.

`id` nuovo: titolo in minuscolo, senza accenti, caratteri non alfanumerici sostituiti da `-`, al massimo 40 caratteri, più `-` e 4 caratteri casuali fra `a–z` e `2–7`. La sorgente di casualità si passa come parametro, per i test.

## Regole di validazione

Errori (impediscono la pubblicazione):

1. Chiave sconosciuta, a qualunque livello.
2. `id` diverso dal nome del file, non conforme a `^[a-z0-9]+(-[a-z0-9]+)*$`, o duplicato nell'archivio.
3. `titolo` assente, con meno di 3 o più di 140 caratteri, o con ritorni a capo.
4. `tipo = "ritrovo"`: rifiutato con il messaggio «riservato alla fase 5».
5. Presenti sia `occorrenze` sia `periodo`, oppure nessuno dei due.
6. `ora_fine` senza `ora_inizio`. `tutto_il_giorno = true` insieme a `ora_inizio` o `ora_fine`.
7. `id` di occorrenza duplicato nell'evento o non conforme a `^o[0-9]+$`.
8. `periodo.dal` successivo a `periodo.al`.
9. Data con anno precedente al 2026.
10. `fonte.id` non conforme a `^F[0-9]{2}$`; `fonte.url` non assoluto o non `http(s)`; `fonte.controllato_il` nel futuro.
11. `revisione.stato` uguale ad `approvato` o `ritirato` senza `da` e `il`; `ritirato` senza `motivo`.
12. `categoria` non presente in `archivio/categorie.toml`.
13. `nota` oltre 160 caratteri.

Avvisi (non bloccano): data oltre 18 mesi da oggi; `ora_fine` precedente a `ora_inizio` (può essere un evento che supera la mezzanotte); `luogo` del tutto assente in un evento approvato.

Non controllare qui l'esistenza della fonte: lo fa il pacchetto 02.

## Categorie iniziali

`archivio/categorie.toml`, elenco chiuso, ogni voce con `id` ed `etichetta`: cinema, teatro, musica, incontri, libri, mostre, visite, all-aperto, laboratori, feste-e-mercati, giochi, lingue, sport.
È una proposta: è una scelta editoriale e Luca può cambiarla. La categoria resta facoltativa, quindi non serve una voce «altro».

## Comandi

- `wm valida [--archivio PERCORSO] [--oggi AAAA-MM-GG] [--rigoroso]`
  Stampa errori e avvisi con percorso del file e campo. Codice d'uscita 0 senza errori, 1 con errori. `--rigoroso` tratta gli avvisi come errori.
- `wm verifica [--solo-contenuti]`
  Esegue in sequenza `ruff check`, `ruff format --check`, `pytest`, `wm valida` e si ferma al primo fallimento. Con `--solo-contenuti` esegue solo `wm valida`. I pacchetti successivi aggiungeranno altri passi.

## Funzione di selezione

In `archive`, una funzione pura `published_items(archivio, oggi)` restituisce ciò che può andare in bacheca:

- eventi con `revisione.stato = "approvato"`;
- occorrenze con `data >= oggi`; periodi con `al >= oggi`;
- occorrenze annullate e rinviate **incluse**, con il loro stato;
- ordinamento stabile: data, poi ora (le occorrenze senza ora dopo quelle con ora), poi titolo, poi `id`.

## Casi di prova

`tests/fixtures/archivio/` ha la stessa struttura di `archivio/` (`eventi/2026/`, `categorie.toml`). Crea i casi come eventi approvati. Dati dai riscontri di `docs/riferimenti/registro-fonti.md`: per l'URL usa il link del «Riscontro 2026» nella scheda della fonte. Dove la tabella non indica un valore, il campo resta assente.

| Caso | Fonte | Titolo | Quando | Luogo | Che cosa verifica |
|---|---|---|---|---|---|
| a | F08 | Le piante non sono animali verdi | 2026-11-20, 18:00–19:30 | — | Inizio e fine |
| b | F22 | Donne di quadri – Percorso tra arte e fantasia | 2026-11-15, 15:30 e 17:30 | Villa Pisani, Monselice | Due occorrenze nello stesso giorno |
| c | F14 | Artifacts | 2026-11-16, ora non indicata | Teatro Torresino | Ora assente: `None` in memoria, nessuna chiave nel file |
| d | F11 | Minnie e Moskowitz | 2026-11-12, 20:30 | Cinema Lux | L'URL contiene 1971; con oggi = 2026-11-13 non è più in lista |
| e | F19 | Conosci. Scegli. Lavora | 2026-11-17 e 2026-11-18, 15:00 | Centro Altinate San Gaetano | Occorrenze in giorni diversi |
| f | F23 | Autunno in Piazza | 2026-11-15, ora non indicata | Montagnana (solo comune) | Ora assente, luogo parziale |
| g | F13 | Alcesti | Periodo 2026-11-24 → 2026-11-29 | Teatro Verdi di Padova | Periodo: non sei occorrenze |
| h | F01 | Novembre Patavino 2026 | Periodo 2026-11-05 → 2026-12-04 | — | Rassegna come periodo |
| i | F17 | Il pasto più importante della giornata | 2026-11-14, 10:00 e 11:00 | Sala Kobal – Porta Portello | Fonte «su adesione»: servirà al pacchetto 02 |

In tutti i casi: `fonte.controllato_il = "2026-11-13"`, `revisione.da = "prova"`, `revisione.il = "2026-11-13"`.

Aggiungi una copia in `bozza` di un caso, e in `tests/fixtures/non-validi/` un file per ciascuna regola d'errore.

## Fuori ambito

Registro delle fonti e regola di pubblicazione (02). Comandi di inserimento (03). Sito (04). CI (05). File di licenza: la scelta è di Luca.

## Criteri di accettazione

1. `uv run wm verifica` termina con codice 0.
2. `uv run wm valida --archivio tests/fixtures/archivio --oggi 2026-11-13` termina con 0.
3. Per ogni file in `tests/fixtures/non-validi/`, `wm valida` termina con 1 e il messaggio contiene percorso del file e nome del campo.
4. Andata e ritorno: caricare e riscrivere ogni fixture produce un file identico byte per byte.
5. Caso c: l'occorrenza ha `ora_inizio` uguale a `None` e il file non contiene la chiave.
6. `published_items` con oggi = 2026-11-13: assente il caso d; presenti due voci per b in ordine d'orario; g e h restituiti come periodi; assente la copia in bozza.
7. Ogni regola di validazione ha almeno un test che fallisce se la regola viene rimossa.
8. `docs/modello-dati.md` descrive ogni campo, con obbligatorietà e un esempio completo.
9. `docs/decisioni.md` riporta le decisioni ADR-01…ADR-10 di `docs/PIANO.md` §3.2, una per sezione: data, decisione, motivo, alternative scartate.
10. Nessun uso di `date.today()`, `datetime.now()` o `locale` fuori da `cli.py`.

## Fermati e chiedi se

- la cartella contiene già un progetto con una struttura incompatibile;
- una regola dello schema ti sembra contraddire un caso di prova;
- pensi serva un campo non previsto.
