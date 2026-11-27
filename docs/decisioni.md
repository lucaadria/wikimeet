# Registro delle decisioni

Versione 1 · 13 novembre 2026

Le decisioni sotto riportano quelle proposte in `docs/PIANO.md` §3.2. Il piano le presenta come proposte da approvare: l'approvazione esplicita di ciascuna spetta a Luca, secondo `docs/PIANO.md` §8. Fanno eccezione le voci marcate «adottata», già scelte nel corso del lavoro.

## ADR-01 · Repository del prodotto separato dal laboratorio LLM

- **Data:** 2026-11-13
- **Stato:** adottata
- **Decisione:** il repository del prodotto è separato dal laboratorio LLM. Il laboratorio sta in `C:\ai\wikimeet`; il prodotto ha una cartella propria (`C:\ai\wikimeet-bacheca` nella proposta originale). In questo ambiente il progetto vive nella radice del pacchetto, separata dal laboratorio.
- **Motivo:** il prodotto sarà pubblico, il laboratorio no. Le dipendenze sono diverse (`litellm`, `ollama`, `psutil` non servono al sito) e il `pyproject.toml` del laboratorio contiene nome ed email.
- **Alternative scartate:** stesso repository: i prompt funzionerebbero comunque, ma mescolerebbe due pubblici.

## ADR-02 · Archivio in file TOML validati con pydantic

- **Data:** 2026-11-13
- **Stato:** proposta
- **Decisione:** un file TOML per evento e uno per fonte, validati con pydantic. `tomllib` è nella libreria standard di Python 3.11.
- **Motivo:** G1 ammette «un file strutturato». I diff sono leggibili e si revisionano riga per riga; G3, G6 e G7 arrivano quasi gratis da git.
- **Alternative scartate:** YAML (PyYAML legge `20:30` senza virgolette come numero); SQLite come fonte primaria (binario, non rivedibile); foglio di calcolo (nessuna validazione); CMS o database server (prematuri).

## ADR-03 · Sito statico in Python con Jinja2, zero JavaScript in fase 1

- **Data:** 2026-11-13
- **Stato:** proposta
- **Decisione:** il sito è generato in Python; in fase 1 non usa JavaScript.
- **Motivo:** obiettivo 5; stessa lingua del resto del progetto, nessun secondo ecosistema.
- **Alternative scartate:** generatori esterni (Hugo, Astro, Eleventy); applicazione server.

## ADR-04 · L'unità pubblicata è la singola occorrenza

- **Data:** 2026-11-13
- **Stato:** proposta
- **Decisione:** un evento ha da una a n `occorrenze`, oppure un `periodo` per mostre e rassegne senza date singole.
- **Motivo:** la nota sull'estrazione chiede di distinguere opera, rassegna e singolo appuntamento. Un periodo non genera un evento al giorno.
- **Alternative scartate:** un record per pagina o per film.

## ADR-05 · Stato di revisione separato dallo stato dell'evento

- **Data:** 2026-11-13
- **Stato:** proposta
- **Decisione:** stato di revisione (`bozza`, `approvato`, `ritirato`) e stato dell'evento (`confermato`, `annullato`, `rinviato`) sono campi distinti.
- **Motivo:** rispondono a domande diverse: «l'abbiamo verificato?» e «si tiene?».
- **Alternative scartate:** un solo campo di stato.

## ADR-06 · Pubblicazione da CI

- **Data:** 2026-11-13
- **Stato:** adottata
- **Decisione:** la pubblicazione segue verifica, build, controlli e deploy, con una ricostruzione giornaliera. Hosting: repository su GitHub e sito pubblicato da GitHub Actions su GitHub Pages. Si parte dall'indirizzo `github.io` del repository, senza DNS; un dominio personalizzato si aggiunge in seguito. Il repository è pubblico.
- **Motivo:** pubblicazione ripetibile (G7). Il risultato è una cartella: cambiare hosting costa poco.
- **Alternative scartate:** AWS aziendale (mescola azienda e progetto personale); VPS (manutenzione).

## ADR-07 · Nessun LLM in esecuzione nelle fasi 1–2

