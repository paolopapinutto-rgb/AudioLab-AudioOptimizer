# AudioLab - AudioOptimizer 2.0

AudioOptimizer analizza un brano che suona bene (il **riferimento**) e avvicina al suo suono i file "piatti": equalizzazione, ampiezza stereo, calore e volume, con un limiter trasparente. Tutto funziona sul tuo computer, senza internet.

## Scarica

| Sistema | File |
|---|---|
| Windows 10/11 (64 bit) | **AudioOptimizer_Setup.exe** (installatore) oppure AudioOptimizer_Windows.zip |
| Mac Intel (macOS 11 o più recente) | **AudioOptimizer_Mac_Intel.dmg** oppure AudioOptimizer_Mac_Intel.zip |
| Mac con chip M1, M2, M3, M4… (macOS 12.3 o più recente) | **AudioOptimizer_Mac_AppleSilicon.dmg** oppure AudioOptimizer_Mac_AppleSilicon.zip |
| Aggiornamento (chi ha già la base 3, Windows e Mac) | **AudioOptimizer_App.zip** |
| Guida all'uso (PDF, con le immagini) | **Guida_AudioOptimizer.pdf** |

**Chi ha la 1.9.1 o una versione precedente deve scaricare una volta il programma completo** (la 2.0 ha una base nuova, la base 3). Da lì in poi si aggiorna con il pulsante **Aggiorna** in alto a destra.

Per sapere che Mac hai: menu Apple → Informazioni su questo Mac. "Chip Apple M…" = Apple Silicon, "Processore Intel…" = Intel.

**Windows:** avvia `AudioOptimizer_Setup.exe` e segui i passi: crea il collegamento nel menu Start (e, se vuoi, sul desktop), non chiede la password di amministratore e si disinstalla da Impostazioni → App. Se compare «Windows ha protetto il PC» scegli «Ulteriori informazioni» → «Esegui comunque» (il programma non è firmato). In alternativa estrai lo zip dove vuoi e avvia `AudioOptimizer.exe`.

