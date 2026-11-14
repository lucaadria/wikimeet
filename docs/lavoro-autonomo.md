# Lavoro autonomo del 2026-11-13

Mandato dato da Luca: lavorare a lungo e in profondità sui pacchetti 01–05,
in autonomia, con un budget di spesa su DeepSeek da usare bene.

## Cosa posso fare senza chiedere

- leggere il codice e la documentazione, eseguire comandi e test;
- scrivere e rafforzare test, correggere difetti dimostrati;
- aggiornare la documentazione tecnica e il registro delle correzioni;
- fare commit locali, separati per blocco di lavoro.

## Cosa non posso fare

- push, deploy, pubblicazione, creazione di repository esterni;
- cambiare regole di pubblicazione, licenze, dati personali, schema dei dati;
- aggiungere dipendenze senza approvazione;
- superare i gate del piano o prendere decisioni editoriali.

## Regole di lavoro

1. Ogni correzione nasce da una prova concreta: un ingresso che produce un
   risultato sbagliato, oppure una mutazione che i test non intercettano.
2. Ogni blocco termina con `uv run wm verifica` senza errori.
3. Le prove distruttive si fanno su Copie in `/tmp`, mai sul repository.
4. I dubbi non dimostrati restano tali: non diventano difetti per comodità.
5. Il rapporto finale distingue ciò che è stato eseguito da ciò che è stato
   solo scritto.

## Diario

| Blocco | Attività | Esito |
|---|---|---|
| 1 | Istituzione del mandato | fatto |
| 2 | Mutation testing sistematico | 60 mutazioni, 0 sopravvissute |
| 3 | Sicurezza e portabilità | due iniezioni di opzioni corrette; test |
| 4 | Accessibilità statica | contrasto minimo 6,36:1; guardie CSS |
| 5 | Stress test | 1.000 eventi; build 0,22 s |
| 6 | Documentazione e workflow | test comandi, orari, sintassi bash |
| 7 | Pagina 404 su GitHub Pages | corretta con `url_base` |
| 8 | Fuso orario e console Windows | «oggi» in Europe/Rome; messaggi cp1252 |
| 9 | Verifica finale e commit | 267 test, seconda prova di ripristino |
| 10 | Importazione dei riscontri del registro | 27 bozze, 27 fonti, 0 errori |
| 11 | Anteprima delle bozze e verifica finale | 272 test, sito valido, nessun duplicato |

Il dettaglio è in `docs/revisione-autonoma-2026-11-13.md`.
