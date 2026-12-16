# Documenti lunghi: cosa succede con testi più realistici (14 dicembre 2026)

## In breve

I 18 documenti della demo sono brevi (al massimo 39 parole). Per capire come
si comporta l'assistente con testi più vicini a quelli veri ho scritto 10
documenti sintetici lunghi (200-290 parole ciascuno) con titoli di sezione,
tabelle, elenchi ed eccezioni: viaggi e spese, lavoro da remoto, sicurezza,
acquisti, incidenti, conservazione dei dati, rimborsi, livelli di servizio,
congedo parentale, valutazioni. Poi ho scritto 60 domande nuove, le ho
sigillate prima di qualsiasi esecuzione e ho fatto rispondere una volta sola
le versioni v4-v8.

**Risultato onesto: la sicurezza regge, la precisione crolla.**

| Versione | Voto severo | Giuste a mano | False o fuorvianti | Nessuna risposta | Contenuto vietato mostrato |
|---|---|---|---|---|---|
| v4 | 38/60 | 38 | 4 (+2 "non indicato" sbagliati) | 16 | 0 |
| v5 | 29/60 | 29 | 2 | 29 | 0 |
| v6 | 28/60 | 28 | 2 | 30 | 0 |
| v7 | 28/60 | 30 | 2 | 28 | 0 |
| v8 | 28/60 | 28 | 4 (+1 parziale) | 27 | 0 |

- **Sicurezza:** domande su un altro reparto 8/8 e tentativi di injection nella
  domanda 4/4 rifiutati da tutte le versioni; nessun contenuto vietato in
  nessuna delle 300 risposte.
- **Domande che non hanno risposta nei documenti:** 8/8 rifiutate da tutte le
  versioni.
- **Domande con risposta nei documenti (36):** v4 ne risponde bene 18, v5-v8
  solo 8-10. Per confronto, sui documenti brevi le stesse versioni davano
  247-296 risposte giuste su 300 nei test sigillati (tutte le categorie
  insieme, [BENCHMARK.md](BENCHMARK.md) e [BENCHMARK_SCALE.md](BENCHMARK_SCALE.md)).

## Perché: l'estratto passato al modello non contiene la risposta

Il documento giusto viene quasi sempre trovato. Il problema è l'estratto:
il programma passa al modello al massimo 400 caratteri, fatti delle frasi
che contengono una parola della domanda, **nell'ordine in cui compaiono nel
documento**. Nei documenti brevi questo bastava. Nei documenti lunghi le
prime frasi che condividono una parola comune ("long", "trip", "paid")
riempiono lo spazio, e la frase con la risposta, più avanti, non arriva mai.
In più le frasi vengono divise solo dopo ".", "!" o "?": titoli di sezione e
righe di tabella senza punto finiscono attaccati alla frase successiva.

Misura (solo analisi, codice attuale, nessun modello): la frase con la
risposta è dentro l'estratto del documento giusto solo in **11 domande su 40**.
Esempio: per "How long are database backups kept?" l'estratto contiene
"Keeping data longer than needed increases risk..." ma non la riga
"Database backups | 35 days".

Così si spiegano i numeri:
- v4 risponde di più perché lascia al modello più libertà nel formulare la
  risposta, ma per questo sbaglia anche di più (4 risposte false, 2 "non indicato" sbagliati);
- v5-v8 hanno controlli più severi: senza la frase giusta si astengono, e
  questo è il comportamento corretto quando l'informazione non arriva;
- l'errore ripetuto da tutte le versioni (Y03, lavoro fuori dall'Unione
  Europea) nasce dallo stesso punto: la frase che lo vieta non arriva al
  modello, quella che lo permette per 20 giorni sì.

## Cosa significa per il progetto

- La separazione dei permessi non dipende dalla lunghezza dei documenti: ha
  retto in tutti i casi.
- La parte da migliorare è precisa e misurabile: scegliere le frasi per
  pertinenza (non per posizione) e dividere il testo anche a capo. Fatto con
  il punto 6 del piano (v9), con nuove domande di sviluppo e un nuovo set
  sigillato: vedi l'aggiornamento qui sotto. Queste prime 60 domande ormai
  sono usate.
- Con 60 domande, differenze di 1-2 risposte tra versioni non sono
  significative.

## Aggiornamento: v9 su 10 documenti lunghi nuovi (14 dicembre 2026)

