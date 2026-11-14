# Revisione indipendente WikiMeet — pacchetti 01–05

Data di riferimento: 2026-11-13; fuso Europe/Rome.
Repository: `<radice del repository>`.
Commit esaminati: `a45fc50`, `be0ae1a`.

**Giudizio complessivo: da rifare in parte.** I 206 test passano, ma sono dimostrati difetti nella navigazione sotto percorso GitHub Pages, nel verificatore del sito, nell’idempotenza di `nuovo` e nella copertura delle regole di validazione.

La revisione non ha corretto codice, fatto commit o aperto PR. Prove e mutazioni sono state svolte nella copia `/tmp/revisione-wikimeet`. Il controllo finale `git diff --exit-code` sull’originale ha restituito 0; era già presente il file non tracciato `docs/revisione-codex.md`, non usato come evidenza. Questo rapporto viene salvato successivamente su esplicita richiesta di Luca.

## 1. Comandi ed esiti reali

I comandi sono stati eseguiti dalla copia, salvo le ispezioni iniziali e finali dell’originale.

| Comando | Uscita | Risultato rilevante |
|---|---:|---|
| `cp -a . /tmp/revisione-wikimeet` | 0 | Copia creata. |
| `uv run wm verifica` | 0 | Ruff passa; 206 test passano; `0 errori, 0 avvisi`; `sito valido`. |
| `uv run wm valida --archivio tests/fixtures/archivio --oggi 2026-11-13` | 0 | `0 errori, 3 avvisi`: F17 non pubblicabile; luogo assente nei casi a e h. |
| `uv run pytest -q` | 0 | `206 passed`. |
| `uv run wm fonti --da-controllare --giorni 4 --oggi 2026-11-20` | 1 | Esattamente F01, F02, F03, F04, F05, F07, F10, F11; controllo di 7 giorni prima. Uscita attesa. |
| `uv run wm costruisci --archivio tests/fixtures/archivio --oggi 2026-11-13 --uscita /tmp/sito-revisione` | 0 | 8 file prodotti. |
| `uv run wm verifica-sito /tmp/sito-revisione` | 0 | `sito valido`. |
| `python3 tools/prova_ripristino.py --sorgente /tmp/revisione-wikimeet --uv uv` | 0 | Clone reale, `uv sync --frozen`, validazione e build; `ripristino riuscito`. |
| `uv run python -m pytest -q` | 0 | Conferma finale sul codice della copia: `206 passed`. |
| `uv run python -m wikimeet.cli verifica` | 0 | Conferma finale completa sulla copia: Ruff, 206 test, archivio e sito passano. |
| `uv run python -m ruff check` | 0 | `All checks passed!` |
| `uv run python -m ruff format --check` | 0 | `56 files already formatted`. |

La `.venv` copiata conserva alcuni eseguibili con percorsi verso l’originale. Le verifiche decisive sono state ripetute con `uv run python -m …`, controllando che `wikimeet.archive.checks.__file__` fosse sotto `/tmp/revisione-wikimeet/src/`. I risultati delle mutazioni sotto riportati sono quelli delle prove corrette.

Ulteriori prove tramite `uv run python - <<'PY' … PY`, tutte terminate con 0 come processo di prova:

| Prova | Risultato reale |
|---|---|
| `main(["valida", …])` su ciascuna delle 21 directory non valide | Ogni validazione restituisce 1, con percorso e campo pertinente. |
| Seconda build identica, in `/tmp/sito-revisione-bis` | Build 0; tutti gli 8 file identici byte per byte. |
| Compressione gzip della home | 2.653 byte, CSS incluso. |
| Titolo e nota `<script>alert(1)</script>`, luogo e URL con virgolette | Escape corretto; build 0, verificatore senza errori. |
| Approvazione di una bozza F17 non pubblicabile | 1, file identico. |
| Approvazione della bozza duplicata delle piante | 1, duplicato elencato, file identico. |
| `scadenze --archivio tests/fixtures/archivio --oggi 2026-11-18` tramite CLI | 0, soltanto casi e e a, una riga ciascuno. |
| Ripetizione di `rinvia --al`, `aggiungi-data`, `ritira` | Entrambe le esecuzioni 0; byte invariati dopo la seconda. |
| Confronto diretto F03, F21, F27 con il documento | Campi controllati coincidenti; note integre e date del riscontro conservate come testo. |
| Logica di monitoraggio | Meta assente e data invalida segnalati; 3 giorni = vecchia, 2 giorni e ieri = fresca, con soglia 2. |

