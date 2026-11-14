# Operazioni

Versione 1 · 13 novembre 2026

Il sito è una cartella di file statici pubblicata da GitHub Actions su GitHub Pages. Tre workflow:

| Workflow | Quando | Che cosa fa |
|---|---|---|
| `verifica.yml` | ogni push e pull request | `uv sync --frozen`, `uv run wm verifica` |
| `pubblica.yml` | push su `main`, ogni giorno alle 23:17 e alle 11:17 UTC, avvio manuale | valida, costruisce, controlla e pubblica; se un controllo fallisce non pubblica |
| `controllo.yml` | ogni 6 ore al minuto 23, avvio manuale | scarica la pagina, controlla la freschezza e le fonti P1, apre o aggiorna la segnalazione `allarme` |

Le azioni sono fissate a una versione esatta: `actions/checkout@v7.0.1`, `astral-sh/setup-uv@v10.3.3`, `actions/upload-pages-artifact@v5.0.0`, `actions/deploy-pages@v5.0.1`. La versione di uv è `0.13.8`, Python `3.11`, `uv.lock` è versionato. Nei workflow non ci sono segreti.

## Stato al 14 novembre 2026

Repository: <https://github.com/lucaadria/wikimeet> · Sito: <https://lucaadria.github.io/wikimeet/>

| Voce dell'elenco qui sotto | Stato |
|---|---|
| 1 Repository e primo push | fatto |
| 2 Pages con sorgente GitHub Actions | fatto |
| 3 Protezione di `main` | **da fare** (facoltativa finché scrive una sola persona) |
| 4 Chi può scrivere | solo il proprietario del repository |
| 5 Dominio | indirizzo `github.io`, HTTPS attivo |
| 6 Notifiche dei workflow falliti | **da controllare** nelle impostazioni dell'account |
| 7 Variabile `SITO_URL` | fatto |
| 9 Configurazione del sito | `url_base` reale; contatto provvisorio con `url_segnalazioni` (ADR-15) |
| §4 Copia di sicurezza presso un altro fornitore | **da fare** |
| §6 Controllo esterno di raggiungibilità | **da fare** |

Prove eseguite il 14 novembre 2026: primo push con «Verifica» e «Pubblica» riusciti; tutte le pagine pubbliche rispondono 200 e un percorso inesistente mostra la pagina 404; «Controllo» avviato a mano termina con «Nessun allarme»; ripristino da GitHub su Windows riuscito (tabella al §5). Non ancora provati: correzione di un orario fino alla pubblicazione, push con un file non valido, ritorno alla versione precedente, allarme con soglia 0 (criteri 5–7 e 9 del pacchetto 05).

## 1. Impostazioni che fa Luca

1. Creare il repository su GitHub e fare il primo push di `main`.
2. **Pages:** Settings → Pages → Source: **GitHub Actions**. Indirizzo iniziale: `https://<utente>.github.io/<repository>/`.
3. **Protezione di `main`:** Settings → Branches → Add rule. Richiedere il controllo `verifica` (workflow «Verifica») prima del merge; consentire il push diretto solo a Luca.
4. **Chi può scrivere:** solo Luca. Il repository è pubblico; chiunque può leggerlo.
5. **Dominio e HTTPS:** per ora l'indirizzo `github.io`, HTTPS automatico. Un dominio personalizzato si aggiunge in Pages → Custom domain, con i record DNS del caso.
6. **Notifiche:** attivare le notifiche delle esecuzioni fallite (GitHub → Settings → Notifications, o l'indirizzo di posta dell'account).
7. **Variabile del sito:** Settings → Secrets and variables → Actions → Variables → New repository variable `SITO_URL`, con l'indirizzo pubblico completo (per esempio `https://utente.github.io/wikimeet/`). Il controllo periodico la usa per scaricare la pagina; se manca, apre un allarme.
8. **Etichetta `allarme`:** il workflow la crea da sé; in alternativa, Issues → Labels → New label, nome `allarme`.
9. **Configurazione del sito:** in `wikimeet.toml`, `url_base` deve essere l'indirizzo pubblico completo. Il contatto per correzioni e rimozioni è `email_contatto` (un indirizzo di posta reale) oppure, finché non c'è, `url_segnalazioni` (la pagina a cui inviare una segnalazione); se ci sono entrambi il sito mostra la posta. La pagina 404, che GitHub Pages serve a profondità arbitrarie, usa `url_base` per i collegamenti; le altre pagine usano link relativi e funzionano sotto qualunque percorso.

## 2. Pubblicare una correzione

```bash
# modifica un file dell'archivio o dei contenuti
uv run wm verifica
git add -A
git commit -m "Correggi l'orario di ..."
git push
```

