# Revisione autonoma del 2026-11-13

Mandato: lavorare in profondità sui pacchetti 01–05 senza decisioni di
prodotto. Metodo: mutation testing sistematico, audit di sicurezza e
portabilità, accessibilità statica, stress test, coerenza della documentazione.
Nessun push, nessun deploy, nessuna modifica alle regole di pubblicazione.

## 1. Mutation testing

Sessanta mutazioni applicate una alla volta su una copia pulita del repository
(`/tmp`), con la suite eseguita dopo ciascuna. Dopo le correzioni:

- **60 intercettate, 0 sopravvissute, 0 non applicate.**
- Nove lacune trovate e chiuse con test: avviso dei 18 mesi su un'occorrenza;
  id della fonte del registro; periodo concluso escluso dalla bacheca; salto
  di livelli nei titoli; date delle occorrenze nell'HTML; collegamenti senza
  testo; immagini remote; elementi `link`; attributi `on…`.
- Le quattro mutazioni che Codex aveva usato come prova (titolo lungo, ritorno
  a capo, anno del periodo, `revisione.il`) ora fanno fallire la suite.

## 2. Sicurezza

- **Iniezione di opzioni in `git clone`**: una sorgente che inizia con `-`
  poteva essere letta come opzione. Corretto con `git clone -- <sorgente>`;
  test su `clone_command`.
- **Iniezione di opzioni in `curl`**: stesso problema nel controllo periodico;
  corretto con `--` prima dell'URL; test sul workflow.
- **URL non http(s)**: un `javascript:` nell'archivio viene rifiutato da
  `wm valida` e da `wm costruisci`; test dedicato.
- **Escape HTML**: un titolo con virgolette e `<img>` compare come testo e il
  sito resta valido; test dedicato.
- **Esecuzione di comandi**: nessun `shell=True`, `os.system`, `eval` o `exec`
  nel codice del prodotto; i comandi esterni usano liste di argomenti.
- **Segreti**: nessuno nei workflow o nel repository; i test lo verificano.
- **File**: tutte le letture hanno `encoding="utf-8"`, tutte le scritture
  hanno `newline="\n"`.

## 3. Portabilità

- Nessun uso di `os.sep`, `os.linesep` o `locale`; `strftime` solo per ore
  numeriche `%H:%M`; giorni e mesi da tabelle interne.
- Orologio e `zoneinfo` confinati in `cli.py` (test esistente).
- **«Oggi» nel fuso del progetto.** Tutti i comandi che non ricevono `--oggi`
  usano ora `Europe/Rome`, non il fuso della macchina. Prima, in CI (UTC), una
  fonte controllata a Roma dopo la mezzanotte poteva risultare «controllata nel
  futuro» e far fallire la validazione. Corretto con `_today()` in `cli.py`.
- **Console Windows.** Rimossa la freccia `→` dai messaggi di `wm mostra`:
  è fuori dalla codifica cp1252, che può essere usata quando l'output è
  rediretto. Un test scansiona `src/` e `tools/` per caratteri non
  rappresentabili.
- `pathlib` in tutto il codice; comandi esterni senza shell.
- **Windows non eseguito**: resta la verifica manuale su PowerShell 5.1.

## 4. Accessibilità statica

Contrasto WCAG calcolato sui colori reali del foglio di stile:

| Tema | Coppia peggiore | Rapporto |
|---|---|---:|
| Chiaro | testo tenue su sfondo | 6,36:1 |
| Scuro | allarme su sfondo | 8,11:1 |

Tutte le coppie superano 4,5:1; il minimo è 6,36:1. Aggiunti test che
ricalcolano il contrasto e verificano focus visibile, tema scuro, stampa,
link sottolineati e testo base di 1 rem.

## 5. Stress test

Archivio temporaneo con 1.000 eventi:

| Operazione | Tempo |
|---|---:|
| Scrittura dei file | 0,11 s |
| Caricamento | 0,14 s |
| `find_duplicates` | 0,56 s (740 coppie sospette, per ora/luogo ripetuti) |
| Build del sito | 0,22 s |
| Home | 222.852 byte grezzi, 9.586 byte gzip |

Nessun problema per la fase 1. Il confronto dei duplicati è quadratico: a
5.000 eventi sarebbe nell'ordine dei secondi, non dei minuti.

## 6. Documentazione e workflow

- Test che ogni comando `wm …` citato in `CLAUDE.md`, `README.md`,
  `docs/guida-curatore.md` e `docs/operazioni.md` esista davvero.
- Test che gli orari di `docs/operazioni.md` corrispondano ai cron dei
  workflow.
- `bash -n` su ogni blocco `run:` dei tre workflow (saltato dove bash non è
  disponibile).
- Test del parser del registro: documento reale con 27 fonti, tabella
  incompleta, scheda fuori sezione, documento vuoto.
- `uv run wm verifica` eseguito dopo ogni blocco.

## 7. Difetto nuovo trovato in questa revisione

**Pagina 404 con link relativi.** GitHub Pages serve `404.html` per qualunque
percorso mancante, anche a profondità diverse: in quel contesto `./` non porta
alla radice del sito. La pagina 404 ora usa `config.url_base` per i
collegamenti; le altre pagine restano relative. Aggiunto test.

## 8. Rischi residui

- Criteri 5–10 del pacchetto 05: richiedono GitHub e le impostazioni di Luca.
- Controlli manuali di accessibilità (tastiera, lettore di schermo, zoom 200%,
  contrasto reale, telefono) non eseguiti.
- Windows/PowerShell non eseguito.
- La CSP non è validata automaticamente: non è uno dei sette controlli.
- `wm costruisci` non svuota la cartella di uscita: un file vecchio può
  restare in `dist/`. In CI la cartella è nuova; in locale va controllata.
- L'importer ha ancora il default `su_adesione`; il test sulla politica
  «tutte aperte» protegge la produzione, non l'uso manuale del comando.
