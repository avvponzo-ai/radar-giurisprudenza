# LexRadar Civile — Studio Legale Ponzo

## Installazione per Webnode (senza Aruba)
1. Creare un repository GitHub (pubblico solo se si desidera pubblicare il radar), con branch principale `main`. Caricare il contenuto di questa cartella, compresa `.github/workflows/radar.yml` (cartella nascosta). Non caricare documenti di clienti né dati riservati.
2. Settings → Pages → Build and deployment → Source: GitHub Actions. In Settings → Actions → General, consentire la scrittura del workflow nel repository, se necessario. Avviare Actions → LexRadar Civile → Run workflow.
3. Verificare che il job abbia pubblicato `site` e che `radar.json` mostri la data del tentativo e le fonti effettivamente riuscite. Aprire l'indirizzo Pages restituito da GitHub; non è necessario un server Aruba.
4. In Webnode, aggiungere un blocco HTML e incollare il codice di `webnode-iframe.txt`, sostituendo l'indirizzo di esempio con quello reale. Verificare l'anteprima mobile; modificare l'altezza se necessario. In alternativa usare un link al radar se il piano Webnode blocca iframe.

## Frequenza e controllo (solo amministratore)
- Il workflow è avviato ogni 6 ore al minuto 17 UTC. Con tutte le fonti riuscite esegue la ricerca dopo almeno 11 ore dall'ultimo tentativo (normalmente due cicli al giorno); con copertura parziale riprova dopo almeno 5 ore. L'avvio manuale forza una ricerca.
- Dopo la pubblicazione, il controllo `verify.py` legge l'archivio effettivamente pubblicato e confronta la data con il repository. Il controllo fallisce se l'archivio è scaduto, non corrisponde al repository oppure se la copertura dell'ultimo ciclo è incompleta. L'archivio precedente resta disponibile.
- Attivare le notifiche dei workflow falliti in GitHub Settings → Notifications → Actions. Controllare che l'utente che ha impostato la pianificazione riceva le notifiche.
- Per rilevare anche l'assenza totale di esecuzioni, configurare un monitor esterno indipendente dell'URL pubblico `radar.json` che controlli la data `last_success` (meno di 24 ore) e segnali ritardi; il semplice HTTP 200 non basta. Il monitor indipendente non è attivato da questo pacchetto.
- La pagina espone solo l'ultimo aggiornamento utile e lo stato editoriale (aggiornato, parziale, in ritardo, da confermare). Nessuna nuova notizia viene inventata; un ciclo con zero novità può essere valido se le fonti hanno restituito risultati riconoscibili. Il browser controlla eventuali nuove pubblicazioni ogni 15 minuti mentre la pagina è aperta.
- GitHub può ritardare, saltare o sospendere workflow programmati; non esiste garanzia assoluta di puntualità. Controllare il primo ciclo reale e i successivi due giorni prima di considerare il servizio operativo.
- Gli indici manuali sono consultabili ma non fanno parte del calcolo della copertura automatica. Il raccoglitore riconosce collegamenti, non verifica le decisioni. Gli errori delle fonti non cancellano i risultati acquisiti. Deduplicazione per URL; fonti e parser richiedono manutenzione. Rispettare le condizioni di accesso delle fonti. Le schede iniziali sono tratte dal file fornito e non verificate.

## Prova locale
Aprire `site/index.html` per l'archivio iniziale, oppure eseguire `python -m http.server 8000 --directory site` e visitare http://localhost:8000. Per provare il raccoglitore: `pip install -r requirements.txt`, poi `python update.py --force` (forza eccezionalmente un ciclo). `python -m unittest test_update.py` verifica parser e scarto di elementi non pertinenti con esempi sintetici. Il funzionamento end-to-end con i siti remoti richiede la prova sul repository attivato.

## Monitoraggio indipendente predisposto
Creare un check Simple su healthchecks.io con Period 20 ore e Grace 4 ore e notifiche email. Copiare privatamente il Ping URL nel secret del repository `HEALTHCHECKS_URL` (Settings → Secrets and variables → Actions → New repository secret). Il workflow invia il segnale solo dopo verifica della pubblicazione e copertura completa, se l'ultimo ciclo completo risale a meno di due ore. Un aggiornamento parziale non azzera il controllo. Non condividere il Ping URL. Il controllo è predisposto, non ancora attivato.

L'archivio iniziale è stato svuotato delle 16 schede prive di collegamento verificato: le prime segnalazioni arriveranno dal primo ciclo effettivo. Non pubblicare dati riservati.
