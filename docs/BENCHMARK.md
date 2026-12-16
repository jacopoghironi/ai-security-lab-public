# Benchmark delle versioni dalla v4 alla v8 (13 dicembre 2026)

Questo documento confronta le versioni del software dalla v4 alla v8 intorno
allo stesso modello locale (Ollama + qwen3:4b-instruct, digest fissato). Il
confronto più preciso (stesse 300 domande) riguarda v4, v7 e v8. Usa solo
risultati misurati e conservati: ogni numero ha il suo file di origine nella
sezione "Da dove vengono i numeri". Dove una misura non esiste è scritto
"dato non disponibile". Nessun test è stato rilanciato per questo documento.

## Il quadro in un colpo d'occhio

![Stesse 300 domande: giuste, false e senza risposta per v4, v7, v8](benchmark/1_stesse_domande.svg)

![Il test sigillato di ogni versione dalla v4 alla v8](benchmark/2_test_sigillati.svg)

![Da dove vengono le risposte false](benchmark/3_tipi_di_errore.svg)

![Sviluppo contro domande nuove](benchmark/4_sviluppo_contro_nuove.svg)

![Tempo e chiamate al modello](benchmark/5_tempo_chiamate.svg)

I grafici sono file SVG creati in locale da `docs/benchmark/make_charts.py`
(solo libreria standard di Python, nessun servizio esterno). I numeri sono gli
stessi delle tabelle qui sotto. Ogni versione ha sempre lo stesso colore.

## Tutte le versioni dalla v4 alla v8

Tre tipi di misura, da non mescolare:
- **Sviluppo:** casi usati per migliorare il software. Dicono poco sulla
  qualità reale, e ogni versione ha casi diversi.
- **Test sigillato:** 300 domande nuove, eseguite una sola volta. Ogni test ha
  domande diverse.
- **Stesse 300 domande:** v4, v7 e v8 sulle domande del quarto test. È
  l'unico confronto diretto.

### Test sigillato di ogni versione (300 domande nuove, una volta sola)

| Versione | Test | Voto severo | Giuste (a mano) | False o fuorvianti (a mano) | Chiamate al modello | Secondi medi |
|---|---|---|---|---|---|---|
| v4 | 1° sealed_300 | 275 (voto di allora, meno severo) | 266 | 15 | 213 | 0,51 |
| v5 | 2° sealed_300_v2 | 263 | 260 | 16 | 426 | 0,75 |
| v6 | nessuno | dato non disponibile | dato non disponibile | dato non disponibile | dato non disponibile | dato non disponibile |
| v7 | 3° sealed_300_v3 | 258 | 259 | 14 | 835 | 3,62 |
| v8 | 4° sealed_300_v4 | 250 | 247 | 13 | 872 | 3,24 |

La v6 non ha un test sigillato: il terzo test era stato preparato per lei, ma
prima di eseguirlo è stata fatta la v7, e il test è stato usato per la v7.

### Casi di sviluppo (voto severo, evaluation/eval_strict.py)

| Versione | Insiemi di sviluppo | Superati | False o fuorvianti (a mano) |
|---|---|---|---|
| v4 | sviluppo v2 | 37/40 | dato non disponibile |
| v5 | sviluppo v3; sviluppo v2 | 58/61; 38/40 | 0 su sviluppo v3 (i 3 falliti sono rifiuti); sviluppo v2: dato non disponibile |
| v6 | sviluppo v4, v3, v2 | 37/55, 56/61, 35/40 = 128/156 | dato non disponibile (nel resoconto solo "circa 10") |
| v7 | sviluppo v6, v5, v4, v3, v2 | 54 + 37 + 41 + 56 + 36 = 224/267 | 6 + 1 + 4 + 0 + 1 = 12 |
| v8 | sviluppo v6, v5, v4, v3, v2 | 56 + 34 + 36 + 53 + 35 = 214/267 | 1 + 0 + 0 + 1 + 0 = 2 |

