# WikiMeet — piano di sviluppo

Versione 1 · 13 novembre 2026 · Stato: **proposta da approvare**
Basato su: obiettivi, ordine dei 50 microprogetti, registro delle 27 fonti, nota sull'estrazione, mockup, dossier sugli LLM locali (copie in `docs/riferimenti/`).

## 1. In sintesi

- **Cosa si costruisce per primo.** La fase 1 della roadmap: una pagina pubblica con gli eventi di Padova ordinati per giorno e il link alla fonte più ufficiale. Niente account, niente server applicativo, niente LLM in esecuzione.
- **Con cosa.** Un archivio di file di testo versionati in git, un generatore di sito statico in Python, una pubblicazione automatica con controlli.
- **Chi scrive il codice.** Claude Sonnet dentro Claude Code, un pacchetto di lavoro per sessione, guidato dai file in `prompts/`. Tu approvi i piani, annoti i casi di riferimento, leggi i diff e curi la bacheca.
- **Quanto è dettagliato.** Le fasi 1–3 (24 microprogetti su 50) hanno prompt pronti. Le fasi 4–7 hanno un solo prompt di progettazione: introducono account e dati personali, cambiano l'architettura e dipendono da ciò che si impara prima.
- **Dove sta il rischio.** Non nel codice: nella continuità della cura editoriale e nel rapporto con gli organizzatori (§7).

## 2. Dagli obiettivi ai vincoli verificabili

Ogni obiettivo diventa una regola che il codice o la pipeline possono controllare. Le regole operative complete sono in `CLAUDE.md`.

| Obiettivo | Vincolo di progetto | Dove si verifica |
|---|---|---|
| 1 · Scoperta: bacheca chiara, affidabile, aggiornata | Ogni evento pubblicato ha una fonte ufficiale e la data dell'ultimo controllo. Un dato sconosciuto resta assente. Gli eventi conclusi escono dalla lista, gli annullamenti restano visibili. La pagina dichiara quando la bacheca è stata rivista l'ultima volta e avvisa se è vecchia. | Validatore dell'archivio, test del generatore, controllo pianificato |
| 2 · Incontri reali | Il modello dati distingue da subito `ufficiale` e `ritrovo`. Le funzioni sociali arrivano in fase 5, dopo una prova fatta a mano (§7, punto 7). | Schema; gate C |
| 3 · Socialità rispettosa | Le preferenze di pubblicazione di ogni fonte sono applicate dal codice: una fonte sospesa sparisce al build successivo. Contatto per correzioni e rimozioni su ogni pagina. Condizioni d'ingresso riportate come dichiarate, mai etichette inventate. | Regola di pubblicazione, test |
| 4 · Bene comune | Repository pubblico, licenze aperte, registro delle decisioni, dati esportabili (`eventi.json`), nessun vincolo a un fornitore: il risultato è una cartella di file statici. | Struttura del repo; ADR-06 |
| 5 · Semplice, accessibile, leggerissima | Fase 1 senza JavaScript. Nessuna richiesta a terze parti, nessun cookie, nessun tracciamento. Budget di peso per pagina. WCAG 2.2 AA. Ordine sempre cronologico: niente posizioni a pagamento, niente meccanismi di trattenimento. | `wm verifica-sito`, CSP nella pagina |

## 3. Architettura

### 3.1 Fasi 1–3: archivio in file e sito statico

```mermaid
flowchart LR
    C["Curatore"] -->|"wm nuovo / approva"| A["archivio/ — TOML in git"]
    I["Adattatori delle fonti (fase 3)"] -->|"bozze con prove"| A
    A --> V["wm verifica"]
    V -->|"ok"| B["wm costruisci"]
    B --> D["dist/ — HTML, eventi.json, .ics"]
    D --> H["Hosting statico"]
    H --> P["Persone, dal telefono"]
    P -->|"link"| O["Fonte ufficiale"]
    M["Controllo pianificato"] -.->|"raggiungibilità e freschezza"| H
```

La revisione è la stessa per inserimenti manuali e bozze importate: un file passa da `bozza` ad `approvato`. Git fornisce storia, permessi, copia di sicurezza e ritorno alla versione precedente.

### 3.2 Decisioni proposte

Sigla ADR per non confonderle con i microprogetti D1–D7 né con le decisioni D1–D10 del registro sugli LLM locali. Formato del tuo registro: decisione · motivo · alternative scartate.

