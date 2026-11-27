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

## Raccogliere le pagine di una fonte

`wm raccogli` salva in `data/snapshot/<fonte>/<data>/` (solo sul tuo PC, non nel repository) la pagina elenco, le pagine evento e, per ognuna, la pagina originale dell'organizzatore. Non crea bozze e non interpreta date o luoghi: serve a guardare e a preparare il lavoro.

```
uv run wm raccogli F02 --url https://www.turismopadova.it/eventi/ --max-pagine 5
uv run wm raccogli F27 --file pagina-elenco.html --pagine-evento cartella-delle-pagine
```

- **Fonti solo manuali** (`[domini] solo_manuale` in `raccolta.toml`): lo strumento non le contatta mai. Salvi tu le pagine dal browser («Salva pagina con nome»), e lo strumento le legge dai file, riconoscendole dall'indirizzo che dichiarano (`canonical`). Se manca una pagina evento, il rapporto la elenca in «Da salvare a mano».
- **Altri siti:** recupero in rete con le regole del progetto: `robots.txt` rispettato, almeno 5 secondi fra due richieste allo stesso sito, tetto di pagine con `--max-pagine`.
- **Frasi da escludere:** si aggiungono in `raccolta.toml` (`[escludi] frasi`, oppure `escludi` della singola fonte). Se una frase compare in una pagina, il blocco più piccolo che la contiene (paragrafo, voce di elenco, riquadro) esce dal testo e dai link salvati. La copia `.html` resta intatta, così puoi rifare l'estrazione.
- **Come controllare:** apri `rapporto.md` (che cosa è stato salvato, rifiutato, da salvare a mano, quali richieste di rete sono state fatte, quanti blocchi ha tolto ogni frase) e, per una pagina evento, il suo `.json`: `candidati_originale` mostra i link considerati con punteggio e motivo.
- `--a-secco` non scrive file ma stampa il rapporto; le richieste di rete avvengono comunque.

## Bozze dagli eventi salvati

`wm bozza-da-raccolta` legge un evento già salvato dalla raccolta e crea una bozza copiando solo i fatti presenti nei dati strutturati: titolo, data, ora, nome e indirizzo del luogo, comune e link. Non inventa valori: se un dato manca, il campo resta assente.

```
uv run wm bozza-da-raccolta F27 degustazione-evino-selvazzano-ca-del-ge-27-novembre-2026 --oggi 2026-11-27
uv run wm bozza-da-raccolta F27 <slug> --data 2026-11-27 --a-secco
```

- Si usa per l'aggregatore quando la pagina dell'organizzatore non è leggibile (ADR-19): `tipo_url = "aggregatore"` e nota di provenienza automatica (massimo 160 caratteri).
- Se una pagina dell'organizzatore è stata letta, il comando rifiuta perché quella pagina va usata come fonte.
- Rifiuta gli eventi già trascorsi e le bozze sospette duplicate; non approva e non sovrascrive mai una scheda esistente.
- Se il titolo è un titolo di giornale (oltre 140 caratteri, oppure con una separazione «testo: sottotitolo»), il comando si ferma e chiede `--titolo "..."`.

`wm bozza-da-originale` legge la pagina dell'organizzatore già salvata dalla raccolta e ne ricava una bozza. Non fa richieste di rete e non approva.

```
uv run wm bozza-da-originale F27 <slug> --data 2026-11-27
uv run wm bozza-da-originale F27 <slug> --data 2026-11-27 --a-secco --titolo "Titolo vero"
```

- Prende la pagina originale con il punteggio più alto; a parità si ferma e le elenca.
- Usa i dati strutturati `Event` se ci sono, altrimenti solo le etichette della pagina («Quando», «Dove», «Ore») e le date scritte per esteso.
- Confronta la data con quella dell'aggregatore: se non coincidono si ferma e le mostra entrambe.
- Un campo ambiguo resta assente e viene elencato nei «campi mancanti»; se manca l'orario lo ricorda prima dell'approvazione.
- Pagine di biglietteria o social (Eventbrite, Facebook, …) non sono ammesse come fonte.

## Bozze da una fonte salvata

`wm bozza-da-fonte` legge le pagine già salvate di una fonte (F01, F05, F10, F11) e crea le bozze che il suo parser riconosce. Non fa richieste di rete e non approva.

```
uv run wm bozza-da-fonte F11 --oggi 2026-11-27
uv run wm bozza-da-fonte F01 --data 2026-11-27 --a-secco --limite 20
```

- **F11:** una scheda per film, una occorrenza per proiezione futura.
- **F01:** date con giorno della settimana; l'anno si ricava solo dal giorno (mai dal titolo o dall'URL). Le occorrenze passate si scartano.
- **F05:** data dalla etichetta «GIORNO», orario da «ORARIO», luogo da «LUOGO».
- **F10:** crea occorrenze solo se il blocco «ORARI» lega ogni riga di orari a una data; altrimenti rifiuta il film con «date degli orari non leggibili».
- Rifiuta date non leggibili, titoli di giornale (tranne F11), eventi passati e duplicati; non sovrascrive mai una scheda esistente.

Il JSON del Cinema Rex si salva con `wm raccogli --json CinemaRex` (indirizzo in `raccolta.toml`, `[json_fonti.CinemaRex]`); con `--a-secco` stampa i candidati senza scrivere.

```
uv run wm raccogli --json CinemaRex --oggi 2026-11-27 --a-secco
```