Push su `main` → `pubblica.yml` valida, costruisce, controlla e pubblica. Se uno dei controlli fallisce, il deploy non avviene e resta online la versione precedente.

## 3. Tornare alla versione precedente

```bash
git log --oneline            # individua il commit da annullare
git revert <sha>
git push
```

Il revert produce un nuovo commit: il sito torna allo stato precedente dopo la pubblicazione. Per verificare: aprire la pagina, controllare `<meta name="wikimeet:build">` e il contenuto corretto; nel repository, `git log` deve mostrare il revert in cima.

## 4. Copia di sicurezza

Un secondo remoto presso un altro fornitore (per esempio Codeberg o GitLab), aggiunto una volta:

```bash
git remote add backup <indirizzo-del-secondo-remoto>
git push backup main
git push backup --tags
```

Aggiornamento periodico, a ogni pubblicazione o a mano:

```bash
git push backup main --tags
```

La copia è completa: storia, archivio, configurazione e test. Se in futuro l'aggiornamento viene automatizzato, servirà un segreto con il token del secondo fornitore, da impostare nelle variabili del repository e **mai** nel codice.

## 5. Ripristino

```bash
python3 tools/prova_ripristino.py --sorgente <indirizzo-git> --uv "$(command -v uv)"
```

Lo strumento clona in una cartella temporanea, esegue `uv sync --frozen`, `uv run wm verifica --solo-contenuti` e `uv run wm costruisci`, e riferisce l'esito. Non tocca il repository di partenza.

Prove eseguite:

| Data | Sorgente | Esito | Note |
|---|---|---|---|
| 2026-11-13 | repository locale | riuscito | clone, `uv sync --frozen`, validazione e build; 8 file prodotti |
| 2026-11-13 | repository locale, dopo le correzioni | riuscito | seconda prova; clone con `--`, validazione e build |
| 2026-11-14 | `https://github.com/lucaadria/wikimeet.git` | riuscito | prima prova dalla copia su GitHub, eseguita su Windows 11; 8 file prodotti |

Su Windows il comando è `python tools\prova_ripristino.py --sorgente <indirizzo-git> --uv (Get-Command uv).Source`.

## 6. Controllo esterno

Un servizio indipendente da GitHub controlla che l'indirizzo pubblico risponda. Scelta e configurazione spettano a Luca: un servizio di uptime gratuito va bene, purché controlli l'URL pubblico e avvisi via posta. Serve perché le esecuzioni pianificate di GitHub non sono garantite e possono essere disattivate.

## 7. Se arriva un allarme

La segnalazione con etichetta `allarme` contiene l'elenco dei controlli falliti.

- **La pagina non risponde (HTTP non 200):** controllare Actions → `pubblica.yml` (ultimo deploy), Settings → Pages, la variabile `SITO_URL`, e lo stato di GitHub. Se il deploy è fallito, leggere il passo che ha fallito e correggerlo.
- **La build è vecchia:** le esecuzioni pianificate possono saltare o essere disattivate dopo 60 giorni senza attività nel repository. Controllare `pubblica.yml` e avviarlo a mano (Actions → Pubblica → Run workflow). Se il repository era inattivo, fare un commit o un push per riattivare le pianificazioni.
- **Fonti P1 trascurate:** `uv run wm fonti --da-controllare --giorni 10` elenca le fonti. Controllarle davvero, poi `uv run wm fonte-controllata Fnn`, commit e push.

Dopo la correzione, la segnalazione si chiude a mano; il controllo successivo aggiunge un commento se il problema resta.

## 8. Sospendere una fonte su richiesta

```bash
# in archivio/fonti/Fnn.toml
[pubblicazione]
regola = "sospesa"
aggiornato_il = "AAAA-MM-GG"
```

Se la fonte ha rifiutato, `adesione = "rifiutata"` richiede `regola = "sospesa"`. Poi:

```bash
uv run wm verifica
git add archivio/fonti/Fnn.toml
git commit -m "Sospendi la fonte Fnn su richiesta"
git push
```

La pubblicazione successiva toglie tutti gli eventi di quella fonte, senza toccare i file degli eventi.

## Limiti noti

- Le esecuzioni pianificate di GitHub Actions non sono garantite: possono ritardare o saltare e vengono disattivate dopo 60 giorni senza attività nel repository. Per questo il controllo guarda la data di build e serve un controllo esterno.
- La soglia di freschezza predefinita è di 2 giorni; il controllo manuale può abbassarla a 0 per provare l'allarme (con 0 scatta se la build non è di oggi).
- La copia di sicurezza non è automatica finché Luca non la configura.
- I minuti delle pianificazioni sono volutamente non tondi; gli orari sono UTC.