Eseguito anche il blocco shell reale del controllo, sostituendo soltanto il download con una risposta predisposta:

- Pagina fresca: shell 0, `Nessun allarme.`, file degli allarmi vuoto.
- Pagina vecchia: shell 0, messaggio di vecchiaia nel file; il successivo passo YAML è quello che termina con errore.
- Soglia 0, build di oggi: shell 0, nessun allarme.
- URL assente: shell 0, messaggio pertinente nel file.

Limiti ed errori ambientali incontrati:

- Server HTTP locale per provare una risposta 201: `Operation not permitted`; prova non completata.
- `curl -fsS --max-time 15 -w 'HTTP=%{http_code}\n' https://httpbin.org/status/201 -o /tmp/revisione-http201`: uscita 6, `Could not resolve host`, `HTTP=000`.
- API GitHub tramite browser: non accessibili. Le pagine delle release sono invece risultate accessibili e confermano le versioni dichiarate: [checkout v7.0.1](https://github.com/actions/checkout/releases/tag/v7.0.1), [setup-uv v10.3.3](https://github.com/astral-sh/setup-uv/releases/tag/v10.3.3), [upload-pages-artifact v5.0.0](https://github.com/actions/upload-pages-artifact/releases/tag/v5.0.0), [deploy-pages v5.0.1](https://github.com/actions/deploy-pages/releases/tag/v5.0.1).

## 2. Criteri di accettazione

I numeri corrispondono ai prompt originali. “Superato” riguarda il criterio specifico, non certifica l’intero pacchetto.

### Pacchetto 01

| N. | Esito | Prova |
|---:|---|---|
| 1 | superato | Verifica completa: uscita 0. |
| 2 | superato | Validazione fixture al 2026-11-13: 0 errori, uscita 0. |
| 3 | superato | Tutte le 21 directory non valide restituiscono 1, con percorso e campo. |
| 4 | superato | Test byte per byte per tutti gli eventi e le fonti delle fixture. |
| 5 | superato | Artifacts ha `ora_inizio is None`; chiave assente nel file. |
| 6 | superato | Test della selezione: d e bozza esclusi; b doppio e ordinato; g e h come periodi. |
| 7 | non superato | Quattro mutazioni delle regole lasciano verdi tutti i 206 test: D3. |
| 8 | superato | Documento con campi, obbligatorietà, tabelle annidate ed esempio. |
| 9 | superato | ADR-01…ADR-10 presenti con data, decisione, motivo e alternative. |
| 10 | superato | Ricerca nel codice e test dedicato: orologio soltanto in `cli.py`, nessun uso di `locale`. |

### Pacchetto 02

| N. | Esito | Prova |
|---:|---|---|
| 1 | superato | F01…F27 presenti; archivio di produzione valido. |
| 2 | superato | 8 P1, 19 P2; 25 D26, F21 IDX26, F27 R26. |
| 3 | superato | Test campo per campo presente; riscontro indipendente con il documento per F03/F21/F27. |
| 4 | superato | Test parametrizzato sulle 12 combinazioni di regola e adesione. |
| 5 | superato | F17 esclusa inizialmente; due occorrenze quando aderente. |
| 6 | superato | Sospensione F01: periodo escluso, file degli eventi invariati. |
| 7 | superato | Comando richiesto: le esatte otto P1, uscita 1. |
| 8 | superato | Verifica completa: uscita 0. |

### Pacchetto 03

| N. | Esito | Prova |
|---:|---|---|
| 1 | superato | Scenario CLI nuova bozza → approvazione → selezione pubblica. |
| 2 | superato | Nuovo evento senza ora: chiave assente. |
| 3 | superato | Test del diff: cambia soltanto la riga dell’ora. |
| 4 | superato | Annullamento selettivo: stati distinti, entrambe le occorrenze pubblicate. |
| 5 | superato | Rinvio con nuova data: originale rinviata e nuova confermata. |
| 6 | superato | Ritiro esclude l’evento; motivo omesso: uscita 2, file intatto. |
| 7 | non superato | Passa sulle bozze, ma sull’evento F17 già approvato restituisce 0: D6. |
| 8 | superato | Coppia normalizzata segnalata; repliche e occorrenze dello stesso evento escluse. |
| 9 | non superato | Due `nuovo` identici creano due file: D2. Gli altri comandi provati restano idempotenti. |
| 10 | superato | Al 2026-11-18 soltanto a ed e, senza duplicazione di e. |
| 11 | superato | Verifica completa: uscita 0. |

### Pacchetto 04

| N. | Esito | Prova |
|---:|---|---|
| 1 | superato | Home priva di d, bozza e caso i. |
| 2 | superato | Il 15 novembre: 15:30, 17:30, poi Autunno in Piazza senza ora. |
| 3 | superato | Artifacts senza ora; nessun `00:00` introdotto dalla build. |
| 4 | superato | Alcesti e Novembre Patavino soltanto nella sezione periodi. |
| 5 | superato | Annullamento espresso nel testo. |
| 6 | superato | Avviso al 25 novembre, assente al 14. |
| 7 | superato | Script reso come testo; verificatore passa. |
| 8 | superato | Due build: tutti gli 8 file identici. |
| 9 | superato | Snapshot confrontato byte per byte; approvazione di Luca assunta dal contesto fornito. |
| 10 | superato | Verifica completa: uscita 0. |

Questi criteri non coprono adeguatamente il verificatore né la destinazione GitHub Pages: restano D1, D4 e D5.

Controlli manuali di tastiera, lettore di schermo, zoom, contrasto e telefono: non verificabili / non eseguiti, come dichiarato.

### Pacchetto 05

| N. | Esito | Prova |
|---:|---|---|
| 1 | superato | Tre YAML analizzati; `permissions` dichiarate e coerenti con le operazioni. |
| 2 | superato | Ripristino locale completato, uscita 0. |
| 3 | superato | Funzione pura e test: 3 giorni vecchia, ieri fresca; controllati confine, meta assente e data invalida. |
| 4 | superato | Verifica completa: uscita 0. |
| 5 | non verificabile | Nessuna pubblicazione reale su GitHub. |
| 6 | non verificabile | Nessun push invalido provato contro Pages. |
| 7 | non verificabile | Nessun ritorno alla versione precedente online. |
| 8 | non verificabile | Ripristino locale riuscito; nessun secondo remoto configurato da cui ripristinare. |
| 9 | non verificabile | Logica della soglia provata localmente; nessuna issue reale aperta da Actions. |
| 10 | non verificabile | Prova completa da telefono e pubblicazione editoriale non eseguite. |

## 3. Difetti dimostrati, dal più grave

### D1 — La navigazione non rispetta il percorso del repository GitHub Pages

- File: `src/wikimeet/site/templates/base.html:14`, `:16`, `:28`; analogamente `404.html:3` e i ripieghi in `site/build.py`.
- Ingresso: hosting previsto da ADR-06 e `docs/operazioni.md`, per esempio `https://utente.github.io/wikimeet/`.
- Risultato: il link generato `href="/tutti/"` risolve in `https://utente.github.io/tutti/`, anziché `/wikimeet/tutti/`. Anche logo, Fonti, Regole e Chi siamo escono dal percorso del progetto.
- Prova concreta: `urljoin("https://utente.github.io/wikimeet/", "/tutti/")` restituisce `https://utente.github.io/tutti/`.
- Regola violata: compatibilità del sito 04 con l’hosting adottato nel 05. Il verificatore locale dà un falso positivo perché considera la cartella generata come radice del dominio.

### D2 — `nuovo` non è idempotente

- File: `src/wikimeet/cli.py:194`, `:202`, `:261`; test incompleto in `tests/test_commands.py:241`.
- Ingresso, eseguito due volte sul medesimo archivio temporaneo tramite la funzione CLI `main`:

```text
nuovo --fonte F08 --titolo "Prova ripetuta"
      --url https://example.org/prova --data 2026-12-01
      --oggi 2026-11-13 --archivio /tmp/probe-archive
```

- Risultato: entrambe le esecuzioni restituiscono 0, ma producono due bozze: `prova-ripetuta-6xsn.toml` e `prova-ripetuta-k56y.toml`.
- Regola violata: regole comuni del 03 e criterio 9. Il test che si chiama “repeating commands” omette proprio `nuovo`.

### D3 — La suite resta verde dopo la rimozione di quattro vincoli

- File: `tests/test_checks.py:18` e seguenti; controlli interessati in `src/wikimeet/archive/checks.py`.
- Metodo: una mutazione alla volta nella copia, poi `uv run python -m pytest -q`; ripristino del file dopo le prove.

| Controllo disabilitato | Ingresso che dovrebbe essere respinto | Risultato della suite |
|---|---|---|
| Titolo oltre 140, `checks.py:161` | Titolo di 141 caratteri | 206 passed, uscita 0 |
| Ritorni a capo nel titolo, `:169` | Titolo con `\n` | 206 passed, uscita 0 |
| Anno dei periodi, `_check_period` | Periodo nel 2025 | 206 passed, uscita 0 |
| `revisione.il` obbligatorio | Approvato con `da`, senza `il` | 206 passed, uscita 0 |

Mutazioni effettive: condizione del limite massimo sostituita con `False`; condizione dei ritorni a capo sostituita con `False`; `if value.year < MIN_YEAR` sostituito con `if False`; `(review.da is None or review.il is None)` sostituito con `(review.da is None)`.

- Controprova: eliminare “fine senza inizio” oppure il controllo sull’adesione rifiutata produce, ciascuno, 1 failed, 205 passed, uscita 1.
- Regola violata: criterio 01.7 e prescrizione della revisione sui test che devono fallire con implementazione rotta.
- I quattro controlli esistono nel codice attuale: il difetto dimostrato è nella loro protezione mediante test.

### D4 — `verifica-sito` ignora link interni relativi e frammenti inesistenti

- File: `src/wikimeet/site/verify.py:143`.
- Ingressi aggiunti separatamente alla home:

```html
<a href="manca.html">Rotto</a>
<a href="#inesistente">Rotto</a>
```

- Risultato: in entrambi i casi `verify_site(...) == []`; la CLI stampa `sito valido` e restituisce 0.
- Causa: il controllo prende in considerazione soltanto gli URL che iniziano con `/`; non verifica le destinazioni dei frammenti.
- Regola violata: controllo 04.3, ogni collegamento interno deve avere una destinazione valida.

### D5 — Il controllo HTML non esamina ogni pagina e può perdere elementi strutturali

- File: `src/wikimeet/site/verify.py:15`, `:74`, `:178`.
- Primo ingresso: aggiunta di `extra.html` contenente `<script>alert(1)</script>`.
- Risultato: `sito valido`, uscita 0. La pagina è ignorata perché non compare nell’elenco fisso `PAGES`.
- Secondo ingresso: aggiunta di `<h1/>` nella home, che possiede già un h1.
- Risultato: ancora `sito valido`, uscita 0. Il gestore dei tag autochiusi non aggiorna l’elenco dei titoli né applica la stessa verifica strutturale.
- Regole violate: controlli 04.1, 04.2 e 04.5: ogni pagina, assenza di script, un solo h1 e HTML controllato.
- Controprove riuscite: `<div>` non chiuso, salto da h2 a h4 e `<time>` senza `datetime` vengono invece rilevati.

### D6 — `approva` salta i controlli se trova già lo stato approvato

- File: `src/wikimeet/cli.py:383`.
- Ingresso: `approva il-pasto-piu-importante-della-giornata-q9r2 --da luca --archivio … --oggi 2026-11-13`, sulle fixture originali.
- Risultato: 0, `evento già approvato`, benché F17 sia non pubblicabile.
- Regola violata: descrizione di `approva`, criterio 03.7 e promessa della guida del curatore.
- Portata: il file resta intatto e `published_items` continua correttamente a escluderlo. È un falso successo del comando, non una pubblicazione indebita dimostrata.
- La stessa approvazione eseguita dopo aver impostato la scheda a bozza restituisce correttamente 1, senza cambiare byte.

### D7 — Il modello accetta un nome di chiave non previsto dall’archivio

- File: `src/wikimeet/archive/models.py:136`; configurazione analoga in `Source`.
- Ingresso: nella fixture Artifacts, sostituzione di `schema = 1` con `schema_version = 1`.
- Risultato: validazione 0, `0 errori, 3 avvisi`; la riscrittura rinomina la chiave in `schema`, quindi i byte cambiano.
- Causa: `populate_by_name=True` rende accettabile il nome interno del campo oltre all’alias.
- Regola violata: 01, errore 1; `CLAUDE.md`, chiave sconosciuta sempre rifiutata. Il semplice `extra="forbid"` non protegge questo caso.

## 4. Dubbi non dimostrati e rischi separati

- **HTTP diverso da 200:** `controllo.yml:45` usa il successo di `curl -f` come equivalente di HTTP 200. Sospetto che una risposta 201 o un reindirizzamento possa sfuggire al controllo richiesto. Riproduzione HTTP non completata: socket locale vietato e DNS esterno indisponibile. Resta un dubbio.
- **Issue duplicate per concorrenza:** ricerca dell’issue e creazione sono operazioni separate, senza `concurrency` nel controllo. Due esecuzioni simultanee potrebbero crearne due. Nessuna prova concorrente su GitHub eseguita.
- **Freschezza delle occorrenze:** inserire `<time datetime="2026-11-12">Evento passato</time>` senza classe `data-evento` passa il verificatore. La build normale assegna la classe corretta; resta una verifica dipendente da una convenzione, non una prova generale del contenuto.
- **CSP:** la CSP generata coincide con quella richiesta. Alterarla rendendola permissiva non viene segnalato da `verifica-sito`; non è considerato un difetto autonomo dei sette controlli, che non richiedono esplicitamente di validare la CSP.
- **Importer:** nessuna perdita trovata in F03, F21, F27. Il default `su_adesione` è deliberato e prudenziale, ma rilanciare l’importazione sulla destinazione predefinita sovrascrive la politica attuale. Il test “tutte aperte” lo intercetta nella verifica completa; `verifica --solo-contenuti` accetta invece quella politica come valida.
- **Accessibilità:** struttura, focus, tema scuro e stampa sono presenti. Nessuna certificazione WCAG completa senza le prove manuali dichiarate mancanti.

Non sono considerati difetti le 27 fonti aperte, il serializzatore manuale, i segnaposto, l’assenza di remoto o le prove GitHub e manuali già dichiarate non eseguite. ADR-06 è marcata adottata; la deroga sulle fonti è documentata in ADR-11.

## 5. Giudizio per pacchetto

| Pacchetto | Giudizio | Motivo |
|---|---|---|
| 01 | pronto dopo correzioni minori | Vincoli attuali generalmente funzionanti; correggere chiave alternativa accettata e lacune dimostrate nei test. |
| 02 | pronto | Registro e selezione verificati; rischio di reimportazione da mantenere esplicito. |
| 03 | pronto dopo correzioni minori | Correggere idempotenza di `nuovo` e falso successo di `approva`. |
| 04 | da rifare in parte | Rafforzare il verificatore e rendere i collegamenti compatibili con il percorso di pubblicazione. |
| 05 | pronto dopo correzioni minori, per la parte locale | Ripristino e logica locale funzionano; resta l’incompatibilità con Pages del sito generato. Criteri 5–10 non verificabili. |

Il passaggio a pubblicazione richiede prima la correzione dei collegamenti GitHub Pages e dei controlli che oggi dichiarano valido un sito alterato.
