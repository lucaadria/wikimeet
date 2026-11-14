# Modello dati dell'evento

Versione 1 · 13 novembre 2026

Ogni evento è un file TOML in `archivio/eventi/AAAA/<id>.toml`. La cartella `AAAA` è solo organizzativa: il caricamento legge `archivio/eventi/**/*.toml`. Il nome del file coincide con `id`.

Le date e le ore sono stringhe nella forma canonica `AAAA-MM-GG` e `HH:MM`. In lettura sono accettate anche date e ore native di TOML; in scrittura si usa sempre la forma canonica. Un dato sconosciuto resta assente: non esistono valori di ripiego come la mezzanotte o il comune «Padova».

Una chiave non prevista è un errore, a qualunque livello. L'ordine delle chiavi nella scrittura canonica è quello di questo documento.

## Campi dell'evento

| Campo | Obbligatorio | Descrizione |
|---|---|---|
| `schema` | no (predefinito `1`) | Versione dello schema del file. |
| `id` | sì | Identificatore immutabile, uguale al nome del file. Minuscole, cifre e trattini singoli: `^[a-z0-9]+(-[a-z0-9]+)*$`. |
| `tipo` | sì | `ufficiale` oppure `ritrovo`. `ritrovo` è riservato alla fase 5 e oggi è rifiutato. |
| `titolo` | sì | Da 3 a 140 caratteri, senza ritorni a capo. |
| `categoria` | no | Uno degli `id` di `archivio/categorie.toml`. |
| `organizzatore` | no | Nome dell'organizzatore come dichiarato dalla fonte. |
| `rassegna` | no | Nome della rassegna di cui l'evento fa parte. |
| `nota` | no | Nota pubblica scritta dal curatore, massimo 160 caratteri. |
| `nota_interna` | no | Nota di lavoro, mai pubblicata. |
| `[luogo]` | no | Luogo dello svolgimento. Se manca, il campo non si scrive. |
| `[fonte]` | sì | Fonte ufficiale dell'evento. |
| `[revisione]` | sì | Stato di revisione dell'evento. |
| `[[occorrenze]]` | una o più, in alternativa a `[periodo]` | Singole date documentate. |
| `[periodo]` | in alternativa a `[[occorrenze]]` | Intervallo documentato di una mostra o rassegna. |

Non possono essere presenti insieme `[[occorrenze]]` e `[periodo]`, e nemmeno mancare entrambi.

## `[luogo]`

Ogni campo è facoltativo; si scrivono solo quelli dichiarati dalla fonte.

| Campo | Descrizione |
|---|---|
| `nome` | Nome della sede, per esempio «Cinema Lux». |
| `indirizzo` | Indirizzo dello svolgimento. |
| `comune` | Comune dello svolgimento. |
| `zona` | Quartiere o zona, quando la fonte la dichiara. |

Il luogo è dove si svolge l'evento, non la sede o la segreteria dell'organizzatore.

## `[fonte]`

| Campo | Obbligatorio | Descrizione |
|---|---|---|
| `id` | sì | Codice della fonte nel registro, nella forma `F` seguita da due cifre (`F01`, `F22`). |
| `url` | sì | Pagina dell'evento, assoluta e `http(s)`. Non il calendario generale. |
| `tipo_url` | sì | `organizzatore`, `sede` oppure `aggregatore`. |
| `controllato_il` | sì | Data dell'ultimo controllo reale, non successiva a oggi. |

## `[revisione]`

| Campo | Obbligatorio | Descrizione |
|---|---|---|
| `stato` | sì | `bozza`, `approvato` oppure `ritirato`. |
| `da` | con `approvato` e `ritirato` | Chi ha fatto la revisione. |
| `il` | con `approvato` e `ritirato` | Data della revisione, in forma canonica. |
| `motivo` | con `ritirato` | Motivo del ritiro. |

Lo stato di revisione è distinto dallo stato dell'evento: una cosa è «l'abbiamo verificato?», un'altra è «si tiene?».

## `[[occorrenze]]`

| Campo | Obbligatorio | Descrizione |
|---|---|---|
| `id` | sì | Identificatore dell'occorrenza nella forma `o` seguita da cifre (`o1`, `o2`), unico nell'evento. |
| `data` | sì | Data dello svolgimento, non inferiore al 2026. |
| `ora_inizio` | no | Ora di inizio `HH:MM`. Se è sconosciuta, la chiave non si scrive. |
| `ora_fine` | no | Ora di fine `HH:MM`; richiede `ora_inizio`. |
| `tutto_il_giorno` | no | `true` solo se la fonte dichiara che l'evento occupa l'intera giornata; incompatibile con le ore. |
| `stato` | no (predefinito `confermato`) | `confermato`, `annullato` oppure `rinviato`. |
| `nota_stato` | no | Nota che accompagna lo stato dell'occorrenza. |

Una rassegna o un periodo non generano un'occorrenza per ogni giorno: si registrano solo le date documentate.

## `[periodo]`

| Campo | Obbligatorio | Descrizione |
|---|---|---|
| `dal` | sì | Primo giorno del periodo, non successivo ad `al`. |
| `al` | sì | Ultimo giorno del periodo. |
| `stato` | no (predefinito `confermato`) | `confermato`, `annullato` oppure `rinviato`. |
| `nota_stato` | no | Nota che accompagna lo stato del periodo. |

## Esempio completo

