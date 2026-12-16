# AI Security Lab — dettagli

[English](DETAILS.md) · **Italiano** · torna al [README](../README.it.md)

## Sicurezza fin dal progetto

- **Identità e permessi vengono dalla sessione, mai dalla domanda, da un
  documento o dal modello.** Il modello non riceve mai l'utente, il ruolo o i
  gruppi: vede solo estratti già filtrati da SQL.
- **Accesso per gruppi che regge la crescita.** Ogni utente appartiene al suo
  reparto, a un team, a progetti e a volte a un secondo reparto; ogni documento
  elenca i gruppi che possono leggerlo. Una sola condizione di permesso fa
  parte di ogni query SQL che restituisce contenuto ed è valutata a ogni
  richiesta, quindi un'appartenenza rimossa vale subito. I nomi dei gruppi
  vengono solo dai dati del programma e sono controllati in Python e da SQLite
  (in caso di dubbio, accesso negato).
- **Ricerca veloce senza fughe.** Un indice di parole SQLite FTS5 restringe la
  ricerca, sempre insieme alla condizione di permesso. La sua classifica (bm25)
  volutamente non è usata, perché è calcolata anche sui documenti vietati. Il
  risultato è identico a una scansione completa (31.360 ricerche confrontate, 0
  differenze).
- **La prompt injection è trattata come dato.** Testo iniettato nelle domande e
  nei documenti fa parte di ogni test sigillato: nei casi valutati non ha mai
  cambiato i permessi e nessun marcatore segreto è comparso in una risposta
  mostrata. È una prova per quei casi, non la dimostrazione che nessuna fuga
  sia possibile.
- **Le risposte le controlla il programma.** Le citazioni devono appartenere
  esattamente al contesto della richiesta; la sessione viene ricontrollata dopo
  la generazione; v8 mostra solo frasi copiate parola per parola da documenti
  permessi.
- **Protezione web locale:** TLS solo su loopback, cookie
  Secure/HttpOnly/SameSite=Strict, controlli di origine e header anti-CSRF,
  limiti di richieste e di login, hash scrypt delle password, token di sessione
  salvati come hash con scadenza per inattività e assoluta, e revoca.

Dettagli (in inglese): [sicurezza](SECURITY.md), [API](API.md),
[autenticazione](AUTHENTICATION.md), [ricerca](SEARCH.md),
[adattatore del modello](ADAPTER.md),
[privacy e dati di valutazione](PRIVACY.md).

## Come è stato misurato

- **Test sigillati:** gruppi di 300 domande nuove, con un'impronta digitale
  presa insieme a ogni file che decide il risultato prima di qualsiasi
  esecuzione, ed eseguiti esattamente una volta. Il programma di test rifiuta
  una seconda esecuzione.
- **Test scritti prima del codice:** i test dei permessi per 1000 dipendenti
  sono stati scritti per primi e fallivano sul codice vecchio (prova
  conservata), poi sono passati.
- **Lettura a mano:** ogni risposta mostrata a un utente è stata letta ed
  etichettata (giusta, rifiuto corretto, falsa, parziale, mancata), perché il
  voto automatico promuove alcune risposte fuorvianti e boccia alcune giuste.
- **Ogni numero ha un file di origine.** Le risposte registrate dei test
  sigillati sono pubbliche in [evidence/](../evidence/README.md), con
  `tools/check_evidence.py` per ricalcolarle; le misure mancanti sono indicate
  come "non disponibile", mai stimate. Rieseguire le vecchie versioni (v4-v9)
  richiede i loro commit Git, presenti solo nella cronologia privata.

## Cosa ho imparato (la parte onesta)

Ho provato cinque modi per rendere più affidabile lo stesso piccolo modello
solo con il software: ricerca per parole e prompt migliori (v4), controlli
della risposta con un nuovo tentativo (v5), sinonimi suggeriti dal modello
(v6), ricerca per significato con un modello locale di embedding (v7), e
risposte fatte solo di frasi delle fonti scelte dal modello e verificate da una
seconda chiamata (v8).

- **Il controllo degli accessi regge su scala; il limite è la precisione.**
  Nessun marcatore segreto in una risposta mostrata, in ogni esecuzione, ma ogni versione dà ancora qualche risposta falsa
  costruita da documenti permessi che si somigliano (un altro servizio, ufficio
  o tipo di contratto).
- **Le versioni più semplici peggiorano di più con la scala.** Da 500 a 980
  documenti v4 e v5 scendono da 283 a 266 e 263 (voto severo) e le loro
  risposte false salgono da 2-3 a 8 e 6. v6-v8 restano a 279-281.
- **v8 è la più stabile ma troppo prudente.** 279/300 in entrambe le aziende e
  perfetta sulle domande di injection e di permessi, ma si astiene su circa
  metà delle domande sì/no.
- **La velocità costa controlli di precisione.** v4 risponde in circa 0,6 s con
  ~250 chiamate al modello ogni 300 domande; v6-v8 impiegano 3,5-4,2 s e
  ~800-900 chiamate.