| ADR | Decisione | Motivo | Scartate |
|---|---|---|---|
| 01 | Repository del prodotto separato dal laboratorio LLM in `C:\ai\wikimeet` (per esempio `C:\ai\wikimeet-bacheca`) | Il prodotto sarà pubblico, il laboratorio no. Dipendenze diverse (litellm, ollama, psutil non servono al sito). `pyproject.toml` del laboratorio contiene nome ed email. | Stesso repo: i prompt funzionano comunque, ma mescola due pubblici |
| 02 | Archivio = un file TOML per evento e uno per fonte, validati con pydantic | G1 ammette «un file strutturato». Diff leggibili, revisione riga per riga. G3, G6 e G7 arrivano quasi gratis da git. `tomllib` è nella libreria standard di Python 3.11. | YAML (PyYAML legge `20:30` senza virgolette come numero); SQLite come fonte primaria (binario, non rivedibile); foglio di calcolo (nessuna validazione); CMS o database server (prematuri) |
| 03 | Sito statico generato in Python con Jinja2; zero JavaScript in fase 1 | Obiettivo 5. Stessa lingua del resto, nessun secondo ecosistema. | Generatori esterni (Hugo, Astro, Eleventy); applicazione server |
| 04 | L'unità pubblicata è la singola occorrenza. Un evento ha 1..n `occorrenze` oppure un `periodo` (mostre, rassegne senza date singole) | Nota sull'estrazione: distinguere opera, rassegna e singolo appuntamento. Un periodo non genera un evento al giorno. | Un record per pagina o per film |
| 05 | Stato di revisione (`bozza`, `approvato`, `ritirato`) separato dallo stato dell'evento (`confermato`, `annullato`, `rinviato`) | Sono domande diverse: «l'abbiamo verificato?» e «si tiene?» | Un solo campo di stato |
| 06 | Pubblicazione da CI: verifica → build → controlli → deploy, più una ricostruzione giornaliera. Hosting statico; proposta iniziale GitHub Pages | Pubblicazione ripetibile (G7). Il risultato è una cartella: cambiare hosting costa poco. | AWS aziendale (mescola azienda e progetto personale); VPS (manutenzione) |
| 07 | Nessun LLM in esecuzione nelle fasi 1–2. In fase 3 la raccolta ordinaria è codice; un modello grande serve a costruire e riparare gli adattatori; il modello piccolo locale resta un esperimento facoltativo | È la proposta della nota sull'estrazione, con la sua regola: il piccolo entra solo se riduce lavoro o costo a qualità comparabile | Estrazione diretta con modello piccolo (già provata: troppo rumore) |
| 08 | Dati e interfaccia in italiano; identificatori del codice in inglese, tranne i campi che coincidono con le chiavi dell'archivio | Chi cura legge e scrive i file a mano | Tutto in inglese; tutto in italiano |
| 09 | Copie integrali delle pagine delle fonti solo in locale (`data/`, non versionato); nel repo pubblico solo estratti minimi per i test | Non ridistribuire contenuti altrui | Fixture complete nel repo |
| 10 | Si raccolgono fatti essenziali e link. Niente descrizioni o immagini copiate. Rispetto di `robots.txt`, frequenza bassa, User-Agent con contatto. Fonti «su adesione» pubblicate solo dopo accordo | Obiettivo 3; nessuna fonte è stata ancora contattata | Raccolta ampia senza regole |

### 3.3 Modello dati in un esempio

Lo schema completo è nel prompt 01, che produce `docs/modello-dati.md`. Dati presi dal riscontro F11 del registro.

```toml
schema = 1
id = "minnie-e-moskowitz-k7qd"      # immutabile; coincide con il nome del file
tipo = "ufficiale"                  # "ritrovo" è riservato alla fase 5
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
ora_inizio = "20:30"                # assente se sconosciuta: mai un valore di ripiego
stato = "confermato"
```

### 3.4 Struttura del repository