**Mac:** apri il file `.dmg` e trascina la cartella AudioOptimizer su Applicazioni (oppure estrai lo zip e sposta la cartella col Finder), poi la prima volta tasto destro su AudioOptimizer.app → Apri → Apri (l'app non è firmata da Apple). Se macOS dice che l'app "è danneggiata" (succede soprattutto sui Mac con chip M), apri il Terminale e scrivi `xattr -dr com.apple.quarantine ` seguito dalla cartella AudioOptimizer trascinata nella finestra, poi Invio.

## Cosa fa

- **Riferimento:** analizza il brano buono e salva il **profilo** (curva di frequenza, ampiezza stereo per bande, LUFS, true peak, crest factor). EQ e stereo si misurano sulle **parti forti** (drop, ritornelli), così intro e break non spostano la correzione.
- **Equalizzazione (EQ match)** a fase lineare: quanto applicare, dettaglio Morbido/Medio/Preciso, limite ±12 dB, nessuna spinta dove il file non ha contenuto (es. MP3 tagliati in alto).
- **Ampiezza stereo:** lati verso il riferimento, precisione Bande o Fine, bassi in mono; il centro non viene toccato. **Bilancia sinistra e destra:** porta i due canali allo stesso volume.
- **Calore:** saturazione Nastro o Valvola, sovracampionata.
- **Volume e limiter:** LUFS del riferimento o scelto, tetto true peak, clipper morbido + limiter con release adattivo, opzione **Non schiacciare**, indicatore del limiter; oppure uscita **senza limiter** (volume esatto in WAV 32 bit float).
- **Restauro vinile:** de-click (con contatore dei clic), decrackle, anti-rumble e de-hiss; ascolto C del rumore tolto.
- **Dividi:** divide la registrazione di una facciata in brani, con la forma d'onda per sistemare i tagli.
- **De-esser** nella scheda EQ e **Ambienza** (riverbero leggero facoltativo).
- **Preset** salvabili e regolazioni divise in schede.
- **Collegamento con VinylRecord:** il pulsante «Apri in AudioOptimizer» di VinylRecord apre qui la registrazione già caricata.
- **Ascolto A/B** di un estratto di 30 secondi (parte dal punto più forte), anche allo stesso volume.
- **Interruttori** per accendere e spegnere ogni sezione.
- **Controlli sul file:** avvisa se è già distorto, già schiacciato o uguale al riferimento.
- **Serie:** elabora una cartella intera con le stesse impostazioni.
- **Tutti i formati** in entrata e in uscita (WAV, AIFF, FLAC, MP3, M4A, OGG, OPUS), con i tag dell'originale.
- **Aggiorna:** il pulsante in alto a destra scarica e installa le versioni nuove (pochi KB).
- **Informazioni e Impostazioni:** tema, cartelle e regolazioni ricordate, controllo degli aggiornamenti, **guida PDF** apribile dal programma.
- Tema chiaro o scuro automatico.

## Novità della 2.0

- **Aggiorna funziona sempre, anche sul Mac:** gli aggiornamenti si installano nella cartella del tuo utente (Mac: Libreria › Application Support › AudioOptimizer; Windows: AppData\Local\AudioLab\AudioOptimizer), dove si può sempre scrivere. Non serve più che la cartella del programma sia scrivibile, e sul Mac non dà più errore quando l'app gira «in quarantena».
- **Quarantena del Mac:** se macOS fa girare l'app da una copia temporanea (App Translocation), all'avvio il programma lo dice e offre il pulsante **Togli la quarantena e riavvia**, senza usare il Terminale.
- **Base 3:** all'avvio si usa sempre la versione più nuova tra quella installata con il pacchetto e quella scaricata con Aggiorna.
- **Release ufficiali:** ogni versione esce direttamente come release ufficiale, con tutti i file; la pagina «Versione di sviluppo» non viene più aggiornata.
- Dalla 1.9.1: «_ottimizzato» nel nome dei file è facoltativo, e in Impostazioni c'è «Togli _ottimizzato dai file già salvati» (con anteprima e annulla).

## Novità della 1.9

- **Bilancia sinistra e destra** nella scheda Stereo: misura il volume di ciascun canale (come i LUFS, senza i silenzi) e corregge con un guadagno fisso, metà su un canale e metà sull'altro, così il volume generale non cambia. Le differenze minime (sotto 0,2 dB) si lasciano stare; quelle oltre 6 dB, di solito volute nel mix, non si toccano.
- **Installatori:** `AudioOptimizer_Setup.exe` per Windows (senza password di amministratore, collegamenti nel menu Start e sul desktop, disinstallazione da Impostazioni → App) e immagine disco `.dmg` per Mac. Gli zip restano disponibili.

## Novità dalla 1.0 alla 1.8.1

- **1.1** finestra Informazioni e Impostazioni (tema, riapri riferimento, ricorda regolazioni e cartelle, controllo aggiornamenti)
- **1.2** guida PDF in italiano con le immagini delle finestre, apribile da Informazioni
- **1.3** restauro vinile: de-click, ascolto C «Rumore tolto», contatore dei clic; barra di avanzamento del salvataggio
- **1.4** anti-rumble (passa-alto a 22 Hz) e decrackle; EQ separato sui lati
- **1.5** de-hiss; preset salvabili
- **1.6** Ambienza (riverbero leggero); regolazioni divise in schede; chiede se salvare il brano alla chiusura
- **1.7** scheda **Dividi** (facciata divisa in brani); messaggio chiaro per App Translocation su Mac
- **1.8** de-esser nella scheda EQ, ascolto C «Tolto»
- **1.8.1** apre il file passato all'avvio (da VinylRecord «Apri in AudioOptimizer»)

## Licenza

GPL-3.0. Il programma include FFmpeg (licenza LGPL/GPL, https://ffmpeg.org).
