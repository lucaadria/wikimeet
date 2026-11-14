# WikiMeet — nuovo ordine dei microprogetti

Aggiornato il 13 novembre 2026. Roadmap proposta sulla base della scelta di partire dalla scoperta degli eventi.

**Il primo prodotto è una pagina online con una lista di eventi locali, poche informazioni essenziali e un link alla pagina più ufficiale disponibile.** Deve essere utile anche senza iscrizioni, partecipanti o funzioni sociali.

Si parte da una città — Padova come primo caso d’uso — e da un piccolo insieme di fonti curate. Le informazioni si inseriscono e si verificano manualmente; l’automazione arriva quando il processo funziona.

Questa roadmap riordina tutti i **50 microprogetti in 7 fasi**, mantenendo i codici della lista precedente per facilitarne il confronto. Il numero indica il nuovo ordine suggerito; il codice identifica il progetto originario. Alcuni progetti vengono realizzati in una versione iniziale molto piccola e ampliati in seguito.

## 1. Pubblicare una bacheca locale utile subito — MVP

**Obiettivo:** aprire WikiMeet, trovare qualcosa da fare e raggiungere la fonte ufficiale.

| Ordine | Codice | Microprogetto | Risultato minimo |
|---|---|---|---|
| 01 | C1 | Selezione e registro delle fonti | Scegliere pochi calendari locali e annotare sito, organizzatore, contatto, modalità di raccolta e ultimo controllo. |
| 02 | D2 | Preferenze di pubblicazione | Registrare adesione e limiti di diffusione delle fonti, rispettando le scelte degli organizzatori. Inizialmente basta una gestione manuale, con un contatto per correzioni o rimozioni. |
| 03 | G1 | Archivio e modello dati minimo | Creare un archivio unico modificabile, anche come file strutturato, con identificativo dell’evento, fonte e ultimo controllo. Conservare la distinzione fra evento ufficiale e futuro ritrovo tra amici. |
| 04 | C5 | Inserimento e revisione manuale | Inserire, correggere e approvare le informazioni prima della pubblicazione. Controllare anche duplicati, rinvii e cancellazioni; questo flusso servirà poi per le bozze importate. |
| 05 | B4 | Informazioni essenziali dell’evento | Definire la scheda minima: titolo, data e ora, luogo, nota facoltativa e link alla fonte più ufficiale disponibile. Questi campi possono comparire direttamente nella lista. |
| 06 | G5 | Interfaccia essenziale | Preparare righe, date e collegamenti leggibili da telefono, accessibili e leggeri. Nessuna grande copertina necessaria. |
| 07 | B1 | Lista pubblica per giorno | Pubblicare gli eventi ordinati per data e ora, raggruppati per giorno. Togliere dalla lista futura quelli conclusi e rendere visibili gli eventuali annullamenti già noti. |
| 08 | G3 | Permessi di modifica | Consentire la lettura pubblica e riservare la modifica a chi cura la bacheca, con controlli effettivi sul server o sul sistema di pubblicazione. |
| 09 | G6 | Backup e ripristino | Conservare una copia dell’archivio e verificare che sia possibile recuperarla. |
| 10 | G7 | Pubblicazione ripetibile | Rendere semplice pubblicare aggiornamenti e tornare alla versione precedente; verificare lista, date e collegamenti prima del rilascio. |
| 11 | G8 | Monitoraggio essenziale | Accorgersi se la pagina non è raggiungibile o se il processo di aggiornamento fallisce. |

**Campi pubblici iniziali:** titolo, data e ora, luogo, eventuale categoria o nota breve, collegamento ufficiale. Le informazioni sconosciute restano dichiarate come mancanti. Fonte e ultimo controllo rimangono nell’archivio; un’indicazione di aggiornamento può comparire nella pagina.

**MVP completato quando:** una persona apre il sito dal telefono, trova un evento futuro e raggiunge la fonte ufficiale; chi cura la lista riesce a correggere un orario o gestire una cancellazione e pubblicare la modifica.

I punti 08–11 sono piccole fondamenta da predisporre durante la costruzione, prima di considerare il rilascio affidabile. Non richiedono una piattaforma complessa.

## 2. Rendere la lista più facile da consultare e correggere

**Obiettivo:** migliorare un elenco già utilizzabile e capire se aiuta davvero a scoprire eventi.

