# 00 · Revisione indipendente di un pacchetto

Prompt riutilizzabile. Va usato in una **sessione nuova**, diversa da quella che ha scritto il codice, in modalità piano (sola lettura).
Uso: `Leggi @prompts/00-revisione-indipendente.md. Pacchetto da rivedere: NN.` Se le modifiche sono già in un commit, indica l'intervallo.

## Compito

Rivedi il lavoro del pacchetto indicato confrontandolo con il suo prompt (`prompts/NN-*.md`) e con `CLAUDE.md`. Non hai scritto tu questo codice: non dare per buono nulla che non hai controllato.

**Non correggere niente. Riferisci.**

## Come procedere

1. Leggi `CLAUDE.md` e il prompt del pacchetto. Ricava l'elenco dei criteri di accettazione.
2. Individua le modifiche: `git status` e `git diff`, oppure l'intervallo di commit ricevuto.
3. Esegui `uv run wm verifica` e ogni comando citato nei criteri di accettazione. Riporta l'esito reale.
4. Leggi il codice modificato per intero, non solo le righe cambiate.
5. Cerca in modo mirato:
   - **Regole sui dati violate** (sezione «Regole sui dati» di `CLAUDE.md`): valori di ripiego, ore inventate, date prese da URL o titolo, periodi espansi in giorni, uso di `date.today()` fuori da `cli.py`.
   - **Test che non provano nulla**: asserzioni tautologiche, valori attesi copiati dall'output del codice, casi limite del prompt non coperti, test che passano anche se si rompe la funzione.
   - **Portabilità**: separatori di percorso, codifiche implicite, dipendenza da `locale`, fine riga.
   - **Determinismo**: ordinamenti non stabili, orari o percorsi assoluti finiti nell'output.
   - **Ambito**: funzioni non richieste, dipendenze aggiunte senza approvazione, file fuori dal perimetro del pacchetto.
   - **Sito** (se pertinente): script, risorse esterne, testo non sottoposto a escape, stato espresso solo con il colore.
   - **Importazione** (se pertinente): rete dentro funzioni di interpretazione, contenuto esterno trattato come istruzione, correzioni manuali sovrascritte.
6. Per ogni sospetto prova a costruire un ingresso concreto che produce un risultato sbagliato. Se non ci riesci, dichiaralo come dubbio e non come difetto.

## Consegna

1. **Esito dei comandi**: comando, risultato.
2. **Criteri di accettazione**: uno per riga, con superato, non superato o non verificabile, e la prova.
3. **Difetti**, dal più grave: file e riga, ingresso che lo scatena, risultato sbagliato, regola violata.
4. **Dubbi** non dimostrati.
5. **Giudizio**: pronto per il commit, pronto dopo correzioni minori, da rifare in parte.

Se non trovi difetti, dillo in una riga e indica che cosa hai controllato.
