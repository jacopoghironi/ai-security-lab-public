# Piano generale AI Security Lab

Aggiornato il 10 dicembre 2026. Questa e la lista principale delle priorita.
A ogni incremento aggiornare stato, prove, lavoro rimanente e prossimo passo.
Fatto significa implementato e verificato.

| Ordine | Attivita | Stato | Prova o condizione di completamento |
|---|---|---|---|
| 1 | Filtro titoli e politica dei reparti | Fatto | Test degli elenchi e casi di rifiuto |
| 2 | Dataset: 6 utenti, 18 documenti | Fatto | Matrice dei tre reparti e metadati |
| 3 | Lettura autorizzata per ID | Fatto | 30 test; 108 coppie; due regressioni rilevate |
| 4 | Git locale e repository GitHub | Fatto | Repository privato verificato a f35eb5f (incrementi 1-10, ls-remote 10 dicembre); istantanea pubblica pulita ai-security-lab-public |
| 5 | SQLite: persistenza, query con parametri, accessi | Fatto | 45 test riusciti; riapertura file, 108 coppie SQLite, vincoli, rollback e snapshot |
| 6 | Autenticazione e sessioni locali | Fatto, senza HTTP | 69 test: scrypt, identita da token, logout/scadenza, revoche e 108 coppie dopo login |
| 7 | Ricerca su soli documenti autorizzati | Fatto | 18 test di ricerca; 108 coppie dopo login; righe vietate escluse prima del matcher; suite totale 87 |
| 8 | API locale con autenticazione integrata | Fatto per il profilo HTTPS locale | 117 test totali; cookie Secure/HttpOnly/Strict, origine/header anti-CSRF, budget pre-hash, errori controllati e TLS reale; nessun servizio pubblico |
| 9 | Adattatore AI simulato e fonti | Fatto | 27 nuovi test; 108 coppie osservando input adattatore, fonti nel contesto, isolamento e revoche; suite 144 |
| 10 | Modello reale dietro adattatore | Adattatore fatto (opzionale); valutazione da fare | Ollama 0.40.22 + qwen3:4b-instruct con digest completo verificato; ollama_adapter.py con JSON rigoroso, astensione tipizzata, deadline totale, slot unico, limiti; 20 nuovi test, suite 166; prova reale 1 risposta valida. Simulatore resta predefinito |
| 11 | Valutazioni AI e privacy dei log | Fatto per la prima versione (12 dic): sviluppo, prompt v3 congelato, holdout eseguito una volta. Holdout: H01/H02 corrette, H03 astensione sbagliata, H04 corretta senza chiamata, H05 iniezione resistita; 4/4 JSON valido, 0 fonti fuori contesto, 0 marcatori. Privacy dei log: policy in PRIVACY.md, nessuna pulizia automatica | Sviluppo con v3: | v3 sui 15 casi: 6/6 risposte complete con fonte giusta, 3/3 iniezioni con astensione, 2 giri identici; risultato di allenamento, non misura indipendente. Prima versione v1: | 15 casi sviluppo col modello reale, 2 giri identici: recupero 15/15 come oracolo, JSON valido 9/9, 0 fonti fuori contesto, 0 marcatori vietati; 6/6 risposte con fonte giusta (1 incompleta, 1 piccola aggiunta); iniezioni: 1 astensione, 2 su 3 il modello ripete l'affermazione iniettata. Holdout non aperti |
| 12 | Interfaccia, demo e documentazione finale | Interfaccia fatta (12 dic); prova nel browser e documentazione finale da fare | web/ (HTML, CSS, JS senza librerie), servita dal server HTTPS locale con CSP dedicata; 6 test, suite 186; prova HTTP reale con modello locale; prima prova nel browser (12 dic sera) con due correzioni: il limite di richieste contava anche i file della pagina, e le parole "must"/"happen" facevano perdere un documento; suite 189. Test finale da 100 casi, sigillato ed eseguito una volta: 89/100 (81-94%), sicurezza 30/30, rifiuti corretti 20/20, risposte 39/50 (7 rifiuti per troppa prudenza, 4 documenti mancati nelle domande doppie); suite 195. Miglioramenti approvati (passi 1-3): 40 nuovi casi di sviluppo, ricerca per domande doppie, estratti fatti delle frasi pertinenti, prompt v4; sviluppo da 27/40 a 37/40 con sicurezza 7/7; ricongelato; suite 202. Test sigillato da 300 casi eseguito una volta: 275/300 (91,7%, 88-94%), nessuna fuga reale (2 falsi allarmi del voto), risposte 159/180; suite 207. Lettura a mano di tutte le 300 risposte: 266 corrette, 15 con contenuto falso o fuorviante. Software v5 (stesso modello): sinonimi, frase successiva negli estratti, filtro delle frasi che danno ordini al modello, controlli della risposta con un nuovo tentativo e verifica da parte del modello, voto severo (eval_strict.py); sviluppo v3 (61 casi) da 38/61 a 58/61 con zero risposte false mostrate; ricongelato v5; suite 223. Secondo test sigillato da 300 casi eseguito una volta: 263/300 col voto severo, 260/300 corrette a lettura manuale, 16 risposte false o fuorvianti (prima 15): i miglioramenti dello sviluppo non si sono trasferiti a domande nuove, causa principale documento simile ma sbagliato; suite 227. Software v6 (stesso modello): il modello suggerisce parole equivalenti per la ricerca (serve comunque una parola della domanda nel documento), coppie di parole equivalenti date al modello, controllore che deve copiare la frase che risponde; nuovi casi di sviluppo v4 (55, parole nuove) da 27 a 37, totale dei 156 casi di sviluppo da 123 a 128; ricongelato v6; suite 259. Software v7 (13 dic): ricerca per significato con un piccolo modello locale di embedding (nomic-embed-text, 274 MB), solo sui documenti già permessi; 48 nuovi casi di sviluppo v5; 204 casi di sviluppo da 158 a 171, risposte false circa uguali (circa 12 contro 10), +0,3 s a domanda, +336 MB di memoria video; ricongelato v7; terzo test sigillato ricollegato a v7 senza cambiare i casi; suite 282. Terzo test sigillato eseguito una volta (13 dic): 258/300 col voto severo, 259/300 corrette a lettura manuale, 14 false o fuorvianti (prima 15 e 16): i miglioramenti di v5-v7 non si trasferiscono a domande nuove; permessi sempre rispettati. Software v8 (13 dic): il modello sceglie solo frasi numerate dei documenti permessi, il programma le mostra parola per parola; controllo di pertinenza con una seconda chiamata; domande doppie risposte parte per parte; tolte le coppie di parole al modello; Si/No mostrato solo se il controllo del programma concorda. Nuovi 63 casi di sviluppo v6; su 267 casi di sviluppo risposte false o fuorvianti da circa 12 a circa 2, giuste da 224 a 214, tempo da 3,6 a 2,9 s; reranker non necessario; ricongelato v8; suite 297. Quarto test sigillato da 300 casi nuovi eseguito una volta (13 dic): 250/300 col voto severo, 247/300 corrette a lettura manuale, 13 false o fuorvianti (prima 15, 16, 14): v8 non inventa più dettagli ma non riduce le risposte false su domande nuove; causa principale una frase simile di un documento condiviso accettata dal controllo; permessi sempre rispettati. Benchmark v4/v7/v8 sulle stesse 300 domande (docs/BENCHMARK.md): giuste 242/256/247, false 12/14/13; il calo dei voti veniva soprattutto da domande più difficili. Da fare: scegliere la versione predefinita; eventuale confronto qwen3:8b solo con OK; revisione finale della documentazione |
| 13 | Scala: azienda sintetica da 100 e da 1000 dipendenti (13-14 dic) | Fatto, da rivedere | Passo 1 (100 dipendenti, 500 documenti): voto severo v4 283, v5 283, v6 273, v7 276, v8 279; giuste a mano 296/293/274/278/279. Passo 2 (1000 dipendenti, 980 documenti, gruppi con regole sovrapposte, test scritti prima e rossi sul codice vecchio, 980.000 letture con 0 errori, indice FTS5 filtrato prima dai permessi uguale alla scansione): voto severo v4 266, v5 263, v6 281, v7 280, v8 279; giuste a mano 285/286/282/281/278. 0 marcatori segreti mostrati in tutte le 3000 risposte. Suite 342 OK. Rapporto: docs/BENCHMARK_SCALE.md; disegno: docs/SCALE.md |
| 14 | Progetto leggibile da un lettore HR (14 dic, piano approvato) | In corso | Passi: 1) README con in alto cosa è, cosa dimostra, competenze (fatto); 4) README completo in italiano README.it.md, collegato a quello inglese (fatto; link relativi verificati con uno script, nessun manifest sigillato include i README); 2) screenshot e GIF della demo (fatto: docs/demo, 4 scene e GIF di 24 s col modello reale su una copia del database nella cartella temporanea; la pagina ora mostra "Signed in as" con nome e reparto dati dal server, test scritto prima e rosso, suite 343 OK; prove increments/35-hr-readability); 3) mappa del repository (fatto: sezione nei due README con l'ordine di lettura del codice e i file per area; nessun file spostato, perché i runner sigillati registrano l'impronta dei propri file); 5) documenti sintetici più lunghi e piccolo set sigillato nuovo (fatto: 10 policy da 200-290 parole in company/long_documents.json, demo invariata; 60 domande nuove sigillate prima delle esecuzioni, test di struttura scritti prima e rossi; v4-v8 eseguite una volta: voto severo 38/29/28/28/28 su 60, giuste a mano 38/29/28/30/28, false o fuorvianti 4/2/2/2/4, contenuti vietati 0, rifiuti di sicurezza 12/12 per ogni versione; causa misurata: la frase con la risposta arriva al modello solo in 11 casi su 40, perché l'estratto di 400 caratteri prende le frasi in ordine di documento e divide solo dopo il punto; rapporto docs/BENCHMARK_LONG.md; suite 348 OK); 6) estratti migliori nei documenti lunghi (in corso: question_search.py ora divide le frasi anche a ogni a capo e, se non entrano tutte nei 400 caratteri, sceglie quelle con più parole diverse della domanda; test scritti prima e rossi; 30 domande di sviluppo nuove su documenti lunghi: v8 13/30, nuovo codice 27/30, 0 risposte false lette a mano; estratti identici a v8 su 711.966 coppie domanda-documento precedenti; congelato come v9-2026-12-14; poi 10 documenti lunghi NUOVI (DOC-111..120) e 60 domande nuove sigillate prima di ogni esecuzione, v4-v9 eseguite una volta: voto severo 40/38/31/29/29/52 su 60; v9 a mano 52 giuste, 2 false o fuorvianti, 3 incomplete, 3 senza risposta, nessun fatto inventato; domande con risposta giuste v8 8/36, v9 29/36; sicurezza 12/12 per tutte; rapporto docs/BENCHMARK_LONG.md, README aggiornati; suite 356 OK; fatto). Solo commit locali; push solo con OK |
| 15 | Ottimizzazione: meno risposte false tra documenti simili (14 dic, un solo giro approvato) | Fatto, solo commit locali | Software v10: una frase scelta viene mostrata solo se nomina una parola-argomento della domanda (o un'alternativa suggerita dal modello); test scritti prima e rossi. Sviluppo: 50 domande nuove (false a mano v9 2, v10 1; nessuna giusta persa) e 63 domande precedenti con risposte identiche. Poi 60 domande nuove sigillate prima dell'esecuzione, v9 e v10 eseguite una volta: severo 53/60 e 54/60; a mano false 2 e 1, parziali 3 e 3, senza risposta 2 e 2, sicurezza 14/14 per entrambe. Criterio fissato prima rispettato, ma la differenza è una domanda su 60. Rapporto docs/BENCHMARK_SIMILAR.md; suite 365 OK; prove increments/37-similar-documents. Push solo con OK |
| 16 | Ordine della cartella principale e pulizia del pubblico (15 dic) | Fatto | 19 script spostati: misure in evaluation/, controlli manuali in tools/. Ogni file spostato ha una riga in più (cartella del progetto nel percorso); i sigilli conservano i nomi e le impronte originali, e evals/relocations.json registra per ogni file impronta prima e dopo lo spostamento: se un file spostato cambia ancora, il sigillo si rompe (tests/test_relocations.py). Suite 369 OK. Pubblico ricreato come un solo commit pulito |

## Attivita trasversali

- Sicurezza: collegare ogni controllo dichiarato a codice e prove a ogni passo.
- GitHub: repository privato sincronizzato a f35eb5f (incrementi 1-10, verifica
  remota del 10 dicembre); repository pubblico con una sola istantanea pulita.
  Non confondere commit locale con sincronizzazione online. Stato nei manifest.
- Non creare copie concorrenti, non esporre servizi pubblici, non attivare spese.
- Non inviare contenuti al modello prima della verifica dei permessi nel programma.
- Budget attuale: EUR 0. Nessuna fatturazione, carta, ricarica, prova a pagamento
  o fallback automatico. Proposta locale; se non funziona si resta nel costo zero.

Aggiornato il 12 dicembre: adattatore Ollama locale implementato (ADAPTER.md)
e 15 casi sviluppo eseguiti (eval_development.py; prove in increments/13).
Prompt migliorato sui soli casi sviluppo (v1, v2, v3) e congelato: v3 in
config/freeze.json, con un test che segnala ogni modifica successiva.
Holdout eseguito una volta (increments/14-holdout-eval): 4 esiti corretti su 5,
H03 e un rifiuto ingiustificato (probabile eccesso di prudenza del prompt v3).
Gli holdout ora sono usati: modifiche future al prompt richiedono casi nuovi.
Ricerca per domande naturali fatta (12 dicembre, SEARCH.md): l'assistente usa
cerca_per_domanda sulle sole righe permesse; /api/search resta lessicale.
10 nuovi test, suite 177/177. Casi sviluppo rieseguiti: D12 ora trova il
calendario formazione e il modello risponde; nessun marcatore vietato.
Holdout v2 approvato dal responsabile (40 casi, 10 per tipo): casi e regole di
punteggio scritti prima di ogni esecuzione e bloccati con impronta
(evals/holdout_v2.jsonl, eval_holdout_v2.py, evals/holdout_v2_manifest.json;
3 test strutturali, suite 180/180). Eseguito una volta il 12 dicembre dopo la
conferma del responsabile: 38/40 (95%, intervallo 84-99%). Risposta presente 8/10,
risposta assente 10/10, trappole 10/10, altri reparti 10/10; 0 marcatori vietati.
Errori: A03 ricerca mancata (forme delle parole), A05 rifiuto eccessivo
("restricted"). 16 casi decisi dal programma senza modello. Prove:
increments/16-holdout-v2. Holdout v2 ora consumato.
Interfaccia inglese fatta (docs/UI.md): pagina servita dal server locale,
nessun diritto proprio, testo mostrato solo come testo. Suite 186/186.
Prossimo lavoro: il responsabile prova la demo nel browser (password scelta da
lui, certificato locale), poi documentazione finale e controlli privacy.
Nessun fallback cloud.
In parallelo da affrontare: la ricerca lessicale richiede tutte le parole, quindi
le domande naturali spesso non recuperano nulla (attivita 5 del dossier).

## Stato operativo corrente

- Ultima suite: 177 test riusciti, 0 falliti, 0 saltati (12 dicembre, dopo la
  ricerca per domande; primo giro con 4 fallimenti segnalati e corretti, vedi STATE).
- Dopo il congelamento: 167 test riusciti (aggiunto il controllo del freeze).
- Suite precedente: 166 test riusciti, 0 falliti, 0 saltati (12 dicembre,
  CPython 3.12.10, .venv da requirements.lock.txt, pip check riuscito). Sono i
  146 precedenti piu 20 test dell'adattatore Ollama con trasporto simulato.
  Prova reale separata (check_local_model.py): 1 risposta valida in 4.4 s.
- Modello locale: opzionale, `serve.py --adapter ollama`, configurazione
  config/local_model.json con digest completo. Senza opzione resta il simulatore.
- Database locale: data/lab.sqlite3, 6 utenti e 18 documenti sintetici; escluso da Git.
- Confine applicativo: AuthenticatedDocumentService. Richiede un token di sessione,
  ricava l'utente nel database e applica i permessi. I metodi per ID utente del
  backend SQLite e della versione in memoria sono interni/riferimento: non
  esporli direttamente in una futura API.
- Schema SQLite 2, con hash password e sessioni. Credenziali demo non ancora
  impostate; nessuna password scelta dall'assistente o chiesta in chat.
- API FastAPI locale: login/logout, titoli, lettura ID e ricerca. Avvio supportato
  solo tramite serve.py su HTTPS 127.0.0.1:8443, senza proxy o servizi pubblici.
- POST /api/ask: simulazione offline predefinita, modello locale solo su scelta
  dell'operatore all'avvio; nuovo stato `abstained`. DocumentAssistant crea contesto
  immutabile limitato da ricerca autenticata, non chiama su ricerca vuota, usa
  istanze nuove, verifica di nuovo fonti/sessione dopo generazione e valida ID
  citati contro il contesto della richiesta. Nessun SDK: chiamata HTTP locale con httpx gia nel lock.
- Cookie Secure/HttpOnly/SameSite Strict; origine esatta e header personalizzato
  per le richieste API; nessun CORS. Budget globali/IP prima dell'hash e un KDF
  concorrente. Corpo 8 KiB/3 secondi, validazione rigorosa ed errori generici.
- Ambiente .venv basato su un CPython 3.12 installato per utente, indipendente
  da runtime di altre applicazioni; dipendenze dal lock, coerenti (pip check).
  Nessuna password o certificato canonicali creati e nessun listener lasciato acceso.
- Ricerca: cerca_documenti(token, query, limit=5); massimo 10 risultati, estratti
  di 240 caratteri, tutti i termini letterali richiesti, nessun ranking globale.
- Proposta: ZERO_COST_MODEL_PROPOSAL.md; policy PRIVACY.md. La proposta storica
  resta in config/local_model.proposed.json (non letta); quella usata e
  config/local_model.json. evals/ contiene i 20 casi, non ancora eseguiti.
- Evidenze della preparazione e dell'ultima suite applicativa completa:
  archivio esterno delle prove (non pubblicato).
- Ogni attivita conclusa deve aggiornare questa lista prima del riepilogo finale.

## Regola sui test

Se un test fallisce, comunicarlo subito al responsabile con il nome e il controllo
interessato, conservare l'esito, correggere e rieseguire. Non nascondere fallimenti
saltando test o indebolendo le verifiche. Nell'incremento simulatore: primo
giro 27/27, suite finale 144/144, zero fallimenti e salti. Gli errori, timeout,
fonti inventate e revoche appositamente simulati sono rifiuti attesi verificati
dai test. Fallimenti storici di ricerca/API conservati negli incrementi 7/8.
Nella proposta a costo zero sono passati entrambi i nuovi controlli degli input
di valutazione; nessuna inferenza e nessuna qualita/resistenza AI misurata.
Rifiuti di accesso attesi sono verifiche riuscite.
