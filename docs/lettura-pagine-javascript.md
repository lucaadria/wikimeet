# Pagine che richiedono JavaScript: confronto

Nota del 2026-11-27, pacchetto 12. Serve a decidere, con Luca, come leggere le pagine che il recupero semplice non interpreta. Nessuna dipendenza è stata aggiunta.

## Che cosa si è provato

| Pagina | Che cosa fa la pagina | Esito del recupero semplice |
|---|---|---|
| Cinema Rex | La pagina chiama `https://www.cinemarex.it/pages/rexJsonCompact.php` e costruisce l'evento dal JSON | **Funziona.** Il JSON è pubblico (robots.txt assente), contiene titolo, durata e `eventi[].inizio` in millisecondi Unix (fuso `Europe/Rome`). La sede è il cinema stesso. |
| Teatro Stabile del Veneto | App Vue; la pagina contiene solo un modello con segnaposto e chiama `https://api.teatrostabileveneto.it/api/Public/eventdetail` in POST con `{hsEventId, lang}` | **Non funziona ancora.** Tentativi con `1693|878`, `1693_878`, `878`, `1693` e lo slug completo restituiscono `error: true`; `geteventdetailsex?externalid=1693|878` restituisce `[]`. Serve l'identificativo interno corretto oppure un browser. |
| OPAC Montegrotto Terme | Pagina di verifica del browser («Verifica del browser in corso / Checking your browser») | **Non si legge** con una richiesta semplice. Il controllo non va aggirato: la pagina resta da copiare a mano. |

## Le tre strade

1. **Browser senza interfaccia (per esempio Playwright).**
   - Dimensione: il pacchetto Python è piccolo, ma i browser si scaricano a parte (circa 150 MB per Chromium; Firefox e WebKit simili, secondo il browser scelto).
   - Windows 11: supportato. Linux/CI: supportato, ma l'installazione richiede un passaggio in più (`playwright install --with-deps`).
   - Licenza: Playwright è Apache-2.0; i browser scaricati seguono le proprie licenze (Chromium e Firefox open source).
   - Costo: nuova dipendenza e un binario esterno da aggiornare; più lento e più fragile. Non risolve comunque l'OPAC, perché il controllo del browser non va aggirato.
2. **Leggere i dati che la pagina carica da sé (endpoint JSON o dati incorporati).**
   - Nessuna nuova dipendenza: il recupero accetta ora `application/json` quando glielo si chiede (`kind="json"`); il comportamento predefinito resta solo HTML.
   - Funziona per Cinema Rex: `wm raccogli --json CinemaRex` salva i byte intatti e il parser produce i candidati (pacchetto 14).
   - Per il Teatro Stabile serve ancora scoprire l'identificativo interno giusto: è un lavoro di ricognizione sull'API, non una dipendenza.
   - Non risolve l'OPAC.
3. **Non fare nulla d'automatico e mettere queste fonti tra quelle da copiare a mano.**
   - Nessuna dipendenza, nessun rischio, nessun dato inventato.
   - Il rapporto di raccolta elenca la pagina come «copia manuale necessaria».

## Proposta

- Cinema Rex: strada 2, **implementata** nel pacchetto 14 (lettura JSON e parser). Manca solo l'accettazione della fonte F28 da parte di Luca: finché non c'è, i candidati si stampano con `--a-secco` e non diventano schede.
- Teatro Stabile: strada 3 per ora, con una ricognizione successiva dell'API (strada 2) prima di considerare un browser.
- OPAC Montegrotto: strada 3, sempre. La verifica del browser non si aggira.

Il recupero HTML resta il comportamento predefinito; il lettore JSON si attiva solo su richiesta esplicita di una sorgente configurata in `raccolta.toml`.