```toml
schema = 1
id = "minnie-e-moskowitz-k7qd"
tipo = "ufficiale"
titolo = "Minnie e Moskowitz"
categoria = "cinema"
nota = "Versione originale sottotitolata."

[luogo]
nome = "Cinema Lux"
comune = "Padova"

[fonte]
id = "F11"
url = "https://www.movieconnection.it/proiezione/minnie-e-moskowitz-john-cassavetes-usa-1971-114-vos/"
tipo_url = "organizzatore"
controllato_il = "2026-11-13"

[revisione]
stato = "approvato"
da = "luca"
il = "2026-11-13"

[[occorrenze]]
id = "o1"
data = "2026-11-12"
ora_inizio = "20:30"
stato = "confermato"
```

## Avvisi

Non bloccano la validazione, ma sono utili alla cura:

- data oltre 18 mesi da «oggi»;
- `ora_fine` precedente a `ora_inizio` (può essere un evento che supera la mezzanotte);
- `luogo` del tutto assente in un evento approvato;
- evento approvato la cui fonte non è pubblicabile.

`wm valida --rigoroso` tratta gli avvisi come errori.

## Registro delle fonti

Ogni fonte è un file TOML in `archivio/fonti/Fnn.toml`; il nome del file coincide con `id`. Dopo l'importazione dal registro Markdown questi file sono la versione di riferimento: `docs/riferimenti/registro-fonti.md` resta come storia.

| Campo | Obbligatorio | Descrizione |
|---|---|---|
| `schema` | no (predefinito `1`) | Versione dello schema del file. |
| `id` | sì | Codice nella forma `F` seguita da due cifre (`F01`, `F27`). |
| `nome` | sì | Nome della fonte come nel registro. |
| `url` | sì | Pagina di accesso al calendario. |
| `curatore` | sì | Chi cura la fonte, come dichiarato. |
| `copertura` | sì | Territorio e temi coperti. |
| `gruppo` | sì | Titolo della sezione del registro. |
| `priorita` | sì | `P1` oppure `P2`. |
| `verifica` | sì | `D26`, `IDX26` oppure `R26`. |
| `raccolta` | sì | Modalità di raccolta proposta. |
| `note` | sì | Paragrafo di note della scheda. |
| `ultimo_controllo` | sì | Data dell'ultimo controllo reale. La cambia solo `wm fonte-controllata`. |
| `[contatto]` | sì | Recapiti pubblici. |
| `[riscontro]` | sì | Prova dell'attività della fonte. |
| `[pubblicazione]` | sì | Preferenza di pubblicazione. |

### `[contatto]`

| Campo | Obbligatorio | Descrizione |
|---|---|---|
| `testo` | sì | Recapiti pubblici così come scritti. |
| `pagina` | no | Pagina di riferimento dei recapiti. |

### `[riscontro]`

| Campo | Obbligatorio | Descrizione |
|---|---|---|
| `titolo` | sì | Titolo dell'evento usato come prova. |
| `url` | sì | Pagina del riscontro. |
| `quando` | sì | Data o periodo, testo del registro non interpretato. |

### `[pubblicazione]`

| Campo | Obbligatorio | Descrizione |
|---|---|---|
| `regola` | sì | `aperta`, `su_adesione` oppure `sospesa`. |
| `adesione` | sì | `non_contattata`, `contattata`, `aderente` oppure `rifiutata`. |
| `limiti` | no | Che cosa l'organizzatore chiede di non diffondere. |
| `referente` | no | Persona o ufficio di riferimento. |
| `aggiornato_il` | sì | Data dell'ultima modifica della preferenza. |

Una fonte è **pubblicabile** se `regola = "aperta"`, oppure se `regola = "su_adesione"` e `adesione = "aderente"`. Con `regola = "sospesa"` non lo è mai. Un'adesione `rifiutata` non è mai pubblicabile, nemmeno con regola aperta.

`published_items` esclude gli eventi delle fonti non pubblicabili: la sospensione ha effetto al build successivo senza toccare i file degli eventi. `wm valida` segnala come errore un evento la cui fonte non esiste in `archivio/fonti/`, e come errore un'adesione `rifiutata` con regola diversa da `sospesa`.

### Esempio

```toml
schema = 1
id = "F01"
nome = "Padova Cultura"
url = "https://padovacultura.padovanet.it/it/calendar"
curatore = "Comune di Padova – Settore Cultura e Turismo"
copertura = "Padova città; mostre, incontri, teatro, musica e rassegne."
gruppo = "Calendari territoriali e reti di promozione"
priorita = "P1"
verifica = "D26"
raccolta = "Calendario HTML → schede dei singoli eventi; allegati PDF quando presenti."
note = "Fonte trasversale per il primo elenco cittadino. Una rassegna può contenere appuntamenti in date e luoghi differenti: non trasformarla in un evento quotidiano."
ultimo_controllo = "2026-11-13"

[contatto]
testo = "comunicazione.cultura@comune.padova.it"
pagina = "https://padovacultura.padovanet.it/it/content/informazioni-e-contatti"

[riscontro]
titolo = "Novembre Patavino 2026"
url = "https://padovacultura.padovanet.it/it/attivita-culturali/novembre-patavino-2026"
quando = "5 novembre – 4 dicembre 2026"

[pubblicazione]
regola = "aperta"
adesione = "non_contattata"
aggiornato_il = "2026-11-13"
```