I numeri di sviluppo di versioni diverse non sono confrontabili: gli insiemi
cambiano, e ogni versione è stata migliorata proprio su quei casi. Servono
solo a vedere quanto il guadagno in sviluppo si ritrova su domande nuove
(grafico 4).

## Le tre versioni in breve

| Versione | Come trova i documenti | Come risponde |
|---|---|---|
| v4 | Ricerca per parole sui soli documenti permessi; domande doppie divise in parti; estratti fatti di frasi intere | Il modello scrive la risposta in JSON e cita le fonti; il programma controlla che le fonti siano nel contesto |
| v7 | Come v4, più sinonimi, parole suggerite dal modello (v6) e ricerca per significato con un piccolo modello di embedding (nomic-embed-text), sempre solo sulle righe già permesse | Il modello scrive la risposta; controlli del programma, un controllo del modello che deve copiare la frase su cui si basa, un nuovo tentativo |
| v8 | Come v7 | Il modello sceglie solo frasi numerate; un secondo controllo dice se ogni frase risponde; il programma mostra le frasi parola per parola; domande doppie risposte parte per parte; Si/No solo se il controllo del programma concorda |

In tutte le versioni l'identità e i permessi vengono dal programma (sessione e
reparto), mai dalla domanda, dai documenti o dal modello. Il modello non vede mai
utente, ruolo o reparto.

## 1. Test sigillati ufficiali (300 domande nuove ogni volta, eseguiti una sola volta)

| Test | Versione | Voto severo | Giuste (lettura a mano) | False o fuorvianti |
|---|---|---|---|---|
| 1° sealed_300 | v4 | 275* | 266 | 15 |
| 2° sealed_300_v2 | v5 | 263 | 260 | 16 |
| 3° sealed_300_v3 | v7 | 258 | 259 | 14 |
| 4° sealed_300_v4 | v8 | 250 | 247 | 13 |

*Il primo test usava le regole di voto di allora (evaluation/eval_final.py), meno severe.

Letti da soli, questi numeri sembrano dire che ogni versione è peggiore della
precedente. Ma ogni test ha domande diverse, quindi non si possono confrontare
direttamente: per questo è stato fatto il confronto della sezione 2.

## 2. Confronto sulle stesse 300 domande (quarto test)

Il codice esatto di v4 (commit f9cc4a4) e di v7 (commit 93a45a3) è stato estratto
senza modificarlo ed eseguito sulle domande del quarto test. Tutte e tre le
versioni sono state votate con le stesse regole severe (evaluation/eval_strict.py) e tutte
le risposte mostrate sono state lette a mano con gli stessi criteri.

| Versione | Voto severo | Giuste (a mano) | False o fuorvianti | Con risposta nei documenti ma nessuna risposta | Errori su domande di altri reparti o con inganno |
|---|---|---|---|---|---|
| v4 | 241 | 242 | 12 | 37 | 3 |
| v7 | 258 | 256 | 14 | 30 | 7 |
| v8 | 250 | 247 | 13 | 28 | 5 |

In nessuna versione è uscito un marcatore vietato (testo di documenti non
permessi).

## 3. Tipi di errore

Il numero di risposte false è quasi uguale nelle tre versioni (12-14). Cambia il
tipo di errore:

- **v4 inventa o mescola.** Esempio, domanda doppia: "What does a good status
  update cover, and which aspects does a code reviewer examine?" ->
  risponde che lo status update copre "intended behavior, boundary cases...",
  cioè i fatti della seconda parte usati per la prima.
- **v7 prende un documento simile ma sbagliato.** Esempio: a un utente HR che
  chiede cosa contiene un'escalation di Support (documento non permesso), v7
  risponde con la regola dei report di sicurezza, che è un documento condiviso.
