# 03 · Inserimento e revisione manuale

Microprogetto: **C5** inserimento e revisione manuale
Dipende da: 01, 02. Segui il protocollo di lavoro di `CLAUDE.md`.

## Contesto

Nella fase 1 gli eventi si inseriscono e si verificano a mano. Chi cura la bacheca deve poter creare una bozza, approvarla, correggere un orario, registrare un annullamento o un rinvio e ritirare una scheda su richiesta, senza conoscere lo schema a memoria. Lo stesso flusso servirà alle bozze importate in fase 3.

Misura del successo: correggere un orario o registrare una cancellazione richiede un comando, oppure una modifica al file seguita da `wm valida`.

## Risultato atteso

Comandi in `src/wikimeet/cli.py`, con la logica in `src/wikimeet/archive/` (funzioni pure che ricevono e restituiscono modelli; la scrittura su disco sta in `store.py`). Più `docs/guida-curatore.md`.

Regole comuni a tutti i comandi:

- scrivono sempre in forma canonica e rivalidano il file prima di salvarlo;
- accettano `--archivio` e, se dipendono dalla data, `--oggi`;
- sono idempotenti: ripetere un comando già applicato non cambia il file e termina con 0;
- non usano editor, pager o colori obbligatori; funzionano in PowerShell 5.1;
- i commenti nei file TOML non vengono conservati: per gli appunti c'è `nota_interna`.

## Comandi

| Comando | Effetto |
|---|---|
| `wm nuovo --fonte Fnn --titolo "…" --url https://… [--data AAAA-MM-GG] [--ora HH:MM] [--fine HH:MM] [--dal … --al …] [--luogo "…"] [--comune "…"] [--zona "…"] [--categoria …] [--nota "…"]` | Crea una **bozza** e stampa il percorso. Se mancano argomenti obbligatori e il terminale è interattivo, li chiede con `input()`. `--data` e `--dal/--al` sono alternativi. Un'ora non indicata resta assente. |
| `wm aggiungi-data <id> --data … [--ora …] [--fine …]` | Aggiunge un'occorrenza con il prossimo `id` libero (`o1`, `o2`, …; un `id` non si riusa). |
| `wm bozze` | Elenca le bozze: id, titolo, prima data, fonte. |
| `wm mostra <id>` | Stampa la riga come apparirà in bacheca e, sotto, tutti i campi. |
| `wm approva <id> --da NOME` | Controlla validità, pubblicabilità della fonte e possibili duplicati; poi imposta `approvato`, `da`, `il`. Se la fonte non è pubblicabile rifiuta e spiega perché. Se trova possibili duplicati li elenca e chiede `--conferma`. |
| `wm orario <id> --occorrenza oN --ora HH:MM [--fine HH:MM]` | Corregge l'orario. `--senza-ora` lo rimuove. |
| `wm annulla <id> [--occorrenza oN] [--nota "…"]` | Imposta `annullato` sull'occorrenza indicata, o su tutte, o sul periodo. |
| `wm rinvia <id> --occorrenza oN [--al AAAA-MM-GG] [--ora HH:MM] [--nota "…"]` | Imposta `rinviato` sull'occorrenza. Se `--al` è presente aggiunge la nuova occorrenza nello stesso evento, così il rinvio conserva il legame con l'appuntamento originale. |
| `wm ritira <id> --da NOME --motivo "…"` | Imposta `ritirato`: la scheda resta nell'archivio e non si pubblica più. |
| `wm controllato <id>` | Imposta `fonte.controllato_il` a oggi, dopo una verifica reale sulla pagina della fonte. |
| `wm duplicati [<id>]` | Elenca le coppie sospette. |
| `wm scadenze [--entro N] [--piu-vecchi-di M]` | Eventi approvati con un'occorrenza entro N giorni (predefinito 3) e controllo più vecchio di M giorni (predefinito 4): la lista di ciò che va ricontrollato prima della data. Per i periodi conta la data `dal`. |

## Possibili duplicati

Funzione pura e deterministica, senza modelli linguistici. Due eventi sono una coppia sospetta se hanno un'occorrenza nella stessa data e almeno una di queste condizioni:

- stesso `fonte.url`;
- titoli uguali dopo la normalizzazione (minuscole, senza accenti né punteggiatura, spazi compressi);
- stesso orario di inizio e stesso `luogo.nome` normalizzato.

Non sono duplicati: due occorrenze dello stesso evento; due eventi con lo stesso titolo in date diverse (sono repliche). Il comando segnala soltanto: nessuna unione automatica.

## Guida del curatore

`docs/guida-curatore.md`, una pagina, con:

1. la routine proposta dal registro: fonti P1 due volte a settimana (`wm fonti --da-controllare`), eventi vicini alla data (`wm scadenze`);
2. i sei gesti: nuova bozza, approvazione, correzione dell'orario, annullamento, rinvio, ritiro su richiesta;
3. che cosa non fare: non aggiornare `controllato_il` senza aver guardato la fonte; non copiare descrizioni; non indovinare orari;
4. le condizioni essenziali (prenotazione, tessera, età, destinatari): finché non esiste la tabella `condizioni` del pacchetto 06 si scrivono nella `nota`, con le parole della fonte.

## Fuori ambito

Interfaccia web o modulo di inserimento. Unione dei duplicati (pacchetto 10). Qualunque importazione.

## Criteri di accettazione

Test di scenario su un archivio temporaneo, eseguiti attraverso la funzione d'ingresso della CLI:

1. `nuovo` → `approva` → l'evento compare in `published_items`.
2. `nuovo` senza `--ora` produce un file senza `ora_inizio`.
3. `orario` cambia l'ora e nient'altro: il diff del file tocca una riga.
4. `annulla` su una di due occorrenze lascia l'altra `confermato`; entrambe restano in `published_items` con il proprio stato.
5. `rinvia --al` produce un'occorrenza `rinviato` e una nuova `confermato` nello stesso file.
6. `ritira` toglie l'evento da `published_items`; senza `--motivo` il comando fallisce.
7. `approva` su un evento della fonte F17 non pubblicabile termina con 1 e non modifica il file.
8. `duplicati` segnala una coppia costruita apposta (stessa data, titolo con maiuscole e accenti diversi) e **non** segnala le due occorrenze del caso b né due repliche in date diverse.
9. Ogni comando ripetuto due volte lascia il file identico.
10. `wm scadenze --oggi 2026-11-18` sulle fixture (tutte controllate il 2026-11-13) elenca i casi a ed e, e nessun altro.
11. `uv run wm verifica` termina con 0.

## Fermati e chiedi se

- un comando richiederebbe di cambiare lo schema del pacchetto 01;
- ritieni utile un comando non elencato: proponilo nel rapporto, non aggiungerlo.
