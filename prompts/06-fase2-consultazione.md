# 06 · Fase 2 — consultazione più facile

Microprogetti: **B2** filtri essenziali · **B3** ricerca testuale · **B7** aggiungi al calendario · **E1** contesto e condizioni dell'incontro
Dipende da: gate A superato (bacheca online e curata da alcune settimane). Segui il protocollo di lavoro di `CLAUDE.md`.

## Contesto

La lista funziona. Ora deve essere più facile trovare ciò che interessa e capire a quali condizioni si partecipa. Il vincolo non cambia: ogni funzione deve servire anche senza JavaScript, e nessuna deve spingere a restare sul sito.

Il pacchetto è grande: proponi nel piano una divisione in due sessioni (prima E1 e B2, poi B3 e B7) e consegna la prima.

## E1 · Contesto e condizioni

Nuova tabella facoltativa nell'evento. Ogni campo è facoltativo e si compila **solo se la fonte lo dichiara**.

```toml
[condizioni]
ingresso = "gratuito"            # "gratuito" | "a_pagamento" | "offerta_libera" | "tessera"
prenotazione = "obbligatoria"    # "obbligatoria" | "consigliata" | "non_richiesta"
modalita = "in_presenza"         # "in_presenza" | "online" | "mista"
eta = "…"                        # testo, come dichiarato: «dai 6 agli 11 anni»
destinatari = "…"                # testo: «scuole», «soci», «aperto a tutti»
primo_contatto = "…"             # testo: come presentarsi o chi cercare
comportamenti = "…"              # testo: richieste dell'organizzatore
```

- In lista: una riga compatta sotto l'evento, per esempio «Gratuito · prenotazione obbligatoria · dai 6 agli 11 anni».
- I testi lunghi (`primo_contatto`, `comportamenti`) stanno in un elemento `details` nativo, senza script.
- Nessuna deduzione: un evento senza `ingresso` non è «gratuito», è senza indicazione.
- Aggiungi le opzioni corrispondenti a `wm nuovo` e un comando `wm condizioni <id> …`.

## B2 · Filtri

Senza JavaScript, come pagine statiche generate a ogni build:

| Percorso | Contenuto |
|---|---|
| `/oggi/`, `/domani/`, `/settimana/`, `/fine-settimana/` | Viste per periodo |
| `/categoria/<id>/` | Una pagina per categoria con almeno un evento futuro |
| `/zona/<id>/` | Una pagina per zona con almeno un evento futuro; fuori Padova la zona è il comune |
| `/gratuiti/`, `/online/` | Solo eventi che lo dichiarano in `condizioni` |

- Le zone diventano un elenco chiuso: `archivio/zone.toml` (`id`, `etichetta`, `comune`). Il validatore lo applica a `luogo.zona`. Prepara l'elenco a partire dai valori già presenti nell'archivio e fallo confermare a Luca.
- In cima a ogni lista, una riga di link ai filtri. La vista attiva è indicata con `aria-current`.
- Combinare più filtri: miglioramento facoltativo con uno script che nasconde le righe in `/tutti/` in base ad attributi `data-`. Senza script la pagina mostra tutto.

## B3 · Ricerca testuale

- Campo di ricerca in `/tutti/`, attivo solo se JavaScript è disponibile: filtra le righe già presenti nella pagina per titolo, luogo e organizzatore, ignorando maiuscole e accenti.
- Nessun indice remoto, nessuna richiesta di rete, nessuna memorizzazione di ciò che viene cercato.
- Senza JavaScript il campo non compare.

## B7 · Aggiungi al calendario

- Un file `.ics` statico per ogni occorrenza futura: `/ics/<id-evento>-<id-occorrenza>.ics`, con link «Aggiungi al calendario» nella riga.
- Contenuto: `UID` stabile (`<id-evento>-<id-occorrenza>@<dominio>`), `SUMMARY`, `DTSTART`, `DTEND` solo se `ora_fine` è nota, `LOCATION`, `URL` della fonte, `STATUS:CANCELLED` per gli annullati.
- Con orario: ora locale con `TZID=Europe/Rome` e relativo `VTIMEZONE`. Senza orario: data intera (`VALUE=DATE`) e, nella descrizione, «Orario non indicato: verifica sulla fonte». Non inventare durate.
- Rispetta RFC 5545: fine riga CRLF, righe piegate a 75 ottetti, escape di virgole, punti e virgola e ritorni a capo.
- Preferisci un serializzatore interno minimo con i suoi test. Se ritieni necessaria una libreria, chiedi prima.

## Vincoli sullo script

- Un solo file servito dallo stesso sito, senza librerie, entro 5 KB compressi.
- La CSP passa a `script-src 'self'`; nient'altro si allenta.
- `wm verifica-sito` si aggiorna: ammette solo quello script, ne controlla il peso, e verifica che ogni pagina contenga tutti i suoi contenuti anche senza eseguirlo.
- Nessun uso di `localStorage`, cookie o richieste di rete.

## Fuori ambito

Pagine dei singoli eventi. Segnalazioni e misure (pacchetto 07). Feed di calendario in abbonamento. Preferenze salvate.

## Criteri di accettazione

1. Ogni pagina di filtro è raggiungibile e utilizzabile senza JavaScript; la verifica automatica lo conferma sul contenuto HTML.
2. Un evento senza `condizioni` non compare in `/gratuiti/` e non mostra alcuna etichetta di costo.
3. Una zona non presente in `archivio/zone.toml` è un errore di validazione.
4. Test del file `.ics` per: occorrenza con ora di inizio e fine, solo inizio, senza ora, annullata; titolo con virgola e riga lunga oltre 75 ottetti.
5. Un file `.ics` di prova è stato importato da Luca in due applicazioni di calendario diverse: riportalo come «non verificabile da me».
6. Lo script pesa meno di 5 KB compressi; la pagina principale resta entro il budget.
7. La ricerca va provata a mano da Luca su tre casi (maiuscole, accenti, apostrofi): elencali e riportali come «non verificabili da me». Non introdurre strumenti nuovi solo per provare lo script.
8. `uv run wm verifica` termina con 0.

## Fermati e chiedi se

- una vista richiederebbe dati che l'archivio non ha;
- il numero di pagine generate fa superare i limiti dell'hosting o rallenta il build oltre un minuto.
