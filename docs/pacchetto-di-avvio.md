# WikiMeet — pacchetto di avvio dello sviluppo

> Documento storico: descrive il pacchetto con cui lo sviluppo è partito il 13 novembre 2026 (in origine `LEGGIMI.md` nella radice). Lo stato attuale è in `README.md`, `CLAUDE.md` e `docs/decisioni.md`.

Contiene il piano, le regole permanenti per Claude Code e un prompt per ogni pacchetto di lavoro. È pensato per essere scompattato nella radice del repository del prodotto.

## Contenuto

| Percorso | A che cosa serve |
|---|---|
| `docs/PIANO.md` | Il piano: architettura, decisioni proposte, pacchetti, rischi, scelte che spettano a te. **Da leggere per primo.** |
| `CLAUDE.md` | Regole che Claude Code carica a ogni sessione: vincoli sui dati, sul sito, sul codice e protocollo di lavoro. |
| `.claude/settings.json` | Modello `sonnet` e avvio in modalità piano per questo progetto. |
| `prompts/01…05` | Fase 1, l'MVP: modello dati, fonti, revisione, sito, pubblicazione. |
| `prompts/06…07` | Fase 2: consultazione, segnalazioni e misure. |
| `prompts/08…10` | Fase 3: importazione, adattatori, duplicati e ricorrenze. |
| `prompts/11` | Fasi 4–7: solo progettazione, nessun codice. |
| `prompts/00` | Revisione indipendente, da usare in una sessione separata. |
| `docs/riferimenti/` | Copie dei tuoi documenti che i prompt citano: obiettivi, roadmap, registro delle fonti, nota sull'estrazione, ostacoli, mockup. |

Non sono inclusi i documenti del laboratorio LLM (dossier, piano d'installazione, guida, benchmark): riguardano il PC, non il prodotto.

## Installazione

Repository nuovo, come proposto in ADR-01 (PowerShell):

```powershell
mkdir C:\ai\wikimeet-bacheca; cd C:\ai\wikimeet-bacheca; git init; Expand-Archive "$HOME\Downloads\wikimeet-piano-sviluppo.zip" -DestinationPath .; git add -A; git commit -m "Piano di sviluppo, regole e prompt"
```

Se preferisci il repository esistente `C:\ai\wikimeet`, scompatta lì: i prompt non toccano il codice già presente. Aggiungi `-Force` solo dopo aver controllato che non esista già un `.claude\settings.json` tuo.

## Una sessione di lavoro

```powershell
cd C:\ai\wikimeet-bacheca; claude
```

Poi, dentro Claude Code:

```
Leggi @prompts/01-fondamenta-e-modello-dati.md e proponi il piano.
```

1. La sessione parte in modalità piano con Sonnet: Claude legge, propone il piano e fa le sue domande, senza modificare file.
2. Correggi il piano (`Ctrl+G` lo apre nell'editor) e approvalo.
3. Claude scrive test e codice, esegue `uv run wm verifica` e consegna il rapporto nel formato di `CLAUDE.md`.
4. Leggi il diff, riesegui i comandi dei criteri di accettazione, fai il commit.
5. Per i pacchetti 01, 02, 05, 08 e per ogni adattatore apri una sessione nuova:

```
Leggi @prompts/00-revisione-indipendente.md. Pacchetto da rivedere: 01.
```

Un pacchetto per sessione. Sessione nuova a ogni pacchetto.

## Varianti

- **Più architettura (pacchetti 01, 08, 11):** `/model opusplan` usa Opus mentre si pianifica e Sonnet quando si esegue.
- **Senza il file di impostazioni:** `claude --model sonnet --permission-mode plan`, oppure anteponi `/plan` al primo messaggio.
- **Estensione per VS Code:** la modalità iniziale si imposta nelle preferenze dell'estensione, non in `.claude/settings.json`.
- **Prompt come comandi:** un file copiato in `.claude/commands/` diventa un comando con il suo nome.

## Prima di cominciare

Le decisioni elencate in `docs/PIANO.md` §8. Le prime due (repository e licenze) servono al pacchetto 01; la regola di pubblicazione delle fonti serve al pacchetto 02, e senza di essa nulla viene pubblicato.

## Prima di rendere pubblico il repository

Stato al 14 novembre 2026, giorno della prima pubblicazione:

- I due link a una libreria privata in `docs/riferimenti/estrazione-eventi.md` sono stati sostituiti con i percorsi dei file in `docs/riferimenti/`.
- `contenuti/regole.html` e `contenuti/chi-siamo.html` hanno un primo testo, ricavato dagli obiettivi e dalle regole del progetto: Luca deve rileggerlo.
- Le licenze sono state scelte lo stesso giorno: AGPL-3.0 per il codice, CC BY-SA 4.0 per dati e testi (ADR-16).
- `docs/riferimenti/ostacoli.md` è un appunto personale: resta in locale e non è nel repository pubblico (è elencato in `.gitignore`).
