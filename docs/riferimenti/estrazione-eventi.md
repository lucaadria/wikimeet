# WikiMeet — estrazione degli eventi: parser, modelli piccoli e modelli grandi

**Nota di ricerca e proposta architetturale · 13 novembre 2026**  
Ambito: Padova e provincia, poche fonti curate, informazioni essenziali e collegamento alla fonte più ufficiale disponibile.

**Proposta:** usare i modelli grandi soprattutto per analizzare le fonti, costruire e riparare estrattori riutilizzabili; eseguire la raccolta ordinaria con codice verificato; introdurre modelli piccoli soltanto per compiti circoscritti che dimostrino un vantaggio misurabile. Nella prima versione i modelli piccoli possono anche essere assenti.

Questa è una proposta da sperimentare, non il risultato di un benchmark di WikiMeet. Dei primi esperimenti conosciamo il problema segnalato — troppo rumore — ma non abbiamo esaminato prompt, modelli, pagine in ingresso o risultati annotati. Le osservazioni sulle fonti locali provengono dal [registro delle fonti di Padova e provincia](registro-fonti.md). La ricerca esterna usa lavori scientifici e documentazione primaria, elencati in fondo.

## 1. Che cosa cambierei dopo i primi esperimenti

L’estrazione di un evento sembra una trascrizione, ma spesso richiede diverse decisioni: capire quale blocco descrive l’appuntamento, associare la data al titolo giusto, distinguere una rassegna dalle singole repliche e separare il luogo dell’evento dalla sede dell’organizzatore. Un modello piccolo al quale viene affidata l’intera pagina deve risolvere tutti questi problemi insieme.

Prima di attribuire il rumore alla dimensione del modello, dividerei gli errori osservati in cinque gruppi:

| Tipo di errore | Esempio | Prima correzione da provare |
|---|---|---|
| Acquisizione incompleta | Arriva una pagina vuota perché i dati sono caricati successivamente | Correggere il recupero della pagina |
| Contesto mescolato | La data di un evento vicino finisce nella scheda corrente | Isolare il blocco pertinente prima dell’estrazione |
| Interpretazione | L’anno di produzione del film diventa l’anno della proiezione | Regola della fonte e casi di prova |
| Completamento inventato | Un orario assente viene sostituito con mezzanotte | Consentire valori mancanti e richiedere una prova per ogni campo |
| Identità e aggiornamento | Una replica viene eliminata come duplicato | Distinguere opera, rassegna e singolo appuntamento |

Queste sono ipotesi diagnostiche, non errori già accertati nei tuoi esperimenti. Anche un modello grande può sbagliare se riceve contenuti incompleti o mescolati.

Per una bacheca locale, **il costo decisivo è il lavoro necessario per arrivare a un appuntamento corretto**. Una chiamata economica che genera molte correzioni può costare più di una chiamata migliore o di un inserimento manuale.

## 2. Che cosa sostiene la ricerca, e che cosa resta da dimostrare

| Evidenza | Indicazione utile per WikiMeet | Limite |
|---|---|---|
| **AutoScraper**, EMNLP 2024, studia la generazione di estrattori riutilizzabili con LLM, sfruttando struttura HTML e somiglianza tra pagine. Analizza anche fallimenti di generalizzazione e perdita di valori multipli. [R1] | La tua idea ha un precedente tecnico diretto: investire nell’estrattore e riutilizzarlo sulle pagine successive. | Il lavoro non certifica gli eventi padovani; uno script generato può funzionare su alcuni esempi e fallire su altri. |
| **FrugalGPT**, TMLR 2024, combina modelli in una cascata e usa un valutatore addestrato su esempi di correttezza. [R2] | Un controllo economico può aiutare a decidere quando spendere di più. | Il valutatore viene costruito e misurato: non basta chiedere a un modello piccolo se è sicuro. |
| **RouteLLM**, ICLR 2025, apprende quando scegliere un modello più forte o più debole usando dati di preferenza. [R3] | La scelta del modello può diventare una funzione misurabile del sistema. | I risultati su benchmark generali non dimostrano affidabilità su date, luoghi e cancellazioni. |
| **GLiNER**, NAACL 2024, mostra un modello compatto specializzato nel riconoscimento di entità nel testo. [R4] | “Piccolo” può significare specializzato: individuare nomi di luoghi o organizzazioni è un compito distinto dal ricostruire un evento completo. | Riconoscere due date non stabilisce a quali appuntamenti appartengano. |