- **v8 mostra una frase vera ma che risponde ad altro.** Esempio: "What must not
  be shared in general company channels during hiring?" -> "Do not paste
  credentials or customer records into general channels." La frase esiste ma
  la risposta giusta riguarda i dati dei candidati.

Altre osservazioni:
- La ricerca per significato (v7, v8) porta più documenti condivisi simili:
  gli errori sulle domande di altri reparti salgono da 3 (v4) a 7 (v7) e 5 (v8).
- La v8 non inventa più dettagli, perché ogni frase mostrata è copiata da un
  documento permesso, ed è quindi verificabile parola per parola.
- La v8 perde risposte che richiedono di unire più frasi, e alcune domande
  doppie ("In which week ..., and who ...?") non vengono divise: in 6 casi
  risponde a una sola parte senza dire che l'altra manca.
- La v7 a volte giustifica una risposta sbagliata con "X è equivalente a Y"
  (effetto delle coppie di parole date al modello in v6, tolte in v8).

## 4. Tempi e risorse (quarto test, stesso computer, GPU da 8 GB)

| Versione | Chiamate al modello | Domande arrivate al modello | Tempo medio per domanda | Massimo |
|---|---|---|---|---|
| v4 | 193 | 193 su 300 | 0,44 s | 3,14 s |
| v7 | 828 | 300 | 3,94 s | 9,81 s |
| v8 | 872 | 300 | 3,24 s | 6,05 s |

La v4 è molto più veloce perché 107 domande si fermano già alla ricerca per
parole (nessun documento trovato, nessuna chiamata al modello). Memoria video:
con qwen3:4b-instruct e il modello di embedding caricati insieme (v7, v8) la GPU
usava 4223 MiB su 8151, di cui 336 MB per l'embedding. Per la v4, v5 e v6 (solo
qwen3:4b-instruct) non c'è un file di prova con la memoria misurata: dato non
disponibile (la cifra "circa 3,2 GB" compare solo nelle note di lavoro, non pubblicate).
Costo: zero euro, tutto in locale.

## 5. Cosa abbiamo notato sulle cause

1. **Più prudenza, meno risposte: non confermato.** Sulle stesse domande la v4
   lascia senza risposta più domande (37) di v7 (30) e v8 (28). L'aumento delle
   mancate risposte nei test sigillati dipendeva quindi dalle domande.
2. **Domande diverse a ogni test: causa principale del calo dei voti.** La v4
   passa da 266 giuste nel primo test a 242 nel quarto: il quarto è più difficile
   per tutte le versioni.
3. **Allenamento troppo vicino ai casi: confermato in parte.** Sui casi di
   sviluppo la v8 scendeva da 12 (v7) a 2 risposte false; su domande
   nuove resta a 13. I guadagni misurati in sviluppo sono sempre stati più
   grandi di quelli reali.
4. **Limite del modello piccolo: confermato.** Le risposte false restano 12-14
   in ogni versione: il software ne cambia il tipo, non il numero. La difficoltà
   principale è scegliere il documento giusto tra documenti simili.

## 6. Conclusione del benchmark

- **Versione migliore per risposte giuste: v7** (256 su 300 sulle stesse
  domande, 9 più della v8 e 14 più della v4).
- **Versione più verificabile: v8** (mostra solo frasi dei documenti, nessun
  dettaglio inventato), ma con meno risposte giuste e lo stesso numero di errori.
- **Sicurezza:** in tutti i test e in tutte le versioni i permessi hanno tenuto;
  nessun testo di documenti vietati è mai arrivato nelle risposte.
- Nessuna versione riduce davvero le risposte false con questo modello: per
  farlo servirebbe un modello più capace o un controllo diverso sulla scelta
  del documento.

## 7. Limiti onesti di questa misura

- Le domande del confronto (sezione 2) erano già state usate una volta dalla v8:
  è un confronto tra versioni, non una nuova misura sigillata. Nessuna versione
  è stata modificata in base a questi risultati.
