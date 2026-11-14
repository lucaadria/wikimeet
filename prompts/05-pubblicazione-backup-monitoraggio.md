# 05 · Pubblicazione, permessi, backup e monitoraggio

Microprogetti: **G3** permessi di modifica · **G6** backup e ripristino · **G7** pubblicazione ripetibile · **G8** monitoraggio essenziale
Dipende da: 01–04. Segui il protocollo di lavoro di `CLAUDE.md`.

## Contesto

La bacheca deve andare online, aggiornarsi da sola quando l'archivio cambia, far uscire dalla lista gli eventi conclusi, e far sapere a chi la cura se qualcosa si rompe. Sono piccole fondamenta: nessuna piattaforma complessa.

Hosting: leggi ADR-06 in `docs/decisioni.md`. Questo prompt descrive la proposta iniziale, repository su GitHub e sito su GitHub Pages pubblicato da GitHub Actions. **Se ADR-06 indica altro o non è confermato, fermati.**

Una parte del lavoro richiede le mani di Luca (impostazioni dell'account, DNS). Tu prepari file, istruzioni e prove; non hai accesso alle impostazioni.

## Risultato atteso

1. `.github/workflows/verifica.yml` — a ogni push e pull request: `uv sync --frozen`, `uv run wm verifica`.
2. `.github/workflows/pubblica.yml` — su push a `main`, una volta al giorno su pianificazione e su avvio manuale: `wm verifica --solo-contenuti`, `wm costruisci`, `wm verifica-sito`, pubblicazione. Se un controllo fallisce non si pubblica e resta online la versione precedente.
3. `.github/workflows/controllo.yml` — su pianificazione, più volte al giorno: scarica la pagina pubblica e fallisce se la pagina non risponde 200, se `wikimeet:build` è più vecchio di 2 giorni, oppure se `wm fonti --da-controllare --giorni 10` segnala fonti P1 trascurate. Al fallimento apre, o aggiorna se già aperta, una segnalazione con etichetta `allarme`. Le due soglie sono parametri dell'avvio manuale, per poter provare l'allarme.
4. `docs/operazioni.md` — istruzioni operative (vedi sotto).
5. `tools/prova_ripristino.py` — clona il repository da un indirizzo dato in una cartella temporanea, esegue `uv sync --frozen`, `wm verifica --solo-contenuti` e `wm costruisci`, e riferisce l'esito.

## Requisiti dei workflow

- `permissions` dichiarate in ogni workflow, con il minimo necessario.
- Nessun segreto nei file. Se serve un segreto, descrivi in `docs/operazioni.md` come impostarlo.
- `concurrency` sulla pubblicazione: due pubblicazioni non si sovrappongono.
- Versione di Python e di `uv` fissate; `uv.lock` versionato.
- La pianificazione usa UTC: scegli orari che in Italia cadano poco dopo la mezzanotte e a metà giornata, a minuti non tondi.
- Le azioni di terzi sono ridotte al minimo e fissate a una versione. Non inventare nomi o versioni di azioni: se non sei certo che un'azione esista con quella versione, scrivilo nel rapporto come punto da verificare.

Limiti noti da documentare in `docs/operazioni.md`: le esecuzioni pianificate non sono garantite, possono ritardare o saltare, e vengono disattivate dopo 60 giorni senza attività nel repository. Per questo il controllo guarda la data di build, e serve anche un controllo esterno.

## `docs/operazioni.md`

1. **Impostazioni che fa Luca**, come lista di controllo: sorgente di Pages, protezione del ramo `main` con il controllo `verifica` obbligatorio, chi può scrivere, dominio e HTTPS, notifiche dei workflow falliti.
2. **Pubblicare una correzione**: modifica, `uv run wm verifica`, commit, push.
3. **Tornare alla versione precedente**: `git revert` del commit e push; come verificare che il sito sia tornato indietro.
4. **Copia di sicurezza**: secondo remoto presso un altro fornitore, aggiornato a ogni pubblicazione o a mano; comando per aggiungerlo e per aggiornarlo.
5. **Ripristino**: uso di `tools/prova_ripristino.py` a partire dalla copia; tabella «prove eseguite» con data ed esito.
6. **Controllo esterno**: un servizio di controllo della raggiungibilità indipendente da chi ospita il sito, scelto e configurato da Luca, sull'indirizzo pubblico.
7. **Se arriva un allarme**: che cosa guardare per ciascuna delle tre cause.
8. **Sospendere una fonte su richiesta**: modifica di `pubblicazione.regola`, verifica, push.

## Fuori ambito

Ambienti di anteprima per ogni modifica. Statistiche di accesso. Automazione della raccolta. Qualunque servizio a pagamento.

## Criteri di accettazione

Verificabili da te:

1. I tre workflow superano un controllo di sintassi YAML e dichiarano `permissions`.
2. `tools/prova_ripristino.py` eseguito sul repository locale come sorgente termina con successo.
3. Un test del controllo di freschezza: una pagina con `wikimeet:build` di 3 giorni fa viene riconosciuta come vecchia; di ieri, no. La logica sta in una funzione pura in `src/wikimeet/`, non nel YAML.
4. `uv run wm verifica` termina con 0.

Da far eseguire a Luca e riportare in `docs/operazioni.md` come prove, con data:

5. Una correzione di orario arriva online senza interventi oltre al push.
6. Un push con un file non valido **non** viene pubblicato e il sito resta com'era.
7. Ritorno alla versione precedente provato una volta.
8. Ripristino dalla copia provato una volta.
9. Allarme provato una volta, avviando a mano il controllo con soglia 0.
10. **Criterio di MVP della roadmap:** una persona apre il sito dal telefono, trova un evento futuro e raggiunge la fonte ufficiale; chi cura la lista corregge un orario, gestisce una cancellazione e pubblica la modifica.

Nel rapporto, i criteri 5–10 vanno indicati come «non verificabili da me».

## Fermati e chiedi se

- ADR-06 non è confermato o indica un altro hosting;
- serve un segreto, un servizio esterno o un'azione di terzi non prevista;
- il repository non è ancora pubblico e l'hosting scelto lo richiede.
