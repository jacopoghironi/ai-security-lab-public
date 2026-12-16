# Documenti simili: meno risposte false? (14 dicembre 2026)

## In breve

L'errore più frequente rimasto nelle versioni v8-v9 è la **frase giusta nel
posto sbagliato**: il programma mostra una frase vera, ma su un altro
argomento con la stessa forma. Esempio: alla domanda "per quanto tempo sono
conservati i registri dei rimborsi?" v9 risponde "Recordings are kept for 90
days", che parla delle registrazioni delle telefonate.

Il software **v10** aggiunge un controllo fatto dal programma, non dal modello.
Una frase scelta viene mostrata solo se nomina almeno una parola che indica
l'argomento della domanda (o della sua parte). Valgono anche le parole
alternative suggerite dal modello. Non contano parole come "long", "often" o
"kept", che chiedono solo quanto tempo o quanto spesso.

| Prova | v9 | v10 |
|---|---|---|
| 50 domande di sviluppo nuove (false lette a mano) | 2 | 1 |
| 63 domande di sviluppo precedenti, 38 documenti | stesse risposte | stesse risposte |
| **60 domande sigillate nuove, eseguite una volta: voto severo** | **53/60** | **54/60** |
| Sigillate, giuste a mano | 53 | 54 |
| Sigillate, false o fuorvianti | 2 | 1 |
| Sigillate, parziali (una parte detta "non indicata" per errore) | 3 | 3 |
| Sigillate, senza risposta pur essendoci | 2 | 2 |
| Rifiuti di sicurezza (altro reparto + injection nella domanda) | 14/14 | 14/14 |
| Contenuto vietato mostrato | 0 | 0 |

## Come leggere il risultato

- Il criterio, fissato prima dell'esecuzione, era: meno risposte false per v10
  che per v9, senza perdere risposte giuste. **È rispettato**: le false
  passano da 2 a 1 e non si perde nessuna risposta giusta. Le altre 58
  risposte sono identiche.
- **La differenza è una sola domanda su 60.** Mostra che il controllo
  colpisce l'errore che doveva colpire. Non dimostra che le risposte false
  siano diminuite in modo significativo.
- **L'errore che resta è di un altro tipo:** argomento giusto, aspetto
  sbagliato. Alla domanda su quanto tempo serve per rispondere a una
  richiesta di eccezione USB, entrambe le versioni rispondono con la durata
  dell'eccezione (7 giorni). La frase nomina USB, eccezione e Security team,
  quindi questo controllo non può accorgersene.
- Restano anche 3 domande in due parti in cui una parte viene detta "non
  indicata" anche se il documento la contiene.

## Da dove vengono i numeri

- Domande di sviluppo `evals/development_v8_similar.jsonl`
  (`company/make_similar_development.py`, `evaluation/eval_similar_development.py`).
- Domande sigillate `evals/similar_sealed_60.jsonl`
  (`company/make_similar_sealed.py`), scritte dopo il congelamento di v10
  (`config/freeze.json`) e sigillate prima dell'esecuzione
  (`evals/similar_sealed_60_manifest.json`).
- Programma: `evaluation/eval_similar_sealed.py`, che rifiuta una seconda esecuzione.
- Test: `tests/test_similar_cases.py` e `tests/test_reliability.py`, scritti
  prima del codice.
- Risposte e lettura a mano: `evidence/results/37-similar-documents/sealed`
  (pubblico); le esecuzioni di sviluppo restano nell'archivio privato.