```
CLAUDE.md               regole permanenti per Claude Code
wikimeet.toml           configurazione del sito (nome, città, contatto, finestra di giorni)
archivio/eventi/AAAA/   un file per evento
archivio/fonti/         un file per fonte (F01…F27), con le preferenze di pubblicazione
archivio/categorie.toml elenco chiuso delle categorie
contenuti/              testi delle pagine fisse (regole, chi siamo)
src/wikimeet/archive/   modelli, lettura e scrittura, validazione
src/wikimeet/site/      generatore, template, stile
src/wikimeet/ingest/    recupero e adattatori (fase 3)
src/wikimeet/cli.py     comando `wm`
tests/                  test e fixture
docs/                   piano, decisioni, modello dati, guida del curatore, operazioni
prompts/                prompt dei pacchetti di lavoro
data/  dist/            dati locali e sito generato: non versionati
```

### 3.5 Quando l'architettura cambia

Il primo componente lato server compare quando serve ricevere qualcosa dalle persone: forse le segnalazioni (fase 2, da decidere nel prompt 07), di certo account e ritrovi (fasi 4–5).

Direzione ipotizzata, da confermare nel prompt 11: la bacheca pubblica resta statica; un servizio piccolo gestisce identità, ritrovi e segnalazioni; l'archivio passa a un database quando gli organizzatori modificano i propri eventi (D3), con esportazione periodica in file per conservare la trasparenza.

Per le donazioni (fase 7) non si costruisce un sistema di pagamento: si rimanda a un servizio esistente. Il bilancio pubblico (F3) può essere una pagina statica generata da un file, anche molto prima della fase 7.

## 4. Come si lavora con Claude Sonnet

### 4.1 Ruoli

| Chi | Fa | Non fa |
|---|---|---|
| Claude Sonnet (Claude Code) | Piano di dettaglio di ogni pacchetto, codice, test, documentazione tecnica | Decidere l'architettura, fissare da solo i valori attesi dei test su dati reali, pubblicare |
| Modello più capace (facoltativo) | Pianificazione dei pacchetti 01, 08 e 11; revisione indipendente dei pacchetti critici | Scrivere il grosso del codice |
| Tu | Approvare i piani, annotare i casi di riferimento, leggere i diff, curare la bacheca, parlare con le fonti | — |
| LLM locali L1 e L2 | Nulla nelle fasi 1–2; esperimento facoltativo in fase 3 | Scrivere il codice del prodotto |

### 4.2 Configurazione

- `.claude/settings.json` imposta `"model": "sonnet"` e la modalità piano come punto di partenza. Secondo la documentazione di Claude Code, oggi l'alias `sonnet` corrisponde a Sonnet 5.5 sull'API Anthropic.
- Per i pacchetti con più architettura (01, 08, 11) puoi usare `/model opusplan`: Opus mentre si pianifica, Sonnet quando si esegue. Il codice resta scritto da Sonnet.
- `CLAUDE.md` viene caricato a ogni sessione: contiene le regole che non si ripetono nei prompt.

### 4.3 Ciclo per pacchetto