| Ordine | Codice | Microprogetto | Risultato minimo |
|---|---|---|---|
| 12 | B2 | Filtri essenziali | Filtrare per periodo, zona e categoria. Aggiungere gratuito/a pagamento o online/in presenza quando quei dati sono disponibili. |
| 13 | B3 | Ricerca testuale | Trovare eventi per titolo, luogo e organizzatore. |
| 14 | B7 | Aggiungi al calendario | Esportare data, ora, luogo e collegamento di un evento nel calendario personale. |
| 15 | E1 | Contesto e condizioni dell’incontro | Riportare finalità, prenotazione, eventuale primo contatto e comportamenti richiesti, usando informazioni degli organizzatori senza inventare etichette. |
| 16 | F5 | Misurazione dell’utilità | Raccogliere feedback e, se utile, conteggi aggregati delle aperture dei link ufficiali. Misurare adesioni e ritorni solo quando esisteranno quelle funzioni. |
| 17 | E2 | Segnalazione riservata | Permettere di segnalare informazioni errate, richieste di rimozione o problemi senza pubblicare il nome di chi segnala. |
| 18 | E4 | Gestione delle segnalazioni | Raccogliere richieste, stato, interventi e motivazioni in una coda semplice per chi cura il servizio. |

**Passaggio alla fase successiva:** la lista viene consultata e aggiornata con continuità; sono chiari il lavoro ripetitivo da ridurre e le fonti su cui intervenire.

## 3. Automatizzare la raccolta, una fonte alla volta

**Obiettivo:** ridurre il lavoro manuale conservando affidabilità e controllo sulle pubblicazioni.

| Ordine | Codice | Microprogetto | Risultato minimo |
|---|---|---|---|
| 19 | C2 | Importatore iCalendar/ICS | Acquisire eventi da un calendario selezionato, inizialmente come bozze da verificare. |
| 20 | C3 | Importatore RSS | Raccogliere avvisi da un feed selezionato e portarli nello stesso flusso di revisione. |
| 21 | C4 | Estrazione AI | Trasformare testo in campi strutturati, conservando il riferimento alla fonte e lasciando mancanti i dati non presenti. |
| 22 | C6 | Riconoscimento dei duplicati | Segnalare possibili copie e proporre un’unione da confermare, preservando le fonti. Estende il controllo manuale dell’MVP. |
| 23 | C7 | Rilevamento di aggiornamenti e cancellazioni | Confrontare importazioni successive e proporre correzioni. La scomparsa di una pagina, da sola, non prova che un evento sia annullato. |
| 24 | D6 | Appuntamenti ricorrenti | Gestire una serie conservando date distinte e modifiche o cancellazioni della singola occasione. |

**Dipendenze:** registro delle fonti, preferenze di pubblicazione, archivio e revisione già operativi. Si sceglie il primo importatore in base alla fonte disponibile: non è necessario implementare tutti i formati o usare subito l’AI.

**Criterio di completamento:** una fonte produce bozze corrette e aggiornabili senza moltiplicare gli errori o richiedere più lavoro della gestione manuale.

## 4. Coinvolgere gli organizzatori e aprire i contributi

**Obiettivo:** permettere alle realtà locali di gestire le proprie informazioni, con responsabilità riconoscibili.

| Ordine | Codice | Microprogetto | Risultato minimo |
|---|---|---|---|
| 25 | G2 | Identità e accesso leggero | Riconoscere in sicurezza chi modifica contenuti. L’accesso nasce per gli organizzatori e potrà servire ai partecipanti. |
| 26 | G4 | Controllo dei propri dati | Consentire di esportare o cancellare i propri dati e chiarire come vengono conservati. |
| 27 | E3 | Protezione dallo spam | Limitare pubblicazioni, domande e richieste ripetute o automatiche abusive. |
| 28 | E5 | Ricorsi | Permettere la revisione di una decisione da parte di una persona diversa da chi l’ha presa. |
| 29 | D1 | Rivendica una scheda | Verificare la richiesta di un organizzatore e assegnargli la gestione dei contenuti pertinenti. |
| 30 | D3 | Pannello organizzatore | Modificare, rinviare, annullare o rimuovere i propri eventi; rendere autonome le preferenze di pubblicazione avviate in D2. |
| 31 | D4 | Pagina del gruppo | Presentare identità, attività, regole e modalità di ingresso di una comunità. |
| 32 | D7 | Domande sull’evento | Raccogliere chiarimenti e risposte pubbliche utili, con segnalazione e moderazione disponibili. |

**Dipendenze:** estendere i permessi di G3; attivare identità, controllo dei dati, protezione dallo spam e gestione delle segnalazioni prima di aprire i contributi. Il contatto per correzioni e rimozioni esiste già nell’MVP.

## 5. Organizzarsi con gli amici attorno agli eventi

