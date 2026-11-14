# Guida del curatore

Versione 1 · 13 novembre 2026

La bacheca si cura con pochi gesti, sempre da terminale, nella cartella del progetto. Ogni comando scrive i file in forma canonica e li rivalida prima di salvarli; se qualcosa non va, non tocca nulla e spiega il campo.

Gli identificatori degli eventi negli esempi sono quelli delle fixture di prova; nell'archivio vero vanno sostituiti con il proprio.

## La routine

1. **Due volte a settimana, le fonti P1.** `uv run wm fonti --da-controllare` elenca le fonti prioritarie che non si controllano da più di quattro giorni e termina con codice 1 se ce ne sono. Dopo aver davvero guardato la pagina, `uv run wm fonte-controllata F01` registra la data.
2. **Gli eventi vicini alla data.** `uv run wm scadenze` elenca gli eventi approvati con un appuntamento entro tre giorni e il controllo della pagina più vecchio di quattro. È la lista di ciò che va ricontrollato prima che accada.
3. **Le bozze in attesa.** `uv run wm bozze` mostra ciò che aspetta una revisione.

## I sei gesti

### 1. Nuova bozza

```bash
uv run wm nuovo --fonte F08 --titolo "Le piante non sono animali verdi" \
  --url https://ortobotanico1545.it/eventi/le-piante-non-sono-animali-verdi/ \
  --data 2026-11-20 --ora 18:00 --fine 19:30 \
  --luogo "Orto botanico" --comune "Padova" --categoria incontri
```

`--data` e `--ora` sono alternativi a `--dal`/`--al` per un periodo. Se manca un argomento obbligatorio e il terminale è interattivo, il comando lo chiede. La bozza nasce con `revisione.stato = "bozza"` e non si pubblica.

### 2. Approvazione

```bash
uv run wm approva le-piante-non-sono-animali-verdi-a1b2 --da luca
```

Il comando controlla la validità, che la fonte sia pubblicabile e che non ci siano possibili duplicati. Se trova duplicati li elenca e chiede `--conferma`. Se la fonte non è pubblicabile rifiuta e spiega perché.

### 3. Correzione dell'orario

```bash
uv run wm orario le-piante-non-sono-animali-verdi-a1b2 --occorrenza o1 --ora 19:00
uv run wm orario le-piante-non-sono-animali-verdi-a1b2 --occorrenza o1 --senza-ora
```

`--ora` cambia solo l'inizio; `--fine`, se indicato, cambia anche la fine; `--senza-ora` rimuove entrambe. Un'ora non indicata resta assente: non si inventa.

### 4. Annullamento

```bash
uv run wm annulla le-piante-non-sono-animali-verdi-a1b2 --occorrenza o1 --nota "Annullato dall'organizzatore"
```

Senza `--occorrenza` annulla tutte le occorrenze, o il periodo. L'evento resta in bacheca fino alla sua data, con lo stato scritto a parole.

### 5. Rinvio

```bash
uv run wm rinvia le-piante-non-sono-animali-verdi-a1b2 --occorrenza o1 --al 2026-11-27 --ora 18:00 --nota "Rinviato per maltempo"
```

L'occorrenza originale diventa `rinviato`; con `--al` se ne aggiunge una nuova `confermato` nello stesso evento, così il legame con l'appuntamento originale resta.

### 6. Ritiro su richiesta

```bash
uv run wm ritira le-piante-non-sono-animali-verdi-a1b2 --da luca --motivo "Richiesta dell'organizzatore"
```

La scheda resta nell'archivio e non si pubblica più.

## Cosa non fare

- **Non aggiornare `controllato_il` senza aver guardato la fonte.** `wm controllato <id>` e `wm fonte-controllata Fnn` registrano un controllo reale, non un promemoria.
- **Non copiare descrizioni, immagini o programmi.** Si raccolgono fatti essenziali e il link alla fonte.
- **Non indovinare orari, luoghi o condizioni.** Se la fonte non li dichiara, il campo resta assente.
- **Non annullare un evento perché la pagina è sparita.** Una pagina mancante è un problema di disponibilità, non una cancellazione.

## Condizioni d'ingresso

Finché non esiste la tabella `condizioni` del pacchetto 06, prenotazione, tessera, fascia d'età e destinatari si scrivono nella `nota`, con le parole della fonte. La nota è pubblica e ha un limite di 160 caratteri.

Un evento riservato ai soci si pubblica se l'associazione lo pubblicizza sul proprio sito: la condizione si scrive nella `nota` (decisione ADR-12).

## Su Windows

Gli esempi con la barra rovesciata a fine riga valgono per bash. In PowerShell scrivi il comando su una riga sola, oppure sostituisci `\` con l'accento grave `` ` ``.

## Duplicati

`uv run wm duplicati` elenca le coppie sospette: stessa data e stesso URL, oppure titolo uguale dopo la normalizzazione, oppure stessa ora e stesso luogo. Non unisce nulla: la decisione è del curatore.
