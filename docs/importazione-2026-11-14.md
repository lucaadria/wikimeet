# Importazione dei riscontri del registro — 2026-11-14

## Che cosa è stato importato

27 **bozze**, una per ciascuna fonte F01–F27, ricavate dalla scheda «Riscontro
2026» di `docs/riferimenti/registro-fonti.md`:

- titolo, URL dell'evento, data e ora, luogo come documentati nella scheda;
- `fonte.controllato_il = "2026-11-13"`, la data dell'ultimo controllo del
  registro;
- `revisione.stato = "bozza"`: **nulla è pubblicato**.

Molte date sono già trascorse: il registro le riporta come esempi
dell'attività della fonte, non come calendario da pubblicare oggi. Per questo
sono bozze e non eventi approvati.

## Verifiche eseguite

- `uv run wm valida` → **0 errori, 0 avvisi**.
- Confronto con il documento: per ciascuna bozza l'URL e il titolo compaiono
  nella scheda della fonte; **27 fonti distinte, 27 eventi, 0 duplicati**.
- `tests/test_production_archive.py`: l'archivio copre tutte le fonti e non ha
  errori.

## Assunzioni da verificare

- `tipo_url`: `aggregatore` per F01, F02, F03, F04, F07, F18, F22, F27;
  `organizzatore` per le altre. È una lettura della natura della pagina, non
  un dato dichiarato dal registro.
- `luogo`: nome e comune sono presi dal titolo o dalla scheda quando
  espliciti; per F08, F09 e F10 il comune «Padova» viene dalla copertura
  della fonte, non dal titolo.
- Nessuna `categoria`, nessuna `nota`: non sono dichiarate dal registro.

## Anteprima delle bozze

`dist/` è stato costruito da una **copia temporanea** dell'archivio in cui le
bozze sono state trattate come approvate, solo per la revisione visiva. Le 27
fonti compaiono in `/fonti/` e gli eventi futuri compaiono in bacheca; le date
già trascorse restano fuori. L'archivio reale **non è stato modificato**: le
27 schede restano bozze.

Per rifare l'anteprima: copiare `archivio/` in una cartella temporanea,
impostare `revisione.stato = "approvato"` solo nella copia, poi

```bash
uv run wm costruisci --archivio <copia> --oggi AAAA-MM-GG --uscita dist
uv run wm verifica-sito dist
```

## Come pubblicare una bozza

Dopo aver guardato davvero la pagina della fonte:

```bash
uv run wm controllato <id>
uv run wm approva <id> --da luca
```

`wm controllato` aggiorna `fonte.controllato_il` a oggi; `wm approva`
controlla la pubblicabilità e i duplicati e porta la scheda in bacheca.
`uv run wm bozze` elenca gli identificatori.

Per le date passate, approvare serve solo a conservare la scheda: la bacheca
mostra le occorrenze da oggi in avanti.