**Obiettivo:** aggiungere la domanda «Chi viene?» a eventi che le persone possono già trovare su WikiMeet.

| Ordine | Codice | Microprogetto | Risultato minimo |
|---|---|---|---|
| 33 | A1 | Crea un ritrovo | Collegare un invito personale a un evento esistente, con messaggio e dettagli modificabili da chi propone. |
| 34 | A2 | Link d’invito | Generare un collegamento condivisibile e revocabile, chiarendo chi può accedere se viene inoltrato. |
| 35 | A3 | Risposta di partecipazione | Rispondere «Ci sono», «Forse» o «Passo» e modificare successivamente la risposta. |
| 36 | A4 | Elenco partecipanti | Mostrare nomi e conteggi nel rispetto della visibilità scelta per il ritrovo. |
| 37 | A5 | Informazioni di ritrovo | Gestire punto d’incontro, orario del gruppo e istruzioni pratiche, distinti dai dati ufficiali dell’evento. |
| 38 | A6 | Condivisione WhatsApp | Preparare un messaggio con il link; la persona sceglie la chat e lo invia. |
| 39 | D5 | Referenti volontari | Indicare chi accoglie e coordina il gruppo, distinguendolo dall’organizzatore ufficiale. |

**Dipendenze:** identità, permessi, controllo dei dati, regole e segnalazioni. La disponibilità di un link non equivale a un controllo degli accessi: un ritrovo realmente chiuso richiede accessi verificati.

**Criterio di completamento:** un amico apre l’invito dal telefono, risponde e può cambiare risposta; chi ha proposto l’uscita vede chi viene. L’adesione su WikiMeet non prenota un biglietto e non sostituisce le condizioni d’ingresso dell’organizzatore.

## 6. Aiutare le persone a tornare e migliorare l’esperienza

**Obiettivo:** favorire un utilizzo continuativo solo dove aggiunge utilità.

| Ordine | Codice | Microprogetto | Risultato minimo |
|---|---|---|---|
| 40 | B5 | Eventi salvati | Conservare gli eventi interessanti senza dichiarare una partecipazione. |
| 41 | B6 | Riepilogo periodico | Ricevere, solo su richiesta, un riepilogo per luoghi e interessi scelti, con disattivazione semplice. |
| 42 | E6 | Feedback dopo l’evento | Raccogliere privatamente esperienze di accoglienza, disagio e desiderio di tornare, collegando i problemi al canale riservato. |
| 43 | A7 | WhatsApp avanzato: fattibilità | Verificare possibilità tecniche, consenso, costi e vincoli per promemoria o risposte dalla chat prima di decidere un’implementazione. |

**Criterio di priorità:** aggiungere queste funzioni quando emergono richieste concrete. La condivisione semplice su WhatsApp è già coperta da A6.

## 7. Sostenere il progetto e rendere trasparente la gestione

**Obiettivo:** dare continuità a un bene comune digitale finanziato da donazioni e sostenuto dalla comunità.

| Ordine | Codice | Microprogetto | Risultato minimo |
|---|---|---|---|
| 44 | F1 | Donazione singola | Offrire un percorso semplice per contribuire, senza acquistare visibilità o poteri speciali. |
| 45 | F2 | Donazione periodica | Attivare, modificare e interrompere un contributo ricorrente. |
| 46 | F3 | Bilancio pubblico | Mostrare entrate e spese con categorie comprensibili e aggiornamenti regolari. |
| 47 | F4 | Obiettivi di raccolta | Collegare una necessità concreta al budget e ai contributi realmente ricevuti. |
| 48 | F6 | Carico dei volontari | Raccogliere disponibilità e carico di lavoro, rendendo possibili sostituzioni e pause. |
| 49 | F7 | Registro degli sviluppi | Pubblicare miglioramenti, problemi conosciuti e prossime priorità. |
| 50 | E7 | Proposte della comunità | Raccogliere proposte sulle regole e rendere visibili discussione, decisioni e motivazioni. |

**Nota sull’ordine:** la missione, le regole di base e la trasparenza valgono fin dall’inizio. Questa fase riguarda gli strumenti dedicati; bilancio pubblico, gestione dei volontari e registro degli sviluppi possono iniziare come semplici documenti. Se si attivano donazioni, la rendicontazione di F3 accompagna F1 e F2.

L’ordine è una guida, non un obbligo a completare tutte le funzioni prima di usare il prodotto. Dopo la fase 1 WikiMeet è già utilizzabile; le fasi successive si scelgono in base ai bisogni osservati. Ogni microprogetto è completo quando risolve un caso reale dall’inizio alla fine.
