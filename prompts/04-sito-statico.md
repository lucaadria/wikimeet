# 04 · Sito statico

Microprogetti: **G5** interfaccia essenziale · **B1** lista pubblica per giorno
Dipende da: 01, 02, 03. Segui il protocollo di lavoro di `CLAUDE.md`, in particolare «Regole sul sito».

## Contesto

Il primo prodotto è una pagina con la lista degli eventi, poche informazioni essenziali e il link alla fonte ufficiale. Deve aprirsi in fretta da un telefono qualunque, con connessione lenta, lettore di schermo o JavaScript disattivato.

Riferimento visivo: `docs/riferimenti/mockup.png`, **solo la schermata di sinistra**. Le parti del mockup che richiedono funzioni future non si realizzano ora: «Accedi», «I miei ritrovi», ricerca, «Cambia» città, «N persone si organizzano», «Proponi un evento».

## Risultato atteso

1. `src/wikimeet/site/`: generatore, template Jinja2 (dipendenza `jinja2`, già approvata), stile.
2. `wikimeet.toml` nella radice, con: `nome_sito`, `citta`, `url_base`, `email_contatto`, `giorni_in_home` (14), `giorni_avviso_revisione` (7), `fuso` (`Europe/Rome`).
3. `contenuti/regole.html` e `contenuti/chi-siamo.html`: frammenti HTML con testo segnaposto evidente, che Luca sostituirà.
4. Comandi `wm costruisci`, `wm verifica-sito`, `wm anteprima`; `wm verifica` esteso con build e controlli del sito in una cartella temporanea.

## Pagine

| Percorso | Contenuto |
|---|---|
| `/` | Occorrenze da oggi per `giorni_in_home` giorni, raggruppate per giorno. Sotto, la sezione dei periodi. |
| `/tutti/` | Tutte le occorrenze future e tutti i periodi non conclusi. |
| `/fonti/` | Per ogni fonte pubblicabile: nome con link, curatore, data dell'ultimo controllo. Trasparenza su da dove vengono i dati. |
| `/regole/`, `/chi-siamo/` | I frammenti di `contenuti/`. «Chi siamo» mostra il contatto per correzioni e rimozioni. |
| `/eventi.json` | Le stesse voci pubblicate, come dati aperti: solo campi pubblici, mai `nota_interna` né `revisione.da`. |
| `/404.html`, `/robots.txt` | Minimi. |

## Contenuto della lista

- Un titolo `h2` per giorno, nella forma «Sabato 14 novembre»; il primo giorno è marcato «Oggi» se coincide con la data di build. Nomi di giorni e mesi da una tabella interna.
- Collegamenti interni in cima: «Oggi», «Domani», «Questa settimana». Se per oggi non c'è nulla, il testo è «Nessun evento in bacheca per oggi»: la bacheca non afferma che in città non succeda niente.
- Per ogni occorrenza:
  - il titolo, che è il link a `fonte.url`;
  - una riga con ora, luogo e categoria separati da « · ». Ora: `18:00`, oppure `18:00–19:30`, oppure «Tutto il giorno» se dichiarato, oppure «Orario non indicato». Luogo: `zona` se presente, altrimenti `comune`, preceduto da `luogo.nome` se c'è spazio;
  - la `nota`, se presente;
  - lo stato a parole, prima del titolo, se non è confermato: «Annullato», «Rinviato» più `nota_stato`;
  - «via NOME FONTE» quando `tipo_url = "aggregatore"`, perché la fonte resti riconoscibile.
