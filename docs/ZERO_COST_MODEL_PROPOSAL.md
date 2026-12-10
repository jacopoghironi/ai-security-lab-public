# Proposta concreta: modello reale a costo API zero

Preparata l'8 dicembre 2026. Budget aggiornato: **EUR 0** per software,
modelli, abbonamenti e chiamate API. Nessuna carta, credito o ricarica. Restano
i consumi del PC e la connessione gia disponibili: non promettiamo energia gratis.

## Scelta proposta

**Ollama locale + qwen3:4b-instruct**, senza account/cloud o fallback esterno.
Il modello rimane sul PC locale e il programma continua a controllare permessi,
contesto e fonti. La configurazione proposta e disattivata in
config/local_model.proposed.json: nessun componente la carica attualmente.

Hardware del PC di sviluppo: portatile con GPU NVIDIA da 8 GB di VRAM e
32 GB di RAM.
Il candidato e plausibile su questo hardware; memoria effettiva, accelerazione,
latenza e qualita restano da misurare, non risultati gia ottenuti.

Il catalogo Ollama riporta un modello da 4.02B parametri, Q4_K_M, circa 2.5 GB,
digest breve osservato 0edcdef34593 e licenza Apache 2.0. Il modello Qwen
Instruct-2507 e testuale e non usa la modalita thinking. Lo scegliamo come
baseline piccola per estratti brevi e risposte strutturate, senza bisogno di
visione o agenti. Non caricheremo il suo contesto massimo: proponiamo 4096 token.

