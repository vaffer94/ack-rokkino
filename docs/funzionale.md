# Descrizione funzionale — cosa fa il sistema

Questo documento spiega il comportamento del sistema dal punto di vista di chi
lo usa, senza dettagli implementativi (per quelli: [README](../README.md)).

## In una frase

In casa c'è un Arduino che ogni 10 minuti misura temperatura, umidità,
luminosità e gas; il Raspberry raccoglie tutto, ci aggiunge meteo e pollini di
Milano, e mostra la situazione su una pagina sempre aggiornata sul Kindle e su
una dashboard consultabile da qualunque browser di casa.

## Cosa misura e ogni quanto

| Cosa | Fonte | Frequenza |
|---|---|---|
| Temperatura, umidità, luminosità interne | Arduino (shield ENV) | ogni 10 minuti al server |
| Gas (fumo/GPL, valore grezzo MQ2) | Arduino | controllo ogni 10 s, invio ogni 10 min |
| Meteo esterno (temperatura, umidità, cielo) | Open-Meteo, coordinate zona Bocconi | ogni 10 minuti |
| Pollini (graminacee, betulla, ontano, artemisia, olivo, ambrosia) | Open-Meteo Air Quality | ogni ora |
| Temperatura e umidità della **serra** | Termometro Zigbee Sonoff IP65 → chiavetta sul Raspberry | salvato ogni 30 minuti |

In parallelo, l'Arduino continua a fare quello che faceva già prima di questo
progetto: invio a ThingSpeak ogni 20 secondi e log su microSD (ora ogni 10
minuti, allineato all'invio al server).

## La pagina Kindle (`/kindle`)

Pensata per restare sempre aperta sul Paperwhite come "quadro di controllo":

- **si aggiorna da sola ogni 10 minuti** (nessuna interazione necessaria);
- in alto due tabelle affiancate con i valori attuali: temperatura, umidità,
  luminosità | gas, stato allarme, meteo fuori, graminacee;
- sotto, 5 grafici in bianco e nero con l'andamento **delle ultime 24 ore**:
  temperatura (interna continua + esterna tratteggiata), umidità (idem),
  gas con linea allarme ALTO/BASSO, luminosità, e pollini;
- il grafico **pollini** è diverso dagli altri: mostra la **media giornaliera
  degli ultimi 15 giorni** (un punto al giorno) per graminacee, betulla e
  ambrosia — serve a capire come sta andando la stagione, non l'ora per ora;
- una riga **Serra** con temperatura e umidità dell'ultima lettura, e un
  grafico serra (temperatura continua con la scala a sinistra, umidità
  tratteggiata con la scala a destra);
- tutto è dimensionato per stare **in una sola schermata** del Paperwhite.

## La dashboard (`/dashboard`)

Per Mac e telefono, interattiva:

- stessi 5 grafici, a colori, uno sotto l'altro, con tooltip al passaggio;
- selettore periodo **Oggi / Settimana / Mese** (vale per tutti i grafici
  tranne i pollini, che restano sui 15 giorni);
- il grafico pollini mostra tutte e 6 le specie;
- **due grafici della serra**:
  - **Serra**: temperatura e umidità della serra, con le etichette dei valori;
  - **Serra ed esterno**: 4 linee, continue per la serra e tratteggiate per
    il meteo esterno. Serve a vedere se la serra segue l'esterno (per esempio
    se scalda più in fretta col sole). Questo grafico non ha etichette, per
    non affollarlo: il valore si vede toccando la linea;
- oltre alla linea, sui grafici compaiono pallini con il **valore numerico**
  sui massimi/minimi locali e sull'ultima misura, sempre visibili (non solo
  al passaggio del mouse); quanti punti vengono etichettati si adatta alla
  larghezza dello schermo per restare leggibile — su telefono la densità è
  **ancora in via di aggiustamento**, non del tutto soddisfacente;
- in fondo alla pagina, tre tabelle con le **ultime letture grezze**
  (sensori interni, serra e meteo esterno); sopra la tabella della serra c'è
  la **batteria del sensore** (ultimo valore noto, in percentuale). Quando
  scende **sotto il 15%** arriva una notifica Telegram, una volta sola: si
  riattiva solo dopo che la batteria è tornata sopra il 30% (pile cambiate), sempre le più recenti disponibili
  indipendentemente dal periodo scelto sopra;
- si aggiorna da sola ogni 5 minuti.

## L'allarme gas: come funziona davvero

Quattro livelli di reazione, dal più immediato al più "storico":

