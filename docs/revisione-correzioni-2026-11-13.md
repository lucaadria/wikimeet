# Correzioni alla revisione indipendente del 2026-11-13

Rapporto di revisione: `docs/revisione-indipendente-codex-2026-11-13.md`.
I difetti sono stati riprodotti prima di correggerli; per D2, D6 e D7 la
riproduzione è avvenuta sui comandi reali, per D3 con le stesse quattro
mutazioni indicate dal revisore. Dopo la correzione, le quattro mutazioni
fanno fallire la suite (una ciascuna).

| Difetto | Correzione | Protezione |
|---|---|---|
| D1 · link assoluti incompatibili con GitHub Pages | tutti i link interni sono relativi, con `root` per profondità (`./`, `../`); nessun `href="/…"` | `test_internal_links_are_relative_to_the_site`, con `urljoin` sul percorso `/wikimeet/` |
| D2 · `nuovo` non idempotente | `find_equivalent_event` riconosce lo stesso evento (fonte, URL, titolo, data/ora o periodo) e restituisce il percorso esistente senza scrivere | `test_nuovo_is_idempotent` |
| D3 · quattro regole senza test | nuove fixture: titolo >140, titolo con ritorno a capo, periodo nel 2025, approvato senza `il` | casi aggiunti a `INVALID_CASES`; le quattro mutazioni del revisore ora falliscono |
| D4 · link relativi e frammenti ignorati | risoluzione relativa alla pagina, controllo dei frammenti sugli `id` della pagina di destinazione | `test_verifica_sito_catches_relative_and_fragment_links` |
| D5 · pagine extra e tag autochiusi ignorati | il verificatore analizza tutti i file `*.html`, rifiuta i tag autochiusi non void e registra i titoli anche in `handle_startendtag` | `test_verifica_sito_checks_every_html_page`, `test_verifica_sito_rejects_self_closing_headings` |
| D6 · `approva` su evento già approvato salta la pubblicabilità | il controllo della fonte precede il ritorno «già approvato» | `test_approva_refuses_an_already_approved_event_of_a_non_publishable_source` |
| D7 · `schema_version` accettato come chiave | rimosso `populate_by_name` da `Event` e `Source`; solo l'alias `schema` è valido | fixture `14-schema-alternativo`, test sul modello |

## Dubbi del revisore

- **HTTP 201/redirect:** `controllo.yml` ora legge `%{http_code}` e richiede
  esattamente `200`, seguendo i reindirizzamenti. Aggiunta `concurrency` al
  controllo per ridurre il rischio di issue duplicate.
- **Date delle occorrenze:** oltre alla classe `data-evento` nell'HTML, il
  verificatore controlla le date in `eventi.json`, che non dipendono da una
  convenzione di template.
- **CSP:** non è oggetto dei sette controlli del prompt; resta non validata
  automaticamente.
- **Importer:** il default `su_adesione` resta prudenziale e documentato nel
  docstring; il test `test_production_publication_policy_is_all_open` protegge
  la politica corrente, ma `verifica --solo-contenuti` accetta anche una
  politica diversa compresa tra i valori validi.

## Snapshot

`tests/fixtures/sito/index.html` è stato rigenerato perché i link sono
cambiati da assoluti a relativi. Il contenuto visibile e la struttura sono
quelli approvati da Luca il 2026-11-13; cambiano solo le destinazioni dei
collegamenti. Se serve una nuova approvazione formale, il file è questo.

## Invariato

I criteri 5–10 del pacchetto 05 restano non verificabili senza il repository
GitHub e le impostazioni di Luca. I controlli manuali di accessibilità non
sono stati eseguiti.