- **Data:** 2026-11-13
- **Stato:** proposta
- **Decisione:** in fase 3 la raccolta ordinaria è codice; un modello grande serve a costruire e riparare gli adattatori, il modello piccolo locale resta un esperimento facoltativo.
- **Motivo:** è la proposta della nota sull'estrazione, con la sua regola: il piccolo entra solo se riduce lavoro o costo a qualità comparabile.
- **Alternative scartate:** estrazione diretta con modello piccolo (già provata: troppo rumore).

## ADR-08 · Dati e interfaccia in italiano, identificatori in inglese

- **Data:** 2026-11-13
- **Stato:** proposta
- **Decisione:** dati e interfaccia in italiano; identificatori del codice in inglese, tranne i campi che coincidono con le chiavi dell'archivio.
- **Motivo:** chi cura legge e scrive i file a mano.
- **Alternative scartate:** tutto in inglese; tutto in italiano.

## ADR-09 · Copie integrali delle pagine delle fonti solo in locale

- **Data:** 2026-11-13
- **Stato:** proposta
- **Decisione:** le copie integrali stanno in `data/`, non versionato; nel repository pubblico solo estratti minimi per i test.
- **Motivo:** non ridistribuire contenuti altrui.
- **Alternative scartate:** fixture complete nel repository.

## ADR-10 · Si raccolgono fatti essenziali e link

- **Data:** 2026-11-13
- **Stato:** proposta
- **Decisione:** si raccolgono fatti essenziali e link; niente descrizioni o immagini copiate. Rispetto di `robots.txt`, frequenza bassa, User-Agent con contatto. Le fonti «su adesione» si pubblicano solo dopo accordo.
- **Motivo:** obiettivo 3; nessuna fonte è stata ancora contattata.
- **Alternative scartate:** raccolta ampia senza regole.

## ADR-11 · Regola di pubblicazione iniziale delle fonti

- **Data:** 2026-11-13
- **Stato:** adottata
- **Decisione:** tutte le 27 fonti del registro hanno `regola = "aperta"` e `adesione = "non_contattata"`; si pubblicano fatti essenziali e link, con rimozione su richiesta dell'organizzatore. La regola si cambia per singola fonte modificando `archivio/fonti/Fnn.toml`.
- **Motivo:** deroga esplicita alla proposta del `PIANO.md` §8 (che indica `su_adesione` per F16 e F17 e `sospesa` per F27) e ad ADR-10 per F16 e F17, decisa da Luca il 2026-11-13; nessuna fonte è stata contattata.
- **Alternative scartate:** lasciare `su_adesione` a F16 e F17 e `sospesa` a F27 come proposto nel piano.

## ADR-12 · Eventi riservati ai soci

- **Data:** 2026-11-14
- **Stato:** adottata (decisione di Luca)
- **Decisione:** un evento che un'associazione pubblicizza sul proprio sito si inserisce in bacheca anche se la partecipazione è riservata ai soci. La condizione si riporta nella `nota`, con le parole dell'organizzatore.
- **Motivo:** l'informazione è già pubblica per scelta di chi organizza; la bacheca la rende trovabile e dichiara la condizione. Resta valida la rimozione su richiesta.
- **Alternative scartate:** escludere gli eventi dei circoli con tesseramento finché non c'è un accordo (proposta iniziale del piano per F16 e F17).

## ADR-13 · I test non fissano i dati vivi dell'archivio

- **Data:** 2026-11-14
- **Stato:** adottata
- **Decisione:** i test usano le fixture, una configurazione di prova (`tests/fixtures/wikimeet.toml`, `tests/fixtures/contenuti/`) e un'importazione del registro in una cartella temporanea. Dell'archivio di produzione verificano solo che sia valido e in forma canonica.
- **Motivo:** i test scritti il 13 novembre confrontavano l'archivio vivo con i valori di quel giorno (tutte le fonti «aperta», ultimo controllo al 2026-11-13, indirizzo `wikimeet.example`). La cura ordinaria — registrare un controllo, sospendere una fonte su richiesta, impostare l'indirizzo vero del sito — avrebbe fatto fallire la verifica.
- **Alternative scartate:** aggiornare i valori attesi dei test a ogni modifica dei dati.