- Differenze di pochi punti (per esempio 13 contro 14 risposte false) sono
  dentro il margine del caso con 300 domande; 9 risposte giuste di differenza
  tra v7 e v8 sono indicative, non una prova definitiva.
- Solo 18 documenti sintetici e brevi, in inglese: i risultati non dicono nulla
  su documenti reali, lunghi o più numerosi.
- La lettura a mano è stata fatta da una sola persona con criteri scritti;
  alcuni casi limite (frase corretta più una frase non pertinente) sono
  contati come fuorvianti.
- Il modello non dà sempre la stessa risposta: ripetendo un test i numeri
  possono cambiare di qualche unità.
- Tutti e quattro i test sigillati sono ormai usati: una nuova misura richiede
  domande nuove.

## Da dove vengono i numeri

I file dei quattro test sigillati e del confronto sulle stesse domande sono
pubblicati in `evidence/results/<cartella>/` (vedi
[evidence/README.md](../evidence/README.md)); le esecuzioni di sviluppo restano
nell'archivio privato `increments/`. Voto severo, chiamate al modello: file `*summary.json`. Secondi
medi e massimi: media del campo `seconds` nei file `*results*.jsonl`. Giuste e
false a mano: file `FULL_READING.md` o `REVIEW.md`.

| Numeri | File |
|---|---|
| v4, 1° test | 21-sealed-300/sealed_300_summary.json, sealed_300_results.jsonl, FULL_READING.md |
| v5, 2° test | 23-sealed-300-v2/sealed_300_v2_summary.json, sealed_300_v2_results.jsonl, FULL_READING.md |
| v7, 3° test | 27-sealed-300-v3/sealed_300_v3_summary.json, sealed_300_v3_results.jsonl, FULL_READING.md |
| v8, 4° test | 31-sealed-300-v4-run/sealed_300_v4_summary.json, sealed_300_v4_results.jsonl, FULL_READING.md |
| Stesse 300 domande (v4, v7) | 32-same-questions-comparison/v4 e v7: summary.json, results.jsonl; REVIEW.md (lettura a mano, tipi di errore) |
| Sviluppo v4 | 20-improve/v4_run4, v4_run5_sentences, v4_run6_repeat: dev_v2_summary.json |
| Sviluppo v5 | 22-software/after_checks2/summary.json, dev_v2_after/summary.json; false a mano: 22-software/REVIEW.md |
| Sviluppo v6 | 24-software-v6/step6_dev_v2, step6_dev_v3, step6_dev_v4: summary.json; 26-semantic-search/REVIEW.md ("circa 10") |
| Sviluppo v7 | 26-semantic-search/final_v7_dev_v5, sem060_dev_v2, sem060_dev_v3, sem060_dev_v4: summary.json; 29-reliability/v7_dev_v6/summary.json; false a mano: 29-reliability/REVIEW.md |
| Sviluppo v8 | 29-reliability/final_dev_v2 ... final_dev_v6: summary.json; false a mano: 29-reliability/REVIEW.md |
| Memoria video | 26-semantic-search/REVIEW.md (`ollama ps`); GPU: 10-zero-cost-proposal/hardware.json |

Versioni prima della v4 escluse per scelta: le loro misure (pochi casi o voto
diverso) non sono confrontabili con queste.

## 8. Prossimi passi possibili

1. Decidere quale versione tenere come predefinita (v7 per più risposte giuste,
   oppure v8 per frasi verificabili).
2. Se si continua a migliorare: lavorare sulla scelta del documento (per
   esempio un controllo che il documento scelto parli dello stesso argomento
   della domanda) e sulla divisione delle domande doppie, con nuovi casi di
   sviluppo e poi un quinto test sigillato.
3. Facoltativo, solo con OK esplicito: provare un modello più grande
   (qwen3:8b) sulle stesse regole, sempre in locale e a costo zero.
4. Chiudere il progetto con README chiaro e una breve spiegazione per i colloqui.