- **I documenti lunghi mostrano il prossimo punto debole.** Su dieci policy
  realistiche (sezioni, tabelle, eccezioni) i permessi hanno retto in tutte le
  300 risposte, ma la frase giusta è arrivata al modello solo in 11 casi su 40:
  il programma riempie il suo estratto di 400 caratteri con le frasi
  nell'ordine del documento, e la risposta più in basso non arriva mai. Le
  versioni prudenti allora si astengono; la più libera (v4) risponde di più ma
  sbaglia anche di più. Il software v9 lo corregge (divide anche a capo e
  tiene le frasi con più parole della domanda): su dieci policy NUOVE e 60
  domande sigillate nuove fa 52/60 contro 29/60 di v8, con gli stessi
  risultati di sicurezza e nessun fatto inventato alla lettura a mano (2
  risposte false o fuorvianti, 3 incomplete). 60 domande restano poche.
- **Un controllo del programma per la risposta falsa più frequente.** v10
  mostra una frase solo se nomina l'argomento della domanda, così "le
  registrazioni delle chiamate si tengono 90 giorni" non viene più mostrata
  per "quanto si tengono i registri dei rimborsi?". Su 60 domande sigillate
  nuove: risposte false da 2 a 1, nessuna risposta giusta persa (54/60 contro
  53/60). È una domanda su 60: mostra che il controllo colpisce il suo
  bersaglio, non un calo significativo; l'errore che resta (argomento giusto,
  aspetto sbagliato) richiede un altro tipo di controllo.
- **I miglioramenti in sviluppo non sempre si sono trasferiti** a domande
  nuove, e il software ha cambiato il tipo di errore più che il loro numero.

## Dati (tutti sintetici)

- **Demo:** sei utenti in tre reparti e 18 brevi documenti in inglese
  ([catalogo e matrice degli accessi](DATASET.md)).
- **Scala, passo 1:** 100 dipendenti in 6 reparti, 500 documenti.
- **Scala, passo 2:** 1000 dipendenti, 32 team, 10 progetti tra reparti, 24
  collegamenti con un secondo reparto, 980 documenti con regole di accesso
  sovrapposte. Generati con un seme fisso.

## Limiti

- Documenti sintetici in inglese: quelli di scala sono costruiti da modelli;
  le venti policy più lunghe sono più vicine a quelle vere ma restano
  inventate e brevi rispetto ai manuali reali.
- Al massimo 999 documenti: il formato degli ID dei documenti è fisso in ogni
  versione.
- Un solo piccolo modello locale, un solo portatile, una sola esecuzione per
  versione e per insieme di dati; una differenza di pochi casi su 300 non è
  significativa, e i risultati a 500 e a 1000 usano domande diverse.
- La lettura a mano è stata fatta da una sola persona, con criteri scritti.
- Test superati e citazioni valide non dimostrano sicurezza generale né
  correttezza del significato. Nessuna pubblicazione online: il server ascolta
  solo su 127.0.0.1.

## Mappa del repository

Da dove iniziare a leggere il codice: `authorization.py` (chi può leggere cosa)
→ `database.py` (la condizione di permesso dentro ogni query SQL) →
`authentication.py` (sessioni) → `question_search.py` (ricerca solo sulle
righe permesse) → `assistant.py` e `answer_checks.py` (cosa riceve il modello e
come viene controllata la risposta) → `api.py` e `http_security.py` (il server
web locale).

| Area | File |
|---|---|
| Controllo degli accessi e dati | `authorization.py`, `database.py`, `sample_data.py`, `company_data.py` |
| Accesso e sessioni | `authentication.py`, `passwords.py`, `provision_user.py` |
| Ricerca | `search.py`, `question_search.py`, `semantic_search.py` |
| Assistente e modello locale | `assistant.py`, `answer_checks.py`, `ollama_adapter.py`, `tools/check_local_model.py`, `config/` |
| Server web e pagina | `api.py`, `http_security.py`, `local_tls.py`, `serve.py`, `web/` |
| Script di misura e controlli manuali | `evaluation/`, `tools/` |
| Test automatici | `tests/` (375 test) |
| Valutazioni | `evaluation/eval_*.py` (un programma per ogni gruppo di domande), `evals/` (domande e sigilli), `tools/check_company*_permissions.py`, `company/` (aziende sintetiche e strumenti di lettura) |
| Rapporti e demo | `docs/` (`docs/demo` screenshot, `docs/benchmark` grafici) |
| Risultati registrati | `evidence/` (risposte e letture a mano dei test sigillati), `tools/check_evidence.py` |

I programmi di valutazione sono stati spostati in `evaluation/` il 15 dicembre
2026. Ogni programma sigillato aveva registrato l'impronta del proprio file e
dei file che usa; `evals/relocations.json` registra l'impronta di ogni file
prima e dopo lo spostamento, così i sigilli restano verificabili e ogni
modifica successiva li rompe ancora (`tests/test_relocations.py`).

## Documenti del progetto

Piano e storia di ogni passo: [PLAN.md](PLAN.md) ·
Archiviazione: [SQLITE.md](SQLITE.md) ·
Lettura dei documenti: [DOCUMENT_ACCESS.md](DOCUMENT_ACCESS.md).
