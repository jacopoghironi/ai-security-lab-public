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
| 10 | Modello reale dietro adattatore | Proposta EUR 0 pronta; installazione/integrazione da fare | Ollama locale + qwen3:4b-instruct, hardware verificato, profilo disattivato; provare digest/GPU/deadline/astensione prima di attivare |
| 11 | Valutazioni AI e privacy dei log | Casi/policy preparati; esecuzione reale da fare | 15 casi sviluppo + 5 holdout con hash, 2 controlli input/oracoli passati; nessun risultato AI reale |
| 12 | Interfaccia, demo e documentazione finale | Da fare | Avvio riproducibile, demo in inglese, limiti e contributi personali |

## Attivita trasversali

- Sicurezza: collegare ogni controllo dichiarato a codice e prove a ogni passo.
- GitHub: repository privato sincronizzato a f35eb5f (incrementi 1-10, verifica
  remota del 10 dicembre); repository pubblico con una sola istantanea pulita.
  Non confondere commit locale con sincronizzazione online. Stato nei manifest.
- Non creare copie concorrenti, non esporre servizi pubblici, non attivare spese.
- Non inviare contenuti al modello prima della verifica dei permessi nel programma.
- Budget attuale: EUR 0. Nessuna fatturazione, carta, ricarica, prova a pagamento
  o fallback automatico. Proposta locale; se non funziona si resta nel costo zero.

Ambiente ripristinato il 10 dicembre (vedi sotto).
Prossimo lavoro: installazione/download controllati del runtime/modello locale,
pin versione/digest e prova GPU/memoria; poi adattatore con JSON rigoroso,
astensione dopo recupero, limiti/deadline/cancellazione e test. Nessun fallback
cloud. Solo dopo eseguire i 15 casi sviluppo, fissare config/prompt e aprire i
5 holdout. La proposta non attiva alcun componente automaticamente.

## Stato operativo corrente

- Ultima suite completa: 146 test riusciti, 0 falliti, 0 saltati (10 dicembre,
  CPython 3.12.10 per utente, .venv ricreata da requirements.lock.txt, pip check
  riuscito). Comprende i 144 precedenti e i 2 controlli dei casi. Nessuna prova
  con modello reale.
- Database locale: data/lab.sqlite3, 6 utenti e 18 documenti sintetici; escluso da Git.
- Confine applicativo: AuthenticatedDocumentService. Richiede un token di sessione,
  ricava l'utente nel database e applica i permessi. I metodi per ID utente del
  backend SQLite e della versione in memoria sono interni/riferimento: non
  esporli direttamente in una futura API.
- Schema SQLite 2, con hash password e sessioni. Credenziali demo non ancora
  impostate; nessuna password scelta dall'assistente o chiesta in chat.
- API FastAPI locale: login/logout, titoli, lettura ID e ricerca. Avvio supportato
  solo tramite serve.py su HTTPS 127.0.0.1:8443, senza proxy o servizi pubblici.
- POST /api/ask: solo simulazione offline. DocumentAssistant crea contesto
  immutabile limitato da ricerca autenticata, non chiama su ricerca vuota, usa
  istanze nuove, verifica di nuovo fonti/sessione dopo generazione e valida ID
  citati contro il contesto della richiesta. Nessun modello o SDK connesso.
- Cookie Secure/HttpOnly/SameSite Strict; origine esatta e header personalizzato
  per le richieste API; nessun CORS. Budget globali/IP prima dell'hash e un KDF
  concorrente. Corpo 8 KiB/3 secondi, validazione rigorosa ed errori generici.
- Ambiente .venv basato su un CPython 3.12 installato per utente, indipendente
  da runtime di altre applicazioni; dipendenze dal lock, coerenti (pip check).
  Nessuna password o certificato canonicali creati e nessun listener lasciato acceso.
- Ricerca: cerca_documenti(token, query, limit=5); massimo 10 risultati, estratti
  di 240 caratteri, tutti i termini letterali richiesti, nessun ranking globale.
- Proposta: ZERO_COST_MODEL_PROPOSAL.md; policy PRIVACY.md. Config proposta
  disattivata in config/local_model.proposed.json; evals/ contiene i 20 casi.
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
