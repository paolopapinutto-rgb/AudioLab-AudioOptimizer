# AudioLab - AudioOptimizer 1.0

Prima versione ufficiale. AudioOptimizer analizza un brano che suona bene (il **riferimento**) e avvicina al suo suono i file "piatti": equalizzazione, ampiezza stereo, calore e volume, con un limiter trasparente. Tutto funziona sul tuo computer, senza internet.

## Scarica

| Sistema | File |
|---|---|
| Windows 10/11 (64 bit) | **AudioOptimizer_Windows.zip** |
| Mac Intel (macOS 11 o più recente) | **AudioOptimizer_Mac_Intel.zip** |
| Mac con chip M1, M2, M3, M4… (macOS 12.3 o più recente) | **AudioOptimizer_Mac_AppleSilicon.zip** |

Per sapere che Mac hai: menu Apple → Informazioni su questo Mac. "Chip Apple M…" = Apple Silicon, "Processore Intel…" = Intel.

**Windows:** estrai lo zip dove vuoi (per esempio in Documenti) e avvia `AudioOptimizer.exe`.

**Mac:** estrai lo zip, sposta la cartella AudioOptimizer col Finder dove vuoi tenerla (per esempio in Applicazioni), poi la prima volta tasto destro su AudioOptimizer.app → Apri → Apri (l'app non è firmata da Apple). Se macOS dice che l'app "è danneggiata" (succede soprattutto sui Mac con chip M), apri il Terminale e scrivi `xattr -dr com.apple.quarantine ` seguito dalla cartella AudioOptimizer trascinata nella finestra, poi Invio.

## Cosa fa

- **Riferimento:** analizza il brano buono e salva il **profilo** (curva di frequenza, ampiezza stereo per bande, LUFS, true peak, crest factor). EQ e stereo si misurano sulle **parti forti** (drop, ritornelli), così intro e break non spostano la correzione.
- **Equalizzazione (EQ match)** a fase lineare: quanto applicare, dettaglio Morbido/Medio/Preciso, limite ±12 dB, nessuna spinta dove il file non ha contenuto (es. MP3 tagliati in alto).
- **Ampiezza stereo:** lati verso il riferimento, precisione Bande o Fine, bassi in mono; il centro non viene toccato.
- **Calore:** saturazione Nastro o Valvola, sovracampionata.
- **Volume e limiter:** LUFS del riferimento o scelto, tetto true peak, clipper morbido + limiter con release adattivo, opzione **Non schiacciare**, indicatore del limiter; oppure uscita **senza limiter** (volume esatto in WAV 32 bit float).
- **Ascolto A/B** di un estratto di 30 secondi (parte dal punto più forte), anche allo stesso volume.
- **Interruttori** per accendere e spegnere ogni sezione.
- **Controlli sul file:** avvisa se è già distorto, già schiacciato o uguale al riferimento.
- **Serie:** elabora una cartella intera con le stesse impostazioni.
- **Tutti i formati** in entrata e in uscita (WAV, AIFF, FLAC, MP3, M4A, OGG, OPUS), con i tag dell'originale.
- **Aggiorna:** il pulsante in alto a destra scarica e installa le versioni nuove (pochi KB).
- Tema chiaro o scuro automatico.

## Licenza

GPL-3.0. Il programma include FFmpeg (licenza LGPL/GPL, https://ffmpeg.org).