La mia inferenza è che **la divisione dei compiti conti almeno quanto la dimensione del modello**. Questi studi giustificano un esperimento; non permettono di promettere una percentuale di risparmio o di accuratezza per WikiMeet.

## 3. L’architettura proposta

### Prima scegliere il modo di leggere ogni fonte

Per ogni fonte e per ogni diverso formato di pagina, cercherei nell’ordine:

1. **Un calendario ICS, un’API documentata o un’esportazione fornita dall’organizzatore.** Usare un parser del formato, conservando gli identificativi originali.
2. **Dati strutturati nella pagina**, per esempio JSON-LD di tipo `Event`. Confrontarli inizialmente con il contenuto visibile: possono essere incompleti o discordanti. Schema.org prevede date, organizzatore, luogo e stato dell’evento. [R5]
3. **HTML con una struttura ricorrente**, letto con selettori specifici per la fonte: un piccolo adattatore che traduce quella struttura nello schema WikiMeet.
4. **RSS per scoprire nuove pagine**, verificando nella pagina dell’appuntamento i dati mancanti. Una data di pubblicazione della notizia non va trattata come data dell’evento.
5. **PDF o immagini**, con un percorso dedicato che conservi pagina, posizione e collegamenti tra titoli, date e luoghi. L’OCR serve quando il testo non è disponibile; se il formato cambia spesso, può convenire una bozza prodotta da un modello grande e rivista da una persona.

Questa è una preferenza iniziale, da verificare per fonte. Un calendario apparentemente strutturato ma mantenuto male può essere meno utile di una pagina HTML chiara. **Nel registro locale non sono stati validati feed ICS, RSS o API:** la loro disponibilità è ancora da controllare.

### Usare il modello grande per costruire una capacità riutilizzabile

Il modello grande riceve più esempi reali della fonte: pagine semplici, casi difficili, pagine senza eventi e versioni successive. Propone le regole di estrazione, il codice e i controlli; una persona verifica i valori attesi dei casi di prova.

Il risultato dovrebbe essere un adattatore piccolo, versionato e leggibile, con:

- scoperta dei collegamenti, paginazione e lettura delle schede, quando necessarie;
- selettori e regole di normalizzazione espliciti;
- gestione di dati assenti, più orari e formati non riconosciuti;
- esempi salvati e risultati attesi controllati indipendentemente;
- motivazioni comprensibili quando la raccolta si ferma.

Un adattatore può coprire una famiglia di pagine; non va assunto che copra un intero dominio. Lo stesso modello può proporre test, ma **non deve essere l’unica autorità che decide le risposte corrette**: codice e test potrebbero condividere la stessa interpretazione sbagliata.

### Separare raccolta e pubblicazione

```mermaid
flowchart TD
    F["Pagina o feed"] --> P["Parser della fonte"]
    P --> V{"Controlli superati?"}
    V -->|Sì| B["Bozza con prove"]
    V -->|No| E["Coda delle eccezioni"]
    E --> M["Analisi del modello grande o di una persona"]
    M --> R["Revisione"]
    B --> R
    R -->|Approvazione| A["Archivio pubblicato"]
```

All’inizio si rivedono tutte le bozze. L’eventuale pubblicazione automatica si abilita in seguito, per una fonte e una classe di casi alla volta, dopo averne misurato la qualità. Gli avvisi del modello piccolo, se introdotto, aggiungono elementi alla coda delle eccezioni.

