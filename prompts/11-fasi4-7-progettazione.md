# 11 · Fasi 4–7 — progettazione prima del codice

Microprogetti: fase 4 (**G2, G4, E3, E5, D1, D3, D4, D7**), fase 5 (**A1–A6, D5**), fase 6 (**B5, B6, E6, A7**), fase 7 (**F1–F4, F6, F7, E7**)
Dipende da: gate C. Sessione in modalità piano; consigliato `/model opusplan`. **Questo prompt non produce codice.**

## Contesto

Fin qui WikiMeet è un archivio di file e un sito statico: nessun account, nessun dato personale, nessun server. Le fasi successive cambiano questo quadro. Organizzatori che gestiscono le proprie schede, inviti fra amici, risposte di partecipazione e donazioni richiedono identità, permessi, dati personali e un componente sempre acceso.

Prima di scrivere codice servono decisioni scritte. Il tuo compito è prepararle in modo che Luca possa scegliere, e poi proporre i prompt dei pacchetti successivi.

Leggi: `docs/PIANO.md` (§3.5, §7, §8), `docs/riferimenti/roadmap-microprogetti.md` (fasi 4–7 con dipendenze e criteri), `docs/riferimenti/ostacoli.md`, `docs/riferimenti/mockup.png` (schermata di destra), `docs/decisioni.md`, e l'esito di `wm statistiche`.

## Precondizioni (gate C)

Chiedile a Luca all'inizio. Se una manca, registra che manca e prosegui solo con le parti che non ne dipendono.

1. Esiste un soggetto che può essere titolare dei dati personali e ricevere donazioni.
2. C'è un parere legale, o un piano per averlo, su informativa, basi del trattamento e conservazione.
3. Ci sono almeno due persone per moderazione e ricorsi: un ricorso lo esamina una persona diversa da chi ha deciso.
4. Regole di comportamento e criteri di moderazione scritti.
5. La prova manuale dell'obiettivo 2 è stata fatta (link a un evento condiviso in una chat esistente, risposte raccolte a mano) e se ne conosce l'esito.

## Consegne

Tutte in `docs/adr/` e `docs/progetto/`. Ogni documento: breve, con opzioni a confronto, una raccomandazione e ciò che resta incerto.

1. **ADR-20 · Architettura della partecipazione.** Almeno tre opzioni confrontate su costo mensile, manutenzione, dipendenza da fornitori, portabilità dei dati, lavoro per una persona sola. Punto di partenza da mettere alla prova, non da assumere: la bacheca pubblica resta statica e un servizio piccolo gestisce identità, ritrovi e segnalazioni. Indica che cosa resta statico.
2. **ADR-21 · Identità leggera (G2).** Come si riconosce chi modifica: link via posta elettronica, altre opzioni. Nessuna password conservata, se possibile. Durata delle sessioni, recupero dell'accesso, che cosa succede se l'indirizzo cambia.
3. **ADR-22 · Dati degli eventi con più autori.** Quando e come l'archivio passa dai file a un database; come si conserva l'esportazione pubblica in file; come convivono importazioni, curatori e organizzatori sulla stessa scheda (estensione del confronto a tre vie).
4. **Inventario dei dati personali (G4).** Tabella: dato, finalità, chi lo vede, conservazione, come si esporta, come si cancella. Regola: ogni dato senza una finalità scritta non si raccoglie. Segna i punti che richiedono il parere legale.
5. **Matrice dei permessi (estensione di G3).** Ruoli: visitatore, partecipante, chi propone un ritrovo, referente volontario, organizzatore verificato, curatore, moderatore. Per ciascuno: che cosa legge, crea, modifica, ritira.
6. **Modello degli abusi.** Per ogni caso: come si manifesta, che cosa lo limita nel progetto, che cosa resta scoperto.
   - Attenzioni indesiderate e uso dell'elenco partecipanti per contattare qualcuno.
   - Link d'invito inoltrato a chi non era previsto: un link non è un controllo degli accessi.
   - Falso organizzatore che rivendica una scheda (D1).
   - Spam e richieste automatiche (E3).
   - Segnalazioni usate per colpire qualcuno.
   - Moderatore, persona nota o grande donatore dalla parte del torto.
   - Chi sta male e smette di partecipare senza segnalare nulla.
7. **Flusso di moderazione e ricorso (E4 esteso, E5).** Stati, tempi, chi decide, che cosa viene comunicato e a chi, che cosa finisce nella pagina di trasparenza.
8. **Visibilità dei ritrovi (A1–A5).** Livelli possibili (chi ha il link, invitati verificati), che cosa mostra l'elenco a ciascun livello, impostazione predefinita più prudente. Testi chiari: «Visibile a chi ha il link», «L'adesione non prenota un biglietto».
9. **Sostegno e trasparenza (fase 7).** Nessun sistema di pagamento costruito in casa: confronto fra servizi esistenti. Bilancio pubblico, registro degli sviluppi e carico dei volontari come pagine generate da file, realizzabili subito con l'architettura attuale. Regola scritta: una donazione non compra visibilità né potere.
10. **Che cosa non costruiremo**, con il motivo: funzioni che contraddicono gli obiettivi (notifiche non richieste, classifiche, suggerimenti personalizzati, profili pubblici ricchi).
11. **Proposta dei prossimi prompt**: un pacchetto per gruppo di microprogetti, nello stile di `prompts/`, con dipendenze e criteri di accettazione. Primo pacchetto: il più piccolo che risolva un caso reale dall'inizio alla fine. Per la fase 5 il criterio è quello della roadmap: un amico apre l'invito dal telefono, risponde e può cambiare risposta; chi ha proposto l'uscita vede chi viene.

## Vincoli che restano validi

- Tutti quelli di `CLAUDE.md`: leggerezza, nessuna terza parte nel sito pubblico, ordine cronologico, nessun meccanismo di trattenimento.
- La bacheca deve restare utile senza account.
- Ogni funzione nuova si può spegnere senza rompere la bacheca.
- Esportazione e cancellazione dei propri dati esistono dal primo giorno in cui esiste un account.

## Limiti di questo lavoro

Non sei un consulente legale né fiscale. Dove una scelta dipende da norme (protezione dei dati, raccolta di donazioni, forma del soggetto), descrivi la domanda da porre a un professionista e non dare la risposta per certa.

## Criteri di accettazione

1. Ogni consegna esiste, sta in una o due pagine e termina con «decisione richiesta a Luca».
2. Ogni ADR confronta almeno tre opzioni, compresa «non farlo ora».
3. L'inventario dei dati non contiene dati senza finalità.
4. Ogni caso del modello degli abusi ha almeno una contromisura nel progetto o è dichiarato scoperto.
5. Nessun file fuori da `docs/` è stato creato o modificato.

## Fermati e chiedi se

- una precondizione manca e la parte che stai scrivendo ne dipende;
- due obiettivi del progetto entrano in conflitto su una scelta: presenta il conflitto, non risolverlo in silenzio.