- Ordine dentro il giorno: per ora; le occorrenze senza ora dopo quelle con ora; poi per titolo.
- Sezione «Mostre, rassegne e periodi»: i periodi con `al >= oggi`, ordinati per `dal`, nella forma «dal 5 novembre al 4 dicembre». Un periodo non compare mai dentro i giorni.
- Piè di pagina su ogni pagina: «Ultima revisione della bacheca: DATA», link a Fonti, Regole, Chi siamo, «Segnala un errore» (`mailto:` all'indirizzo di configurazione).

## Data di revisione e avviso

«Ultima revisione» è la data più recente fra `revisione.il` degli eventi, `fonte.controllato_il` degli eventi e `ultimo_controllo` delle fonti. **Non è la data di build**: il sito viene ricostruito ogni giorno anche quando nessuno ha controllato nulla.

Se l'ultima revisione è più vecchia di `giorni_avviso_revisione`, ogni pagina con eventi mostra in alto: «La bacheca non viene rivista da N giorni. Verifica sempre sulla fonte ufficiale.»

La data di build va solo in `<meta name="wikimeet:build" content="AAAA-MM-GG">`, per il monitoraggio del pacchetto 05.

## Vincoli tecnici

- Zero JavaScript. CSS in linea nella pagina: una sola richiesta per pagina. Nessuna immagine, tranne un'eventuale icona in `data:`.
- Nella `head`: `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'">`. Così il browser stesso impedisce script e richieste a terzi.
- Caratteri di sistema. Una colonna, larghezza massima di lettura, testo base di almeno 16 px, link sottolineati, focus visibile, tema scuro con `prefers-color-scheme`, stile di stampa essenziale.
- Marcatura: `lang="it"`, un `h1`, giorni come `h2`, eventi in liste, `<time datetime="…">` per date e ore, link «Salta al contenuto».
- Escape automatico attivo in Jinja2. Ogni testo dell'archivio è un dato: un titolo che contiene `<script>` deve comparire come testo.
- `wm costruisci --oggi AAAA-MM-GG --uscita CARTELLA [--archivio …]`. Senza `--oggi`, la data di oggi in `Europe/Rome` si calcola in `cli.py`.
- Stesso archivio e stesso `--oggi` producono file identici byte per byte.

## `wm verifica-sito CARTELLA`

Controlli sul risultato, ciascuno con messaggio chiaro e codice d'uscita 1 se fallisce:

1. HTML ben formato in ogni pagina (analisi con `html.parser`).
2. Nessun elemento `script`, `iframe`, `img` con sorgente remota, `link` a fogli o caratteri esterni; nessun attributo `on…`.
3. Ogni link interno porta a un file esistente.
4. Pagina principale entro 50 KB dopo compressione gzip.
5. Un solo `h1`; livelli dei titoli senza salti; ogni `a` ha testo; `lang` presente; ogni `time` ha un `datetime` valido.
6. Nessuna occorrenza con data precedente al valore di `wikimeet:build`.
7. `eventi.json` è JSON valido e non contiene campi riservati.

## Fuori ambito

Filtri, ricerca, file di calendario, condizioni dell'incontro (pacchetto 06). Pagine dei singoli eventi. Statistiche. Pubblicazione (pacchetto 05).

## Criteri di accettazione

Build delle fixture con `--oggi 2026-11-13`, fonti di prova pubblicabili tranne F17:

1. Assenti: il caso d (12 novembre), la copia in bozza, il caso i (F17 non pubblicabile).
2. Il 15 novembre mostra «Donne di quadri» due volte, alle 15:30 e alle 17:30, e poi «Autunno in Piazza» con «Orario non indicato».
3. «Artifacts» mostra «Orario non indicato». In nessuna pagina compare `00:00`.
4. «Alcesti» e «Novembre Patavino 2026» compaiono solo nella sezione dei periodi.
5. Un'occorrenza annullata di prova mostra la parola «Annullato» nel testo.
6. Con `--oggi 2026-11-25` compare l'avviso di bacheca non rivista; con `--oggi 2026-11-14` no.
7. Un titolo di prova con `<script>alert(1)</script>` compare come testo e `wm verifica-sito` passa.
8. Due build consecutive producono cartelle identiche.
9. Un test di confronto con una pagina principale attesa, salvata in `tests/fixtures/sito/`, che Luca ha guardato e approvato.
10. `uv run wm verifica` termina con 0.

Controlli manuali da elencare nel rapporto come **non eseguiti**, per Luca: navigazione da tastiera, prova con lettore di schermo, zoom al 200%, contrasto dei colori, apertura da un telefono vero.

## Fermati e chiedi se

- il budget di peso non è rispettabile con i dati reali;
- una scelta visiva non è deducibile dal mockup e cambia la struttura della pagina.