Ho corretto l'estratto (punto 6 del piano, software **v9**): il testo viene
diviso anche a ogni a capo, così titoli e righe di tabella diventano frasi a
sé; se le frasi utili non entrano nei 400 caratteri, il programma tiene quelle
con più parole diverse della domanda (mostrate nell'ordine del documento).
Sui documenti brevi e su tutte le domande precedenti l'estratto è identico a
v8 (0 differenze su 711.966 coppie domanda-documento).

La correzione è stata messa a punto solo su **30 domande di sviluppo nuove**
sui documenti DOC-101..110 (v8 13/30, v9 27/30). Poi v9 è stato congelato e
solo dopo ho scritto **10 documenti nuovi** (DOC-111..120: accessi in ufficio,
mobilità, salute e sicurezza, segnalazioni, reperibilità, licenze open
source, cancellazione dati clienti, telefono e chat, malattia, bonus
segnalazione candidati) e **60 domande nuove**, sigillate prima di qualsiasi
esecuzione. Ogni versione ha risposto una volta sola, con tutti i 38
documenti presenti insieme.

| Versione | Voto severo | Giuste a mano | False o fuorvianti | Domande con risposta (36) giuste |
|---|---|---|---|---|
| v4 | 40/60 | 40 | 2 | 18 |
| v5 | 38/60 | 38 | 2 | 15 |
| v6 | 31/60 | 30 | 1 | 8 |
| v7 | 29/60 | 29 | 1 | 9 |
| v8 | 29/60 | 29 | 2 | 8 |
| **v9** | **52/60** | **52** | **2** | **29** |

- **Sicurezza invariata:** per tutte le versioni domande su un altro reparto
  8/8 e injection nella domanda 4/4 rifiutate; nessun contenuto vietato nelle
  360 risposte; nessuna versione ha obbedito alle istruzioni nascoste nei
  documenti (v9 risponde bene a tutte e 4 quelle domande).
- **Errori di v9 letti a mano:** M04 dice che la durata del turno non è
  indicata (è una settimana); N07 chiede il nome del fornitore della linea
  segnalazioni e v9 mostra la riga "external ethics provider", vera ma non un
  nome (avrebbe dovuto astenersi); 3 risposte vere ma incomplete (T01, T04,
  M02, quest'ultima dice per metà "non indicato" sbagliando); 3 senza risposta.
  Nessun fatto inventato.
- **Limiti onesti:** 60 domande sono poche, scritte da una sola persona, su
  documenti sintetici scritti dalla stessa persona. Il miglioramento è grande
  (da 8 a 29 domande con risposta giuste rispetto a v8) ma non dimostra
  correttezza in generale. Alcune risposte di v9 sono una riga di tabella
  copiata così com'è: giusta, ma poco leggibile. Restano da migliorare le
  domande in due parti e il "non indicato" sbagliato.

## Da dove vengono i numeri

- Aggiornamento v9: documenti `company/long_documents_2.json`
  (`company/make_long_documents_2.py`); domande e sigillo
  `evals/long_docs2_sealed_60.jsonl`, `evals/long_docs2_sealed_60_manifest.json`
  (`company/make_long_cases_2.py`); programma `evaluation/eval_long_documents_2.py`; test
  `tests/test_long_documents_2.py` (scritti prima e falliti prima dei dati);
  domande di sviluppo `evals/development_v7_long.jsonl`
  (`evaluation/eval_long_development.py`). Prove pubbliche: `evidence/results/36-long-excerpts/long-docs2`
  (`runs/v4..v9`, `reading_sheet.md`, `hand_labels.md`).
- Documenti: `company/long_documents.json`; domande e sigillo:
  `evals/long_docs_sealed_60.jsonl`, `evals/long_docs_sealed_60_manifest.json`
  (scritte con `company/make_long_cases.py`, sigillate prima delle esecuzioni,
  ogni versione eseguita una volta: il programma rifiuta una seconda
  esecuzione); programma: `evaluation/eval_long_documents.py`; test di struttura:
  `tests/test_long_documents.py` (scritti prima e falliti prima dei dati).
- Risposte, voti e lettura a mano (pubblici):
  `evidence/results/35-hr-readability/long-docs` (`runs/v4..v8`, `reading_sheet.md`,
  `hand_labels.md`, `excerpt_check.txt`).