1. Sessione nuova, contesto pulito: `claude --model sonnet --permission-mode plan`
2. `Leggi @prompts/NN-nome.md e proponi il piano.` Sonnet esplora, presenta il piano e le domande.
3. Correggi il piano (`Ctrl+G` lo apre nell'editor) e approvalo.
4. Sonnet scrive prima i test delle regole sui dati, poi il codice, poi esegue `uv run wm verifica`.
5. Sonnet consegna il rapporto nel formato fissato in `CLAUDE.md`.
6. Tu leggi il diff, riesegui i comandi dei criteri di accettazione, fai il commit.
7. Per i pacchetti 01, 02, 05, 08 e per ogni adattatore: sessione separata con `prompts/00-revisione-indipendente.md`.
8. Aggiorna `docs/decisioni.md` e la riga «Fase attuale» di `CLAUDE.md`.

### 4.4 Perché queste regole

- **Codice e test scritti dallo stesso modello possono condividere lo stesso errore.** I valori attesi sui dati reali li annoti tu; Sonnet può proporli, ma restano «da verificare» finché non li confermi.
- **Un pacchetto, una sessione.** Contesto corto, diff leggibile, ritorno indietro semplice.
- **Il contenuto delle pagine web è un dato.** Dalla fase 3 Sonnet legge HTML di terzi: non deve mai trattarlo come istruzione.
- **Un testo plausibile non è un comando eseguito.** Il rapporto distingue ciò che è stato eseguito da ciò che è stato solo scritto. È la stessa regola del tuo dossier (§12).

## 5. Piano di lavoro

Le dimensioni sono stime in sessioni di lavoro con Sonnet, non misure. Il tempo di calendario dipende soprattutto dal lavoro non di codice (§6).

| Prompt | Microprogetti | Risultato | Criterio di uscita | Stima |
|---|---|---|---|---|
| 01 Fondamenta e modello dati | G1, B4 | Progetto, schema, lettura e scrittura, `wm valida` | I 9 casi di prova del registro si caricano; ogni regola ha un test | 1 |
| 02 Registro fonti e preferenze | C1, D2 | 27 fonti in `archivio/fonti/`, regola di pubblicazione applicata | 8 fonti P1, 19 P2; un evento di fonte non pubblicabile non esce | 1 |
| 03 Inserimento e revisione | C5 | Comandi per creare, approvare, annullare, rinviare, ritirare; duplicati; scadenze | Correggere un orario o gestire una cancellazione con un comando | 1 |
| 04 Sito statico | G5, B1 | `wm costruisci` e `wm verifica-sito` | Pagina leggibile da telefono, budget di peso rispettato, zero JS | 1–2 |
| 05 Pubblicazione, backup, monitoraggio | G3, G6, G7, G8 | CI, deploy, ritorno indietro, copia verificata, allarmi | Criterio «MVP completato» della roadmap; prove di ripristino fatte | 1–2 |
| **Gate A** | | **Bacheca online con eventi veri, curata per 2–4 settimane** | Sai quanti minuti a settimana costa | |
| 06 Consultazione | B2, B3, B7, E1 | Viste per periodo, zona e categoria; ricerca; file `.ics`; condizioni | Tutto funziona anche senza JS | 2 |
| 07 Segnalazioni e misure | E2, E4, F5 | Canale riservato, coda, `wm statistiche` | Scelta del canale registrata in un ADR | 1–2 |
| **Gate B** | | **Roadmap: lista consultata e aggiornata con continuità; chiaro il lavoro ripetitivo** | `wm statistiche` indica le fonti su cui intervenire | |
| 08 Infrastruttura d'importazione | C4 ridefinito, base di C7 | Recupero educato, interfaccia degli adattatori, prove per campo, coda delle eccezioni, `wm valuta` | Nessuna bozza importata si pubblica senza approvazione | 2–3 |
| 09 Adattatore per una fonte | C2, C3 o C4 secondo il formato | Un adattatore con casi annotati; ordine F11, F22, F01, F03 | Roadmap: bozze corrette senza più lavoro dell'inserimento manuale | 1–2 per fonte |
| 10 Duplicati, aggiornamenti, ricorrenze | C6, C7, D6 | Proposte di unione e di correzione, serie | Nessuna unione o cancellazione automatica | 2 |
| **Gate C** | | **Prima di account e dati personali** | Precondizioni del §8 soddisfatte | |
| 11 Progettazione fasi 4–7 | G2, G4, E3, E5, D1… | ADR, inventario dei dati, modello delle minacce; nessun codice | Proposta dei prompt successivi | 1 |

## 6. Lavoro che non è codice e blocca il rilascio

| Cosa | Serve per | Nota |
|---|---|---|
| Criteri editoriali: che cosa entra in bacheca e che cosa no | Coerenza delle approvazioni | Una pagina; Claude può preparare la bozza |
| Testi di «Regole» e «Chi siamo», con il contatto per correzioni e rimozioni | Pacchetto 04; microprogetto D2 | |
| Regola di pubblicazione per ciascuna fonte (§8) | Pacchetto 02 | Senza, nulla si pubblica |
| Primo contatto con le fonti, a partire da quelle «su adesione» | Obiettivo 3 | Il pacchetto 02 prepara una bozza di messaggio |
| Dominio e casella di posta | Pacchetto 05 | |
| Licenze per codice e dati | Rendere pubblico il repo | |
| Routine di cura: fonti P1 due volte a settimana | Obiettivo 1 | Dal registro delle fonti |
| Casi annotati per la fase 3: 120–200 appuntamenti e 30–50 pagine senza eventi | Pacchetti 08–09 | Numeri orientativi della nota sull'estrazione |

## 7. L'avvocato del diavolo

1. **«Il problema non è il software.»** Una bacheca ferma tradisce l'obiettivo 1 più di una bacheca spartana. Per questo il sito va online dopo cinque pacchetti, l'automazione arriva dopo, e la pagina avvisa da sola quando la revisione è vecchia.
2. **«Otto fonti a mano, due volte a settimana: reggi?»** Se la risposta è incerta, parti con tre o quattro fonti P1. Una lista piccola e affidabile vale più di una ampia e stantia. La misura che decide è il numero di minuti a settimana.
3. **«State pubblicando eventi altrui senza averlo chiesto.»** È il punto dove l'obiettivo 3 può essere contraddetto fin dal primo giorno. Il piano risponde con ADR-10, con la sospensione immediata di una fonte e con il contatto in ogni pagina. Non sostituisce il parlare con gli organizzatori.
4. **«I file TOML in git non vanno bene per un curatore non tecnico.»** Vero. Vanno bene finché il curatore sei tu. Il segnale per cambiare è l'arrivo di una seconda persona che non usa git.
5. **«Sonnet scrive codice e test con lo stesso equivoco.»** Vedi §4.4. I casi limite vengono dal registro: l'anno 1971 nel titolo, il 2014 nell'URL di un PDF del 2026, i due turni nello stesso giorno, la rassegna che non è un evento quotidiano.
6. **«Un bene comune ospitato da un fornitore commerciale.»** Il risultato è una cartella e il repo ha una copia altrove (pacchetto 05). Le esecuzioni pianificate di GitHub Actions non sono garantite e si disattivano dopo 60 giorni senza attività nel repository: il controllo di freschezza serve anche a questo.
7. **«L'obiettivo 2 arriva solo in fase 5.»** La prova più economica non richiede codice: dopo il gate A, condividi nella chat degli amici il link a un evento della bacheca e chiedi chi viene. Se nessuno risponde, la fase 5 va ripensata prima di costruirla.
8. **«C'è una sola persona.»** Il ricorso (E5) richiede qualcuno diverso da chi ha deciso. Moderazione e accoglienza pesano sempre sugli stessi. Prima della fase 4 servono almeno due persone.
9. **«Il laboratorio LLM è una distrazione.»** L1 e L2 non sono sul percorso critico della bacheca. Restano un binario laterale finché un adattatore non produce una coda di eccezioni abbastanza ampia da giustificare l'esperimento.

## 8. Decisioni che spettano a te

**Prima del pacchetto 01**

1. Repository separato o quello esistente (ADR-01).
2. Repository pubblico da subito? Licenze per codice e dati. Non sono un avvocato: la scelta della licenza dei dati merita un parere, perché in Europa le banche dati hanno una tutela propria.

**Prima del pacchetto 02** — regola di pubblicazione iniziale. Proposta coerente con le note del registro:

| Regola | Fonti | Significato |
|---|---|---|
| `aperta` | F01–F15, F18–F26 | Enti pubblici, università, musei, sale e reti con programmazione pubblica: fatti essenziali e link, con rimozione su richiesta |
| `su_adesione` | F16, F17 | Circoli con tesseramento: il registro chiede di concordare prima |
| `sospesa` | F27 | Fonte di scoperta; l'evento si pubblica con il link dell'organizzatore |

**Prima del pacchetto 05** — hosting e dominio (ADR-06).

**Prima del pacchetto 07** — canale delle segnalazioni: posta elettronica o modulo.

**Prima della fase 4 (gate C)**

- Soggetto che raccoglie donazioni ed è titolare dei dati personali. Con account e ritrovi WikiMeet tratta dati personali: serve un parere legale.
- Informativa, regole di moderazione, procedura di ricorso.
- Almeno due persone per moderazione e ricorsi.

## 9. Riferimenti

- Claude Code — [modelli e alias](https://code.claude.com/docs/en/model-config.md), [modalità di permesso e modalità piano](https://code.claude.com/docs/en/permission-modes.md), [CLAUDE.md](https://code.claude.com/docs/en/memory.md), [comandi e skill](https://code.claude.com/docs/en/skills.md). Consultati il 13 novembre 2026.
- GitHub Pages — [limiti d'uso](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits). Condizioni da ricontrollare al momento dell'attivazione.
- Documenti di progetto in `docs/riferimenti/`: obiettivi, roadmap dei microprogetti, registro delle fonti, nota sull'estrazione, ostacoli, mockup.
