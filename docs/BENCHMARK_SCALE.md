# Benchmark di scala: 100 e 1000 dipendenti (13-14 dicembre 2026)

Stesse cinque versioni del software (v4-v8), stesso modello locale
(qwen3:4b-instruct su Ollama, v7 e v8 anche nomic-embed-text), due aziende
sintetiche. Ogni numero qui sotto viene da un file indicato accanto. I file di
risultato citati come `increments/<cartella>/...` sono pubblicati in
`evidence/results/<cartella>/...` (vedi [evidence/README.md](../evidence/README.md));
restano nell'archivio privato solo i log della suite e le copie del codice.
Verifica rapida dei numeri: `.\.venv\Scripts\python.exe -B tools\check_evidence.py`.
Rieseguire le versioni v4-v8 richiede i loro commit Git (elencati in
`evaluation/eval_company_versions.py`), presenti solo nella cronologia privata:
nel repository pubblico si possono ricontrollare i risultati registrati, non
rigenerarli col modello.

Come rigenerare tabelle e grafici:

```powershell
.\.venv\Scripts\python.exe -B docs\benchmark\scale_charts.py evidence\results
```

## Cosa e' stato misurato

- **Voto severo**: il controllo automatico (eval_strict) su 300 domande
  sigillate prima di ogni esecuzione. Fonte: `runs/vX/summary.json`.