Il modello grande interviene su nuove fonti, nuovi formati, conflitti o casi difficili. Può produrre una bozza oppure una modifica al parser. Le modifiche al codice passano da test e revisione prima dell’attivazione; il testo delle pagine viene trattato come dato, non come istruzioni da eseguire.

### Rendere visibili anche gli errori silenziosi

Un parser può continuare a funzionare tecnicamente e leggere il campo sbagliato. Occorrono controlli su numero di risultati, campi assenti, blocchi non riconosciuti e cambiamenti delle date o dei luoghi. Per esempio, i contratti di Scrapy consentono controlli sul numero di elementi e sulla presenza di campi; la verifica dei loro valori richiede controlli aggiuntivi. [R8]

Conserverei per ciascun dato importante: valore originale, valore normalizzato, URL, estratto o posizione che lo sostiene. Per ogni acquisizione: momento del recupero, copia o impronta del contenuto e versione dell’adattatore. Questo permette di capire da dove nasce un errore e di riprodurlo.

Regole iniziali per WikiMeet:

- **Ora sconosciuta:** rimane assente; “tutto il giorno” è un’informazione diversa. Anche le linee guida Google sugli eventi distinguono una data senza ora da una falsa mezzanotte. [R7]
- **Fuso:** conservare il valore originale e applicare `Europe/Rome` agli appuntamenti locali quando il contesto lo consente, registrando l’assunzione. Evitare un offset fisso per tutto l’anno.
- **Serie e repliche:** conservare le singole occasioni esplicitamente documentate. Un intervallo di rassegna non autorizza a creare un evento per ogni giorno. Per ICS usare la semantica del formato: `DTEND` è esclusivo e le eccezioni delle ricorrenze hanno identificativi propri. [R6]
- **Pagina scomparsa:** segnala un problema di disponibilità, non prova una cancellazione. Un rinvio deve conservare il collegamento con l’appuntamento originale.
- **Correzione manuale:** non viene sovrascritta silenziosamente dall’importazione successiva; il conflitto va mostrato.
- **Fonte non leggibile:** registrare l’esito e fermare quell’importazione. Un modello più grande non recupera informazioni che non ha ricevuto.

Un oggetto JSON ben formato resta soltanto un oggetto ben formato: una data sbagliata può rispettare perfettamente lo schema.

## 4. Dove possono essere utili i modelli piccoli

Li proverei su testo già isolato e su domande ristrette, con la possibilità di rispondere “incerto”. La tabella è una proposta di impiego, non una dichiarazione di prestazioni già misurate.

| Compito | Impiego possibile | Limite operativo iniziale |
|---|---|---|
| Distinguere evento, notizia e bando | Ordinare la coda delle nuove pagine | Non scartare definitivamente una pagina sulla sola classificazione |
| Segnalare cambiamenti di significato | Leggere le parti cambiate e cercare rinvii, annullamenti o prenotazioni nuove | Segnalare il passaggio testuale; non modificare da solo data o stato |
| Proporre categorie | Assegnare poche etichette, come cinema o incontro | Categoria sconosciuta ammessa; nessun effetto sui dati essenziali |
| Individuare entità | Evidenziare un possibile luogo o organizzatore | Verificare a quale evento appartiene e distinguere la sede dai contatti |
| Confrontare possibili duplicati | Valutare coppie già selezionate dal codice | Proporre, senza unire automaticamente repliche o eventi diversi |
| Ordinare i casi da rivedere | Dare priorità alle anomalie più probabili | Non rendere invisibili i casi classificati come semplici |

I primi due esperimenti sensati sarebbero **classificazione delle pagine** e **segnalazione delle modifiche testuali**. Per entrambi va confrontato anche un sistema di regole semplici: il modello piccolo deve migliorare una base economica, non essere inserito per principio.

Non gli affiderei inizialmente la riscrittura di data, ora e luogo, la creazione di appuntamenti da pagine lunghe, l’unione definitiva dei duplicati o la decisione finale sulle cancellazioni. Una descrizione generata non è prioritaria: la nota è facoltativa nella prima bacheca e il collegamento ufficiale offre già il contesto.