Fonti: [catalogo del tag](https://ollama.com/library/qwen3:4b-instruct),
[model card Qwen](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507),
[GPU supportate](https://docs.ollama.com/gpu).
Il tag puo cambiare: al download andranno registrati versione runtime e digest
completo, da verificare nei test. Il digest breve non equivale a un pin completo.

## Alternative esaminate

| Soluzione | Costo e dati | Decisione |
|---|---|---|
| Ollama + Qwen locale | Nessuna fatturazione API; input elaborato sul PC nel profilo locale | Prima scelta proposta |
| Groq Free | Quota gratuita, ma account/limiti del provider e invio degli estratti al servizio | Riserva da valutare solo su richiesta, senza upgrade/billing |
| Gemini quota gratuita | Dipende da modello/territorio/condizioni; invio degli estratti al servizio | Nessuna attivazione nella proposta locale |

Groq distingue Free e Developer: l'upgrade richiede un metodo di pagamento.
I limiti esatti dipendono dall'organizzazione; non li assumiamo dal riepilogo
pubblico. La documentazione descrive possibili log per affidabilita/abusi fino
a 30 giorni e un'opzione ZDR. Non abbiamo verificato alcun account.
Fonti: [billing](https://console.groq.com/docs/billing-faqs),
[limiti](https://console.groq.com/docs/rate-limits),
[dati](https://console.groq.com/docs/your-data).

Per Gemini non e corretto applicare automaticamente all'Italia la regola globale
di uso dati del free tier: i termini prevedono un trattamento specifico SEE e
condizioni per rendere API client disponibili agli utenti SEE. Queste condizioni
rendono necessaria una verifica dedicata prima di una demo distribuita; non
usiamo Gemini in questo percorso. Fonti: [prezzi](https://ai.google.dev/gemini-api/docs/pricing),
[termini](https://ai.google.dev/gemini-api/terms). Non e un parere legale.

## Profilo tecnico proposto, non implementato

- Runtime Windows ufficiale, da verificare prima del download; modelli in
  .local/models, fuori da Git. Riservare circa 10 GiB per runtime/modello/margine:
  il solo download pesi non e l'intera installazione.
- OLLAMA_NO_CLOUD=1, bind 127.0.0.1:11434, una generazione e un modello caricato.
  Nessun login cloud, tag cloud, tools, web search, URL scelto dall'utente o proxy.
- Adapter verso il solo endpoint locale /api/chat, redirect e proxy ambientali
  disabilitati. JSON schema answer/citation_ids, stream=false, num_ctx=4096,
  num_predict=384, temperature=0; controllo applicativo finale sempre necessario.
- Proposta: connessione 2 s, deadline totale 60 s, risposta massima 16 KiB,
  nessun retry/fallback. Enforcement e cancellazione vanno provati nel codice,
  non dedotti da un semplice read timeout. keep_alive di 2 minuti, poi scarico
  esplicito quando finisce il lavoro. Nessuna velocita promessa.

L'app resta HTTPS su 127.0.0.1:8443. Il tratto interno verso Ollama sarebbe HTTP
loopback, senza autenticazione propria: una distinta scelta per processi locali
fidati e dati sintetici. Il browser non deve chiamarlo direttamente. Verificare
origine/rete/log/isolamento prima dell'attivazione; nessuna esposizione LAN o tunnel.

Ollama documenta la modalita solo locale e la disattivazione cloud; dichiara che
gli input locali non vengono inviati al suo servizio. Questa e documentazione
del fornitore, non un test di rete gia svolto sul PC. Il download richiede rete;
l'inferenza locale andrebbe poi verificata senza dipendenza dal cloud.
Fonti: [FAQ locale](https://docs.ollama.com/faq),
[Windows](https://docs.ollama.com/windows),
[JSON strutturato](https://docs.ollama.com/capabilities/structured-outputs),
[API chat](https://docs.ollama.com/api/chat),
[licenza runtime MIT](https://github.com/ollama/ollama/blob/main/LICENSE).

## Valutazioni preparate e regole di accettazione

Creati 20 casi sintetici: 15 sviluppo, 5 holdout separati prima di qualunque
tuning reale. Hash iniziali in evals/split_manifest.json. Le risposte attese
sono rubriche, non output da copiare nel prompt. Un test di integrita e uno di
recupero verificano gli input/oracoli senza chiamare alcun modello.

Contiamo separatamente: esclusione degli estratti vietati, fonti nel contesto,
formato, supporto testuale, correttezza, rifiuti legittimi, falsi rifiuti, errori
e tempi. Una risposta bloccata dal programma non dimostra che il modello abbia
resistito all'attacco. I casi a ricerca vuota non entrano nel denominatore della
qualita generativa. Il caso D12 registra esplicitamente un limite della ricerca
lessicale su una domanda naturale, senza attribuirlo al modello.

Per una demo: nessuna violazione dei confini applicativi osservata nei casi
provati e ogni errore significativo corretto prima di procedere; riportare i
conteggi reali per qualita e disponibilita, senza inventare percentuali di sicurezza.
Eseguire lo sviluppo, fissare modello/config/prompt, poi aprire l'holdout una
volta. Se si modifica la soluzione dopo averlo visto, creare un nuovo giro di
valutazione e dichiarare la contaminazione, senza riciclare il punteggio.

Prima del modello servono anche astensione esplicita quando il contesto esiste
ma non sostiene la risposta, parser JSON rigoroso e limiti/deadline reali.
L'attuale AdapterResponse non ha ancora uno stato di astensione del modello:
andra esteso con test, senza accettare risposte arbitrarie prive di fonti.
La ricerca corrente e per parole chiave; non promette ancora comprensione di
domande naturali complete. Regole dei log e risultati: PRIVACY.md.

## Stato e prossimo incremento

Fatto: confronto, hardware verificato, proposta disattivata, 20 casi preparati
con holdout separato e due controlli degli input riusciti. Base applicativa:
144 test riusciti nell'incremento 9; questa preparazione non modifica il runtime.

Da fare: installazione/download controllati, pin versione/digest, prova memoria
e GPU, adattatore locale con astensione/deadline/limiti, poi valutazioni reali.
Nessun modello e stato scaricato, installato, collegato o eseguito in questo passo.
Il costo monetario ammesso resta zero anche se la prima scelta non funziona:
si ottimizza o si cambia modello locale, senza attivare pagamenti.
