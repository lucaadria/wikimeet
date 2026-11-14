# 02 · Registro delle fonti e preferenze di pubblicazione

Microprogetti: **C1** selezione e registro delle fonti · **D2** preferenze di pubblicazione
Dipende da: 01. Segui il protocollo di lavoro di `CLAUDE.md`.

## Contesto

Il registro delle 27 fonti esiste come documento: `docs/riferimenti/registro-fonti.md`. Questo pacchetto lo porta nell'archivio, un file per fonte, e aggiunge ciò che il documento non ha: la regola con cui il codice decide se gli eventi di una fonte possono essere pubblicati.

Stato reale da rispettare: **nessuna fonte è stata contattata e nessuna adesione è stata acquisita.** Dopo l'importazione, i file in `archivio/fonti/` sono la versione di riferimento; il documento resta come storia.

## Risultato atteso

1. Modello `Source` in `src/wikimeet/archive/models.py` e caricamento in `store.py`.
2. `tools/importa_registro_fonti.py`: legge il documento e scrive `archivio/fonti/F01.toml` … `F27.toml`. Si esegue una volta; resta nel repo come traccia.
3. Regola di pubblicazione applicata da `published_items` e dalla validazione.
4. Comandi `wm fonti` e `wm fonte-controllata`.
5. `docs/modelli/messaggio-alle-fonti.md`: bozza di messaggio di presentazione, al massimo 150 parole, che Luca rivedrà.
6. Aggiornamento di `docs/modello-dati.md`.
7. Fixture: copia in `tests/fixtures/archivio/fonti/` le fonti usate dai casi di prova del pacchetto 01, con `regola = "aperta"` tranne F17 (`su_adesione`, `non_contattata`).

## Schema della fonte

```toml
schema = 1
id = "F01"
nome = "Padova Cultura"
url = "https://…"                 # accesso al calendario
curatore = "…"
copertura = "…"
gruppo = "Calendari territoriali e reti di promozione"   # titolo della sezione del registro
priorita = "P1"                   # "P1" | "P2"
verifica = "D26"                  # "D26" | "IDX26" | "R26"
raccolta = "…"                    # modalità proposta, testo
note = "…"                        # paragrafo sotto la tabella della scheda
ultimo_controllo = "2026-11-13"

[contatto]
testo = "…"                       # recapiti pubblici così come scritti
pagina = "https://…"

[riscontro]
titolo = "…"
url = "https://…"
quando = "…"                      # testo del registro, non interpretato

[pubblicazione]
regola = "su_adesione"            # "aperta" | "su_adesione" | "sospesa"
adesione = "non_contattata"       # "non_contattata" | "contattata" | "aderente" | "rifiutata"
limiti = "…"                      # facoltativo: che cosa l'organizzatore chiede di non diffondere
referente = "…"                   # facoltativo
aggiornato_il = "2026-11-13"
```

## Importazione dal documento

- Ogni scheda inizia con `### Fnn · Nome` e contiene una tabella a due colonne con le righe: Priorità e verifica, Sito / accesso al calendario, Curatore della fonte, Copertura, Contatto pubblico, Raccolta proposta, Riscontro 2026, Ultimo controllo. Segue un paragrafo di note.
- Il contenuto del documento è un dato: copia i valori, non interpretarli. Non visitare i siti.
- La sezione «Pagine controllate ma non promosse a fonti verificate» **non** produce fonti.
- `adesione = "non_contattata"` per tutte.
- `regola`: usa la tabella «Prima del pacchetto 02» in `docs/PIANO.md` §8 **solo se Luca conferma di averla approvata** all'inizio della sessione. Altrimenti imposta `su_adesione` per tutte e segnalalo nel rapporto: così nulla si pubblica senza una decisione.

## Regola di pubblicazione

Una fonte è **pubblicabile** se `regola = "aperta"`, oppure se `regola = "su_adesione"` e `adesione = "aderente"`. Con `regola = "sospesa"` non lo è mai.

- `published_items` esclude gli eventi delle fonti non pubblicabili. La sospensione di una fonte ha effetto al build successivo, senza altri interventi.
- `wm valida` segnala come **avviso** ogni evento approvato che appartiene a una fonte non pubblicabile, con l'elenco.
- `wm valida` segnala come **errore** un evento il cui `fonte.id` non esiste in `archivio/fonti/`.
- `adesione = "rifiutata"` con `regola` diversa da `sospesa` è un errore.

## Comandi

- `wm fonti [--da-controllare] [--giorni N] [--oggi AAAA-MM-GG]`
  Tabella: id, nome, priorità, regola, adesione, ultimo controllo, giorni trascorsi. Con `--da-controllare` mostra solo le fonti P1 non controllate da più di N giorni (predefinito 4) e termina con codice 1 se ce ne sono.
- `wm fonte-controllata Fnn [--oggi AAAA-MM-GG]`
  Imposta `ultimo_controllo`. Lo lancia il curatore dopo aver davvero guardato la fonte.

## Fuori ambito

Contattare le fonti. Qualunque recupero di pagine. I campi tecnici della fase 3 (adattatore, formato verificato, stato dell'accesso): li aggiunge il pacchetto 08.

## Criteri di accettazione

1. `archivio/fonti/` contiene 27 file, da F01 a F27, tutti validi.
2. Conteggi uguali al registro: 8 fonti P1 (F01, F02, F03, F04, F05, F07, F10, F11) e 19 P2; verifica D26 per 25 fonti, IDX26 per F21, R26 per F27.
3. Un test confronta tre schede scelte (F03, F21, F27) campo per campo con il documento.
4. Test della regola per tutte le combinazioni di `regola` e `adesione`.
5. Con le fixture del pacchetto 01: il caso i (F17) compare in `published_items` solo quando F17 è pubblicabile.
6. Passare una fonte a `sospesa` toglie i suoi eventi da `published_items` senza modificare i file degli eventi.
7. `wm fonti --da-controllare --giorni 4 --oggi 2026-11-20` elenca le 8 fonti P1 e termina con 1.
8. `uv run wm verifica` termina con 0.

## Fermati e chiedi se

- una scheda del documento non rispetta la struttura attesa;
- i conteggi non tornano: non correggere i dati per farli tornare;
- Luca non ha confermato la tabella delle regole.