1. **Subito (entro 10-40 secondi)**: l'Arduino controlla il gas ogni 10
   secondi; se rileva un aumento sospetto e persistente (3 letture consecutive
   oltre il +20% rispetto alla base), suona il buzzer con la melodia e manda
   l'alert ad Alexa tramite VoiceMonkey. Questo non dipende dal Raspberry:
   funziona anche se il server è spento.
2. **Notifica Telegram**: appena il Raspberry riceve una lettura con allarme
   attivo (e non l'aveva già segnalato), manda subito un messaggio Telegram
   ("🚨 Allarme gas rilevato!"). Non ripete la notifica finché l'allarme resta
   attivo di lettura in lettura; se rientra e poi si ripresenta, avvisa di nuovo.
3. **Sul Kindle e in dashboard**: il campo "Allarme gas" nella tabella e la
   linea ALTO/BASSO nel grafico gas indicano se c'è stato **almeno un allarme
   negli ultimi 10 minuti**. Anche un allarme durato 30 secondi tra un invio e
   l'altro viene registrato: l'Arduino se lo "ricorda" fino all'invio
   successivo. ALTO su un intervallo = in quei 10 minuti qualcosa è successo.
4. **Storico**: gli allarmi restano nel database per sempre, quindi nei
   periodi Settimana/Mese della dashboard si vede quando sono avvenuti.

Nota: nei primi 2-3 minuti dopo l'accensione dell'Arduino il sensore MQ2 si
sta scaldando e legge valori in salita — può scattare un falso allarme al boot.

## Il promemoria "chiudi la finestra"

Pensato per l'estate: capita di aprire la finestra al mattino per far scendere
la temperatura, e di dimenticarsene quando l'aria esterna torna a scaldare —
a quel punto tenerla aperta comincia a scaldare la stanza invece di raffrescarla.

Il Raspberry osserva i dati che ha già (temperatura interna ed esterna) e:

- **si attiva solo d'estate**, quando la temperatura esterna è sopra i 25°C
  (sotto quella soglia il calcolo diventa instabile ed è comunque un problema
  diverso, da affrontare a parte in futuro);
- **capisce da solo quando la finestra è stata aperta**: quando l'esterna è
  più fredda dell'interna e l'interna scende in modo continuo (non un singolo
  scatto isolato — un raggio di sole diretto sul sensore può far salire la
  lettura per un istante e poi rientrare da solo, e questo non conta come
  "finestra aperta");
- **avvisa su Telegram quando è il momento di richiuderla**: quando l'esterna
  torna davvero a salire (non un singolo rialzo, serve una tendenza chiara
  nell'ultima quarantina di minuti) e anche l'interna comincia a risalire;
- manda **una sola notifica** per apertura (non ripete il messaggio se non la
  richiudi), e si "resetta" da solo se dopo 6 ore non è successo nulla.

Richiede un bot Telegram configurato (token e chat id in `server/.env`, non
committato — vedi `docs/deploy.md`); senza quella configurazione il resto del
sistema continua a funzionare normalmente, semplicemente non arriva nessuna
notifica.

## I pollini: come leggerli

Il valore è la **media giornaliera in grani/m³**, lo stesso formato dei
bollettini pollinici. Per le **graminacee** le fasce indicative sono:

| Fascia | grani/m³ |
|---|---|
| Bassa | sotto 30 |
| Media | 30–49 |
| Alta | 50–149 |
| Molto alta | 150 e oltre |

La riga "Graminacee" nella tabella del Kindle mostra invece l'**ultimo valore
corrente** (l'ultima lettura oraria), utile per decidere se uscire adesso.

## Cosa succede se qualcosa non va

- **Il Raspberry è spento / la rete cade**: l'Arduino continua a funzionare in
  autonomia (allarme, buzzer, Alexa, ThingSpeak, log su SD). I dati di quel
  periodo non arrivano al server e restano un buco nei grafici; nessun recupero
  retroattivo.
- **Open-Meteo non risponde**: il server salta quel giro e riprova dopo 10
  minuti; sensori e pagine continuano a funzionare.
- **Fuori stagione pollini** (o dato non disponibile): il grafico pollini
  mostra "Nessun dato" senza errori.
- **Riavvio del Raspberry**: il container riparte da solo, i dati storici sono
  al sicuro (il database vive fuori dal container).
- **Telegram non risponde, o `server/.env` senza le credenziali**: la
  notifica non parte (viene solo scritta nei log), ma sensori, pagine e
  database continuano a funzionare come sempre.
