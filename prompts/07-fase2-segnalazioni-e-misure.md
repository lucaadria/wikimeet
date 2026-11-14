# 07 · Fase 2 — segnalazioni e misure

Microprogetti: **E2** segnalazione riservata · **E4** gestione delle segnalazioni · **F5** misurazione dell'utilità
Dipende da: gate A superato. Segui il protocollo di lavoro di `CLAUDE.md`.

## Contesto

Chi usa la bacheca deve poter segnalare un errore, chiedere una rimozione o riferire un problema senza che il suo nome diventi pubblico. Chi la cura deve tenere traccia di richieste, interventi e motivazioni. E serve capire se la bacheca è utile, senza tracciare le persone.

Questo pacchetto può introdurre il **primo trattamento di dati personali** (l'indirizzo di chi segnala) e, secondo la scelta, il primo componente lato server. Per questo si divide in due tempi.

## Primo tempo — decisione (nessun codice)

Scrivi `docs/adr/ADR-11-segnalazioni.md` e `docs/adr/ADR-12-misure.md`, poi **fermati** e attendi la scelta di Luca.

**ADR-11 · Canale delle segnalazioni.** Confronta almeno:

| Opzione | Descrizione |
|---|---|
| A | Solo posta elettronica: il link «Segnala» apre un messaggio precompilato con il riferimento all'evento. Nessun componente nuovo. |
| B | Modulo nel sito che invia a una funzione minima, la quale inoltra a una coda privata. Richiede un servizio e una difesa dall'abuso. |
| C | Servizio di moduli di terzi. Da considerare scartata salvo ragioni forti: aggiunge una terza parte al sito. |

Per ciascuna: dati personali raccolti, dove finiscono, per quanto tempo, chi li vede, costo, lavoro di manutenzione, effetto sulla CSP e sui vincoli di `CLAUDE.md`, che cosa succede se il servizio non risponde.

**ADR-12 · Misure di utilità.** Confronta almeno:

| Opzione | Descrizione |
|---|---|
| A | Nessuna misura lato visitatore: solo riscontri volontari e misure ricavate dall'archivio. |
| B | Conteggi aggregati forniti dall'hosting, se esistono senza cookie né identificatori. |
| C | Conteggio aggregato delle aperture dei link ufficiali con un proprio contatore senza identificatori. |

Ricorda il vincolo della roadmap: conteggi aggregati, e solo «se utili». Nessuna opzione può introdurre cookie, identificatori di persona o reindirizzamenti sui link agli eventi.

Non sei un consulente legale: negli ADR indica i punti su cui serve un parere.

## Secondo tempo — realizzazione

### Sempre, qualunque sia la scelta

**Coda delle segnalazioni (E4).** Le segnalazioni non stanno nel repository pubblico. Percorso da configurazione, fuori dal repo (per esempio una cartella o un repository privato accanto).

```toml
id = "s-2026-0001"
ricevuta_il = "2026-11-20"
tipo = "errore"                  # "errore" | "rimozione" | "problema" | "altro"
evento = "id-evento"             # facoltativo
fonte = "F11"                    # facoltativa
testo = "…"
contatto = "…"                   # facoltativo; mai pubblicato
stato = "aperta"                 # "aperta" | "in_corso" | "chiusa"
intervento = "…"                 # che cosa è stato fatto
motivazione = "…"                # perché
chiusa_il = "2026-11-21"
```

Comandi: `wm segnalazione nuova`, `wm segnalazione elenco [--aperte]`, `wm segnalazione chiudi <id> --intervento "…" --motivazione "…"`. Una chiusura senza motivazione è rifiutata.

**Trasparenza.** Pagina `/trasparenza/` con soli conteggi per tipo ed esito e tempi mediani di chiusura. Nessun testo delle segnalazioni, nessun contatto.

**Misure dall'archivio (F5).** `wm statistiche [--dal … --al …]`, calcolate da archivio e storia git, senza dati sui visitatori:

- occorrenze pubblicate per settimana e per fonte;
- quota di occorrenze senza orario, per fonte;
- correzioni dopo l'approvazione (orari, annullamenti, rinvii), per fonte;
- giorni fra approvazione e data dell'evento;
- fonti P1 senza eventi nel periodo; ritardo medio dei controlli.

Queste misure rispondono al gate B: quanto lavoro costa la cura e su quali fonti conviene intervenire.

### Secondo la scelta

Realizza solo l'opzione approvata in ADR-11 e in ADR-12. Per l'opzione A di ADR-11: link `mailto:` con oggetto e riferimento all'evento già compilati, su ogni riga.

## Fuori ambito

Account. Segnalazioni fra persone e ricorsi (fase 4). Qualunque misura per singolo visitatore.

## Criteri di accettazione

1. Primo tempo: i due ADR esistono, confrontano le opzioni sui punti richiesti, e la sessione si è fermata.
2. Nessun file di segnalazione può essere scritto dentro il repository pubblico: test con percorso di configurazione interno al repo, che deve fallire.
3. `/trasparenza/` e `eventi.json` non contengono testo né contatti delle segnalazioni: test.
4. `wm statistiche` sulle fixture produce valori verificati a mano in un test, con numeratori e denominatori.
5. I link agli eventi restano diretti alla fonte, senza passaggi intermedi: `wm verifica-sito` lo controlla.
6. `uv run wm verifica` termina con 0.

## Fermati e chiedi se

- la scelta approvata richiede un servizio, una dipendenza o un segreto;
- una misura richiederebbe di distinguere un visitatore dall'altro.