## ADR-14 · Prima pubblicazione: bozze verificate sulle pagine delle fonti

- **Data:** 2026-11-14
- **Stato:** adottata
- **Decisione:** le 18 bozze con date future sono state confrontate una per una con la pagina della fonte il 14 novembre 2026 da Claude (Fable 5.2), su mandato di Luca; corrette dove la pagina dava dati più precisi (orari, indirizzi, pagina specifica dell'evento) e approvate con `revisione.da = "claude"`. Le 9 bozze con date già trascorse restano bozze.
- **Motivo:** andare online con eventi veri e controllati, lasciando scritto chi ha fatto il controllo.
- **Limiti:** il controllo ha riguardato la pagina di ogni evento, non l'intero calendario di ogni fonte: `ultimo_controllo` delle fonti resta al 2026-11-13. Luca può rivedere le schede con `uv run wm mostra <id>`.

## ADR-15 · Prima pubblicazione: indirizzo, contatto provvisorio, licenza

- **Data:** 2026-11-14
- **Stato:** adottata per indirizzo e contatto; **licenza da decidere** (spetta a Luca)
- **Decisione:** il repository è `github.com/lucaadria/wikimeet`, pubblico; il sito è su `https://lucaadria.github.io/wikimeet/`. Finché non esiste una casella di posta dedicata, il contatto per correzioni e rimozioni è la pagina delle segnalazioni del repository (`url_segnalazioni` in `wikimeet.toml`). Gli autori dei commit usano l'indirizzo «noreply» di GitHub. Nessuna licenza è ancora indicata.
- **Motivo:** andare online senza pubblicare un indirizzo personale né un recapito finto. Una segnalazione su GitHub richiede un account: è un limite accettato per il prototipo, da superare con `email_contatto`.
- **Da fare:** creare la casella dedicata e impostare `email_contatto`; scegliere le licenze di codice e dati (il piano, §8, suggerisce un parere per i dati).
- **Alternative scartate:** pubblicare l'indirizzo personale; rimandare la pubblicazione.
- **Aggiornamento, 2026-11-14:** Luca ha indicato il recapito `luca@lucaadria.it`: è ora `email_contatto` in `wikimeet.toml` e compare in ogni pagina. `url_segnalazioni` non è più impostato; le segnalazioni su GitHub restano possibili e sono citate nel README. La licenza è decisa in ADR-16.

## ADR-16 · Licenze: AGPL-3.0 per il codice, CC BY-SA 4.0 per dati e testi

- **Data:** 2026-11-14
- **Stato:** adottata (decisione di Luca)
- **Decisione:** il codice è distribuito con GNU AGPL versione 3 (`AGPL-3.0-only`); archivio, dati pubblicati, testi del sito e documentazione con Creative Commons BY-SA 4.0. I testi integrali sono in `LICENSE` e `LICENSE-CC-BY-SA-4.0.txt`; ambito ed esclusioni in `LICENZE.md`. La licenza compare nel piè di pagina del sito (`contenuti/piede.html`) e in `eventi.json` (`licenza_dati` in `wikimeet.toml`).
- **Motivo:** obiettivo 4, bene comune. L'AGPL obbliga a tenere aperte le modifiche anche quando il software è offerto solo come servizio in rete; la BY-SA consente il riuso dei dati impedendo che una versione derivata venga chiusa, e nella versione 4.0 copre anche il diritto europeo sulle banche dati.
- **Alternative scartate:** MIT e CC BY 4.0 (riuso più facile, ma anche dentro prodotti chiusi); nessuna licenza (nessuno potrebbe riusare nulla); «versione 3 o successive» per il codice (concede di più: si può sempre allargare in seguito, non restringere).
- **Limiti:** non è un parere legale; il piano (§8) suggeriva di chiederne uno per i dati. Una licenza aperta non si ritira per ciò che è già stato pubblicato. Finché l'autore è uno solo le versioni future possono cambiare licenza; con contributi di altri servirà il loro consenso.


## ADR-17 · Raccolta di base anticipata: solo salvataggi

- **Data:** 2026-11-24
- **Stato:** adottata (richiesta di Luca)
- **Decisione:** `wm raccogli` salva in `data/snapshot/` pagina elenco, pagine evento e pagine originali, con testo ripulito, link e prove di provenienza. Non crea bozze nell'archivio, non interpreta date o luoghi e non pubblica nulla. Le frasi elencate in `raccolta.toml` tolgono dal testo salvato il blocco più piccolo che le contiene; la copia HTML resta intatta. I domini in `solo_manuale` non vengono mai contattati, nemmeno come destinazione di un reindirizzamento.
- **Motivo:** anticipare la raccolta di base senza creare bozze né pubblicare. Il lavoro anticipa `fetch.py` e `snapshot.py` del pacchetto 08 e ne adotta le regole di recupero.
- **Alternative scartate:** fixture con contenuti di terzi nel repository (i test usano pagine sintetiche).
- **Limiti:** il confronto delle frasi è testuale; nessuna richiesta condizionale; i risultati di `data/` non sono versionati.

## ADR-18 · PadovaOggi: raccolta automatica

- **Data:** 2026-11-27
- **Stato:** adottata (decisione di Luca)
- **Decisione:** PadovaOggi (F27) è raccolta in automatico da `wm raccogli`, come le altre fonti: `padovaoggi.it` non è più in `solo_manuale`. Valgono le regole di recupero già in uso: controllo di `robots.txt`, ritardo tra le richieste, tetto di pagine, User-Agent con contatto. Si salvano fatti e link, non testi né immagini. Resta il vincolo di ADR-17: nessuna bozza e nessuna pubblicazione dalla raccolta.
- **Motivo:** scelta di Luca.
- **Limiti:** nessun permesso scritto è stato chiesto a Citynews; l'intestazione di `robots.txt` del sito contiene una nota di copyright sull'uso automatico dei contenuti. La decisione sostituisce ADR-17 su questo punto.

## ADR-19 · Aggregatore come fonte quando la pagina dell'organizzatore non è leggibile

- **Data:** 2026-11-27
- **Stato:** adottata (decisione di Luca)
- **Decisione:** quando l'unica pagina leggibile di un evento è un aggregatore, la scheda si può creare con `fonte.tipo_url = "aggregatore"`, `fonte.url` = pagina evento dell'aggregatore e `fonte.id` = codice dell'aggregatore nel registro. Serve una `nota` pubblica (massimo 160 caratteri) che dice da dove viene l'informazione, per esempio «Informazione da PadovaOggi; pagina dell'organizzatore non disponibile.». Data, ora e luogo devono essere presenti nei dati strutturati dell'aggregatore (oggetto JSON-LD `Event`) o chiaramente nel suo blocco di dettaglio; se un dato non è chiaro il campo resta assente e non si riempie con un'ipotesi. Non sono ammessi eventi il cui «organizzatore» è solo dedotto da testo libero, eventi con avvisi della raccolta su luogo o data mancanti, né pagine di biglietteria o social (Eventbrite, Facebook, Instagram, Vivaticket) come fonte. La scheda resta bozza: `revisione.da = "claude"` solo dopo aver confrontato titolo, data, ora e luogo con la pagina salvata, uno per uno. Quando la pagina dell'organizzatore diventa leggibile, si sostituisce la fonte e si toglie la nota. Lo strumento `wm bozza-da-raccolta` applica queste regole e non approva mai nulla.
- **Motivo:** aumentare gli eventi pubblicabili senza inventare dati: l'aggregatore è una fonte leggibile e tracciabile, e la nota dichiara il limite a chi legge.
- **Alternative scartate:** pubblicare solo eventi con pagina dell'organizzatore leggibile (meno eventi); usare l'aggregatore senza nota (provenienza non dichiarata); dedurre luogo e data da testo libero (rischio di dati inventati).
- **Limiti:** la qualità dipende dai dati strutturati dell'aggregatore; la nota standard è generata dallo strumento e va rivista se la fonte cambia; l'approvazione resta sempre manuale.
