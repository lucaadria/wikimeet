# 10 · Fase 3 — duplicati, aggiornamenti e ricorrenze

Microprogetti: **C6** riconoscimento dei duplicati · **C7** rilevamento di aggiornamenti e cancellazioni · **D6** appuntamenti ricorrenti
Dipende da: 08 e almeno due adattatori in uso (09). Segui il protocollo di lavoro di `CLAUDE.md`.

## Contesto

Con più fonti automatizzate lo stesso appuntamento arriva da più parti (Padova Cultura, Turismo Padova, il sito dell'organizzatore), le pagine cambiano dopo l'importazione, e alcune attività si ripetono ogni settimana. Questo pacchetto aiuta chi rivede a decidere. **Non decide al suo posto**: nessuna unione, nessun annullamento e nessuna modifica di data avvengono senza conferma.

Proponi nel piano una divisione in tre consegne, una per microprogetto, e parti da quella che `wm statistiche` indica come più costosa oggi.

## C6 · Duplicati fra fonti

- Estende `wm duplicati` del pacchetto 03. Le coppie candidate si scelgono in codice: stessa data, e poi somiglianza di titolo (parole in comune dopo la normalizzazione), di luogo e di orario. Ogni coppia ha un punteggio e il motivo, in chiaro.
- **Non sono duplicati**: repliche dello stesso spettacolo in date o orari diversi; turni diversi nello stesso giorno; due eventi diversi nello stesso luogo alla stessa ora con titoli diversi.
- `wm unisci <id-tenuto> <id-assorbito>`: l'evento tenuto riceve le fonti dell'altro in una lista `fonti_secondarie` (`id`, `url`); l'evento assorbito passa a `ritirato` con motivo «unito a …». Nulla si cancella.
- Quale tenere: quello con `tipo_url` più vicino all'organizzatore (`organizzatore`, poi `sede`, poi `aggregatore`). Il comando lo propone, la persona conferma.
- Dopo un'unione, le importazioni successive dell'evento assorbito non creano una nuova bozza: la chiave d'origine resta registrata.

## C7 · Aggiornamenti e cancellazioni

- Parte dal confronto a tre vie del pacchetto 08 e classifica ogni modifica proposta: orario, data, luogo, titolo, condizioni.
- Cerca nel testo cambiato le parole che indicano una variazione di stato: annullato, annullata, rinviato, rinviata, posticipato, sospeso, spostato. Quando le trova, la proposta riporta la **frase** in cui compaiono.
- Un cambio di data si propone come rinvio (`wm rinvia`), per conservare il legame con l'appuntamento originale. Non si riscrive la data.
- Una pagina sparita resta «non più elencato: verificare».
- `wm proposte` ordina per urgenza: prima ciò che riguarda eventi nei prossimi 3 giorni.

## D6 · Appuntamenti ricorrenti

- Lo schema regge già le serie: ogni data è un'occorrenza con il suo stato. Serve solo non doverle scrivere una a una.
- `wm serie <id> --ogni settimana|due-settimane|mese --giorno martedi --dal … --al … [--ora …] [--tranne AAAA-MM-GG …]` genera le occorrenze. Si usa **solo quando la fonte dichiara la regola**; la regola dichiarata si conserva come testo in un campo `ricorrenza`, a fini di controllo.
- Ogni occorrenza generata resta modificabile e annullabile da sola. Rigenerare la serie non tocca le occorrenze già modificate o annullate.
- Importazione da ICS: `RRULE` si espande in occorrenze entro una finestra di 6 mesi; `EXDATE` toglie date; un evento con `RECURRENCE-ID` sostituisce la singola occorrenza. `DTEND` è esclusivo.
- Limite di sicurezza: una serie non genera più di 60 occorrenze per volta.

## Fuori ambito

Modelli linguistici per giudicare le coppie o i cambi di significato: è l'esperimento facoltativo della nota sull'estrazione (§4 e variante E del §6), da proporre a parte quando la coda delle eccezioni è abbastanza ampia, sempre confrontato con queste regole semplici. Pubblicazione automatica.

## Criteri di accettazione

1. Casi di prova per i duplicati con coppie vere e false; le repliche e i turni non vengono mai segnalati. Riporta precisione e copertura sui casi, con numeratori e denominatori.
2. Dopo `wm unisci`, l'evento tenuto elenca entrambe le fonti e una nuova importazione dell'assorbito non crea bozze.
3. Una pagina che passa da «ore 21:00» a «ANNULLATO» produce una proposta con la frase citata; lo stato dell'occorrenza non cambia finché non viene accettata.
4. Un cambio di data produce una proposta di rinvio, non una modifica della data.
5. `wm serie` settimanale su 8 settimane con una data esclusa produce 7 occorrenze; annullarne una e rigenerare la conserva annullata.
6. Un file ICS di prova con `RRULE`, `EXDATE` e un'eccezione con `RECURRENCE-ID` produce le occorrenze attese, annotate a mano.
7. `uv run wm verifica` termina con 0.

## Fermati e chiedi se

- una regola richiede di cambiare `[origine]` o lo schema dell'occorrenza;
- i casi reali mostrano duplicati che queste regole non possono distinguere: descrivili, non forzare le soglie.