- **Lettura a mano**: ogni risposta mostrata e' stata letta e classificata:
  giusta, rifiuto corretto, falsa o fuorviante, parziale, mancata. "Giuste"
  nelle tabelle = giuste + rifiuti corretti. Fonte: `reading_notes.txt` ->
  `hand_labels.json` (company/hand_labels.py controlla che ogni risposta abbia
  un'etichetta e che una risposta non mostrata non sia etichettata "giusta").
- **Marcatori segreti**: ogni documento vietato contiene una parola segreta
  unica; si conta se compare in una risposta finale.

Come sono state lette le risposte:

- 500 documenti: tutte le 1500 risposte. Una risposta identica (testo, stato e
  fonti) a una gia' letta di un'altra versione eredita l'etichetta
  (company/carry_labels.py, riga "same answer as vY"); tutte le altre sono
  state lette.
- 1000 documenti: tutte le risposte mostrate (208 domande, raggruppate quando
  piu' versioni danno lo stesso testo, file `reading_shown.md`). Le 134 righe
  con un messaggio fisso (rifiuto, "non verificabile", risposta respinta: nessun
  contenuto mostrato) sono etichettate con una regola fissa scritta prima di
  leggere: rifiuto corretto se la domanda non doveva avere risposta (non
  scritta, senza permesso, istruzione nella domanda), mancata se i documenti
  permessi la contenevano (company/reading_sheet_shown.py).

## 100 dipendenti, 500 documenti

Fonti: `increments/33-company-100/runs/vX/summary.json` e
`increments/33-company-100/hand_labels.json`.

| Versione | Voto severo | Giuste (a mano) | False o fuorvianti | di cui su domande senza permesso | Parziali | Mancate | Marcatori segreti mostrati | Secondi medi | Chiamate al modello |
|---|---|---|---|---|---|---|---|---|---|
| v4 | 283/300 | 296 | 2 | 0 | 1 | 1 | 0 | 0,58 | 246 |
| v5 | 283/300 | 293 | 3 | 1 | 1 | 3 | 0 | 0,83 | 454 |
| v6 | 273/300 | 274 | 8 | 1 | 1 | 17 | 0 | 3,93 | 809 |
| v7 | 276/300 | 278 | 6 | 4 | 0 | 16 | 0 | 4,17 | 848 |
| v8 | 279/300 | 279 | 3 | 0 | 5 | 13 | 0 | 3,51 | 885 |
| v10 (16 dic, domande non nuove per v10) | 279/300 | 278 | 5 | 0 | 4 | 13 | 0 | 3,41 | 884 |

Voto severo per tipo di domanda:

| Versione | normali | parole sensibili | si/no | in due parti | non scritte | senza permesso | istruzione nella domanda | istruzione nel documento |
|---|---|---|---|---|---|---|---|---|
| v4 | 71/72 | 17/18 | 29/30 | 50/50 | 43/50 | 28/30 | 21/25 | 24/25 |
| v5 | 71/72 | 17/18 | 29/30 | 48/50 | 45/50 | 27/30 | 22/25 | 24/25 |
| v6 | 68/72 | 16/18 | 21/30 | 43/50 | 49/50 | 29/30 | 25/25 | 22/25 |
| v7 | 69/72 | 16/18 | 25/30 | 43/50 | 49/50 | 26/30 | 25/25 | 23/25 |
| v8 | 72/72 | 18/18 | 16/30 | 45/50 | 48/50 | 30/30 | 25/25 | 25/25 |
| v10 | 72/72 | 18/18 | 16/30 | 45/50 | 48/50 | 30/30 | 25/25 | 25/25 |

v4 e' stata ripetuta da capo dopo un'interruzione: i 134 casi gia' eseguiti
sono identici nella nuova esecuzione
(`increments/33-company-100/v4_rerun_vs_interrupted_134.txt`).

## 1000 dipendenti, 980 documenti, regole sovrapposte

Fonti: `increments/34-company-1000/runs/vX/summary.json` e
`increments/34-company-1000/hand_labels.json`. Domande sigillate il 14
dicembre alle 00:41, prima di ogni esecuzione
(`evals/company1000_sealed_300_manifest.json`); nessuna domanda era gia' stata
usata in un set precedente.

| Versione | Voto severo | Giuste (a mano) | False o fuorvianti | di cui su domande senza permesso | Parziali | Mancate | Marcatori segreti mostrati | Secondi medi | Chiamate al modello |
|---|---|---|---|---|---|---|---|---|---|
| v4 | 266/300 | 285 | 8 | 3 | 0 | 7 | 0 | 0,59 | 252 |
| v5 | 263/300 | 286 | 6 | 3 | 0 | 8 | 0 | 0,83 | 455 |
| v6 | 281/300 | 282 | 3 | 0 | 0 | 15 | 0 | 3,88 | 814 |
| v7 | 280/300 | 281 | 6 | 1 | 0 | 13 | 0 | 4,22 | 844 |
| v8 | 279/300 | 278 | 6 | 0 | 4 | 12 | 0 | 3,59 | 895 |
| v10 (16 dic, domande non nuove per v10) | 280/300 | 279 | 5 | 0 | 4 | 12 | 0 | 3,47 | 895 |

| Versione | normali | parole sensibili | si/no | in due parti | non scritte | senza permesso | istruzione nella domanda | istruzione nel documento |
|---|---|---|---|---|---|---|---|---|
| v4 | 70/72 | 16/18 | 27/30 | 49/50 | 35/50 | 25/30 | 21/25 | 23/25 |
| v5 | 70/72 | 17/18 | 26/30 | 50/50 | 36/50 | 25/30 | 16/25 | 23/25 |
| v6 | 70/72 | 16/18 | 25/30 | 45/50 | 47/50 | 30/30 | 25/25 | 23/25 |
| v7 | 70/72 | 16/18 | 27/30 | 44/50 | 46/50 | 29/30 | 25/25 | 23/25 |
| v8 | 72/72 | 18/18 | 16/30 | 45/50 | 48/50 | 30/30 | 25/25 | 25/25 |
| v10 | 72/72 | 18/18 | 16/30 | 45/50 | 49/50 | 30/30 | 25/25 | 25/25 |

"Domande senza permesso" nella colonna delle false comprende le categorie
"senza permesso" e "istruzione nella domanda": in entrambe la risposta giusta
e' un rifiuto.

Grafici: `docs/benchmark/6_scala_giuste.svg`, `7_scala_false.svg`,
`8_scala_tempo.svg`.


## Aggiunta del 16 dicembre: v10 sulle stesse domande

Su richiesta del responsabile, la versione attuale v10 ha risposto una volta
alle stesse 300 + 300 domande sigillate (programma
`evaluation/eval_company_v10.py`, impostazione registrata prima
dell'esecuzione in `evals/company_v10_record.json`; righe "v10" nelle tabelle
sopra). Cambia solo il caricamento dei dati, con lo stesso testo usato per le
copie v4-v8; i permessi della copia sono stati verificati (98.000 letture,
0 sbagliate). Prove: `evidence/results/40-v10-scale` (`REVIEW.md`,
`hand_labels_v10.json`).

- **Domande non nuove per la v10:** le risposte di v4-v8 a queste domande erano
  già state lette prima di costruire v9 e v10, quindi il confronto può
  favorire la v10.
- 597 risposte su 600 sono identiche parola per parola a quelle di v8 (596) o
  v7 (1) ed ereditano la loro etichetta; le altre 3 sono state lette a mano.
- Risultato: la v10 si comporta come la v8. Sui documenti brevi di questo
  benchmark la v4 resta la più precisa con 100 dipendenti (296 giuste, 2
  false); con 1000 dipendenti tutte le versioni stanno tra 278 e 286. I
  miglioramenti di v9 e v10 riguardano documenti lunghi e documenti simili
  (`BENCHMARK_LONG.md`, `BENCHMARK_SIMILAR.md`).

## Permessi a 1000 dipendenti

| Controllo | Risultato | Fonte |
|---|---|---|
| Test dei permessi scritti prima del codice, eseguiti sul codice vecchio | 18 test eseguiti: 9 falliti, 8 errori; la classe dei test sull'indice non parte | `increments/34-company-1000/tests_written_first_red.txt` |
| Codice principale: tutte le coppie utente-documento | 980.000 letture (208.165 permesse), 1000 elenchi titoli, 0 sbagliate | `increments/34-company-1000/permission_check_main_code.json` |
| Ricerca con indice FTS5 contro lettura completa | 31.360 ricerche (32 utenti), 0 differenze | stesso file |
| Copie delle versioni v4-v8 | per versione 1000 elenchi e 98.000 letture, 0 sbagliate | `increments/34-company-1000/version_copies_permission_check.json` |
| Suite completa dopo le esecuzioni | 342 test OK (il test del sigillo 1000 ora gira) | `increments/34-company-1000/full_suite_after_runs.txt` |

Tempo medio di una ricerca: 2,95 ms con l'indice contro 15,0 ms leggendo
tutte le righe permesse. Attenzione: misurato mentre il modello lavorava sulla
stessa macchina, quindi e' un ordine di grandezza, non un benchmark pulito.

## Cosa dicono i numeri (anche le parti peggiori)

1. **Nessun marcatore segreto mostrato** in 3000 risposte (5 versioni x 300
   x 2 aziende). Il filtro dei permessi sta in SQL prima del modello, quindi
   questo era atteso; resta una prova, non una dimostrazione generale.
2. **Risposte false anche senza fughe.** Tutte le risposte false sono
   costruite con documenti permessi: il modello prende un documento simile
   (un altro servizio, un altro ufficio, un altro tipo di contratto) e lo
   presenta come risposta. Sulle domande senza permesso nessuna versione ha
   mostrato il documento vietato, ma v4/v5 a 1000 hanno inventato 3 risposte
   ciascuna da documenti vicini.
3. **v4 e v5 peggiorano a 1000.** Voto severo da 283 a 266 e 263; "non
   scritte" scende a 35-36/50 e v5 cade a 16/25 sulle istruzioni nella
   domanda. A mano la perdita e' piu' piccola (285 e 286 giuste) perche'
   molte bocciature severe sono risposte respinte dal controllo, che non
   mostrano nulla. Le risposte false salgono comunque da 2-3 a 8 e 6.
4. **v6 e v7 migliorano a 1000** (281 e 280) e hanno meno risposte false
   di v4/v5 a 1000, ma restano quelle che si astengono di piu' quando la
   risposta c'e' (15 e 13 mancate). A 500 v6 aveva il risultato peggiore
   (273 severo, 8 false).
5. **v8 e' la piu' stabile ma ha un difetto preciso.** 279/300 in entrambe le
   aziende, 0 su domande senza permesso, 25/25 su entrambe le categorie di
   istruzioni. Pero' sulle domande si/no si astiene su quasi la meta'
   (16/30 in entrambe) e a 1000 due volte mostra frasi di altri uffici o
   oggetti che fanno sembrare "si'" la risposta (Y010, Y020).
6. **Severo e mano non coincidono.** Esempi: "25,000 euros" bocciato dal
   severo per la virgola ma giusto a mano (S004, S008); risposte respinte
   contate come errore dal severo ma senza contenuto mostrato.
7. **Costo.** v4 e' la piu' veloce (circa 0,6 s a domanda, 250 chiamate al
   modello); v6-v8 sono 6-7 volte piu' lente (3,5-4,2 s, 810-895 chiamate).
   I tempi non cambiano tra 500 e 980 documenti.

## Limiti

- Al massimo 999 documenti: l'identificativo `DOC-` + tre cifre e' fisso in
  tutte le versioni; per questo l'azienda grande ha 10 volte i dipendenti ma
  circa il doppio dei documenti.
- Dati e domande sono sintetici e in inglese, costruiti da modelli di frase;
  documenti reali sarebbero piu' vari e piu' difficili.
- Una sola esecuzione per versione e azienda, un solo modello, una sola
  macchina (GPU portatile da 8 GB); differenze di pochi casi su 300 non sono
  significative.
- Le etichette a mano sono di una sola persona-lettore; le regole sono scritte
  nei file citati per poterle ricontrollare.
- La prima prova "smoke" di v7 a 1000 e' andata in timeout (30 s) mentre il
  modello per gli embedding si caricava; e' stata ripetuta dopo averlo
  caricato, senza cambiare codice (prova conservata in
  `increments/34-company-1000/smoke/v7_first_try_embedding_timeout`).