### Il controllo “piccolo → grande” non deve essere l’unico passaggio

Se il piccolo non nota un errore, il grande non viene chiamato. Per questo proporrei tre vie di controllo:

1. Le anomalie certe del codice vanno in revisione indipendentemente dal giudizio del modello piccolo.
2. Il modello piccolo può aggiungere segnalazioni semantiche, riportando il testo che le giustifica.
3. Un campione dei casi passati e delle pagine scartate viene controllato comunque, per misurare gli errori sfuggiti.

Un’autovalutazione come `confidence: 0.98` non va interpretata come “98% di probabilità di correttezza” senza una verifica empirica. FrugalGPT e RouteLLM sono riferimenti per costruire e valutare un meccanismo di scelta; non sostituiscono esempi annotati sulle fonti di WikiMeet. [R2][R3]

Un modello piccolo specializzato o un classificatore addestrato diventa interessante dopo aver raccolto un insieme utile di correzioni. Non inizierei dal fine-tuning.

## 5. Applicazione alle fonti di Padova

Questi casi sono ricavati dal registro del 13 novembre 2026; non rappresentano una nuova ispezione del codice dei siti né una prova di scraping eseguita per questa nota.

| Fonte | Caso concreto da usare nella valutazione | Approccio candidato |
|---|---|---|
| **F11 · Cinema Lux** | [Minnie e Moskowitz](https://www.movieconnection.it/proiezione/minnie-e-moskowitz-john-cassavetes-usa-1971-114-vos/): il titolo contiene 1971, la proiezione verificata è del 12 novembre 2026 | Parser delle schede delle proiezioni; test sulla distinzione tra film e appuntamento |
| **F01 · Padova Cultura** | [Novembre Patavino](https://padovacultura.padovanet.it/it/attivita-culturali/novembre-patavino-2026): periodo 5 novembre–4 dicembre, con una rassegna da distinguere dalle singole iniziative | Adattatori distinti per schede semplici e programmi di rassegne |
| **F03 · Thermae Abano Montegrotto** | [Programma 9–15 novembre 2026](https://www.visitabanomontegrotto.com/wp-content/uploads/2014/12/Manifestazioni_dal_9_al_15_novembre_2026.pdf): più appuntamenti nello stesso PDF e percorso URL contenente 2014 | Analisi del formato PDF; confronto tra regole riutilizzabili e bozza assistita dal modello grande |
| **F22 · Monselice Turismo** | [Donne di quadri](https://www.monseliceturismo.it/donne-di-quadri-percorso-tra-arte-e-fantasia/): 15 novembre 2026, due turni alle 15:30 e 17:30 | Estrarre entrambe le occasioni, separando pubblicazione della notizia e svolgimento |

Partirei tecnicamente da **F11 e F22**, poi aggiungerei F01 e F03 per valutare la generalizzazione. È un ordine per l’esperimento: non modifica le priorità editoriali del registro.

**F27 · [PadovaOggi](https://www.padovaoggi.it/eventi/)** resta utile per scoprire appuntamenti, ma nel registro la lettura automatica era bloccata e la prova del 2026 era indiretta. Prima di investirci in un parser occorre verificare un accesso utilizzabile o una modalità di collaborazione. Non la sceglierei come prima fonte per misurare la qualità dell’estrazione: mescolerebbe problemi di accesso e problemi di interpretazione.

Le preferenze degli organizzatori e le condizioni di partecipazione restano dati da rispettare: un evento leggibile pubblicamente può richiedere tessera, prenotazione o contatto preliminare. Una categoria generata non deve cancellare queste condizioni.

## 6. Un esperimento piccolo che consenta di decidere

### Materiale e confronto

Prima recupererei **30–50 errori dei tentativi precedenti**, se disponibili, per capire dove nasce il rumore. Poi preparerei sulle quattro fonti un campione iniziale orientativo di **120–200 appuntamenti**, aggiungendo **30–50 pagine o blocchi senza eventi** e casi di dati assenti, più turni, rinvii, cancellazioni e cambi di formato.

I numeri sono una proposta di lavoro, non una soglia statistica di affidabilità. Se un caso raro non si trova, lo si dichiara non valutato; eventuali esempi artificiali restano separati dai risultati reali.

Una persona annota i valori attesi e le prove. I casi ambigui vengono rivisti prima di fare da riferimento. Si separano esempi di sviluppo ed esempi finali, preferendo un test su pagine o versioni successive nel tempo; copie dello stesso evento non devono finire nei due gruppi.

| Variante | Che cosa misura |
|---|---|
| **A · Parser + controlli in codice + revisione** | Base senza LLM durante l’estrazione ordinaria; comprende il costo di costruzione e manutenzione del parser |
| **B · Modello piccolo che estrae direttamente** | Riproduzione controllata dell’approccio iniziale |
| **C · Modello grande che estrae direttamente** | Quanto migliora l’estrazione spendendo di più per ogni documento |
| **D · Parser + controlli + modello grande sui casi difficili** | Valore della proposta principale rispetto ad A e C |
| **E · D con il controllo semantico piccolo** | Valore aggiunto effettivo del piccolo rispetto a D |

Per contenere il lavoro partirei da A, B e D; C può essere misurata sullo stesso sottoinsieme difficile. E si aggiunge quando la coda delle eccezioni è abbastanza ampia da giustificarla. I confronti vanno fatti sugli stessi contenuti acquisiti, registrando separatamente i fallimenti di accesso. Per B va conservata anche la configurazione originale, così da distinguere il beneficio della pulizia del testo dal cambio di modello.

### Misure da raccogliere

L’unità principale è **il singolo appuntamento**, non la pagina e non il film o la rassegna.

- **Precisione delle bozze:** quante bozze proposte corrispondono a eventi reali con dati essenziali corretti.
- **Copertura:** quanti appuntamenti presenti nel campione vengono trovati. Un estrattore che restituisce quasi nulla non è utile soltanto perché sbaglia poco.
- **Correttezza completa:** titolo, data, ora o sua assenza, luogo, URL e condizioni essenziali devono riferirsi alla stessa occasione. Riportare anche gli errori per campo.
- **Aggiornamenti:** contare separatamente cancellazioni false, rinvii persi e unioni errate di repliche.
- **Qualità del controllo piccolo:** anomalie rilevate, anomalie sfuggite e falsi allarmi; includere le pagine scartate nel campionamento.
- **Lavoro umano:** minuti di verifica e correzione per 100 appuntamenti, più tempo di riparazione dei parser.
- **Costo complessivo:** acquisizione, chiamate, sviluppo, manutenzione e revisione per appuntamento corretto pubblicato.

Separare la qualità **prima** e **dopo** la revisione: se una persona corregge tutto, il risultato finale può nascondere un importatore poco utile. Presentare i risultati per fonte e formato, con numeratori e denominatori. Un piccolo campione senza errori non dimostra affidabilità quasi perfetta.

La regola di decisione proposta è semplice: **aggiungere il modello piccolo soltanto se riduce lavoro o costo a qualità comparabile, senza peggiorare la copertura e la gestione degli errori importanti**. Per autorizzare pubblicazioni automatiche servirà un periodo ulteriore di osservazione; il primo esperimento serve soprattutto a scegliere l’approccio.

### Il conto economico corretto

```text
Costo per appuntamento corretto pubblicato =
  (sviluppo attribuito al periodo + manutenzione + acquisizione
   + chiamate ai modelli + revisione)
  / numero di appuntamenti corretti pubblicati nel periodo
```

Registrare anche le ore di volontariato, pur senza attribuire subito un prezzo. I danni degli errori residui vanno osservati separatamente: non sempre sono traducibili in euro.

Se tutte le richieste oggi andassero al grande, una cascata avrebbe un costo medio di chiamata `c_piccolo + q × c_grande`, con `q` frazione inoltrata. Il risparmio esiste solo se questo è inferiore a `c_grande`, a qualità accettabile. **Se invece il parser già risolve il caso, il piccolo aggiunge un costo:** deve far risparmiare controlli umani o intercettare errori utili. I costi di costruzione dell’adattatore si distribuiscono sulle raccolte successive, ma le riparazioni restano parte del conto.

## 7. Conseguenze per i microprogetti

Proporrei di precisare la fase di automazione della [roadmap](roadmap-microprogetti.md) in questo modo:

| Codice | Precisazione proposta |
|---|---|
| **C1 · Registro fonti** | Aggiungere formato effettivamente verificato, famiglie di pagine, stato dell’accesso, versione dell’adattatore e ultimo controllo riuscito |
| **G1 + C5 · Archivio e revisione** | Conservare prove, valori mancanti, correzioni e una coda delle eccezioni; distinguere stato della revisione e stato dell’evento |
| **C2 + C3 · ICS e RSS** | Implementare soltanto i formati disponibili nelle fonti scelte |
| **C4 · Estrazione AI** | Ridefinire come “adattatori delle fonti assistiti da AI e gestione dei casi difficili”; il piccolo diventa un esperimento opzionale |
| **C6 + C7 · Duplicati e aggiornamenti** | Proporre modifiche verificabili e preservare l’identità dell’appuntamento quando cambia data |
| **G8 · Monitoraggio** | Controllare anche qualità e copertura della raccolta, oltre al funzionamento tecnico |

Il prossimo passo concreto è **un adattatore per una fonte, un insieme di esempi controllati e un confronto del tempo di revisione con l’inserimento manuale**. Dopo questo passaggio si può decidere dove il modello piccolo meriti davvero di entrare.

## Riferimenti della ricerca

Consultati il **13 novembre 2026**. Le proposte di architettura, le priorità e il disegno dell’esperimento sono valutazioni per WikiMeet; non sono prescrizioni dei lavori citati.

- **[R1] Huang et al., AutoScraper**, EMNLP 2024. [Pubblicazione e PDF](https://aclanthology.org/2024.emnlp-main.141/). Generazione di estrattori riutilizzabili; analisi degli errori nella sezione 6.4.
- **[R2] Chen, Zaharia, Zou, FrugalGPT**, TMLR 2024. [Testo completo degli autori](https://lchen001.github.io/papers/2024_FrugalGPT_TMLR.pdf). Cascate di modelli, valutatore della risposta e ottimizzazione del compromesso tra costo e qualità.
- **[R3] Ong et al., RouteLLM**, ICLR 2025. [Pubblicazione](https://proceedings.iclr.cc/paper_files/paper/2025/hash/5503a7c69d48a2f86fc00b3dc09de686-Abstract-Conference.html). Scelta appresa tra modelli di diversa capacità.
- **[R4] Zaratiana et al., GLiNER**, NAACL 2024. [Pubblicazione e PDF](https://aclanthology.org/2024.naacl-long.300/). Riconoscimento di entità con un modello compatto specializzato.
- **[R5] Schema.org, Event**. [Definizione del tipo](https://schema.org/Event). Rappresentazione strutturata degli eventi e delle relative proprietà.
- **[R6] IETF, RFC 5545 — iCalendar**. [Specifica](https://www.rfc-editor.org/rfc/rfc5545). In particolare sezioni 3.6.1, 3.8.4.4 e 3.8.5 per eventi, istanze ricorrenti ed eccezioni.
- **[R7] Google Search Central, Event structured data**. [Documentazione](https://developers.google.com/search/docs/appearance/structured-data/event). Indicazioni su date, orari sconosciuti e stato degli eventi; le regole di ammissibilità nei risultati Google non definiscono il perimetro editoriale di WikiMeet.
- **[R8] Scrapy, Spider Contracts**. [Documentazione](https://docs.scrapy.org/en/latest/topics/contracts.html). Controlli sul risultato degli estrattori; esempio di strumenti disponibili, senza richiedere l’adozione di questo framework.
