# AudioLab - AudioOptimizer

Adatta il suono di file audio "piatti" a un brano di riferimento che suona bene.

Si analizza una volta il brano di riferimento e si salva un **profilo**; il profilo si applica poi a uno o più file.

## Funzioni previste

- **Analisi del riferimento** e salvataggio del profilo: curva di equalizzazione, ampiezza stereo per bande, loudness (LUFS) e picchi; EQ e stereo si confrontano sulle parti forti del brano
- **Restauro vinile**: declick che toglie i clic della puntina (sensibilità Bassa, Media o Alta), decrackle contro il crepitio, de-hiss contro il fruscio e anti-rumble contro il rombo del giradischi, con ascolto del rumore tolto
- **Preset**: salvi tutte le regolazioni con un nome (per esempio «Vinile anni '70» o «Club») e le richiami con un clic
- **Ambienza**: un riverbero leggero (stanza, sala o piatto) per i file troppo secchi, senza coda sui bassi
- **Dividi**: la registrazione di una facciata intera diventa un file per brano, con titoli e tag
- **EQ match** con curva ammorbidita e cursore "quanto applicare" (0-100%)
- **De-esser**: abbassa le «s» troppo forti della voce, solo quando servono
- **Loudness**: uscita allo stesso LUFS del riferimento, con limiter
- **Ampiezza stereo per bande** (Mid/Side), con precisione Bande, Fine o EQ lati (equalizzatore separato sui lati) e bilanciamento sinistra/destra
- **Calore**: saturazione leggera regolabile ed enfasi sui medio-bassi
- **Elaborazione in serie** di una cartella intera
- **Tutti i formati audio** in entrata e in uscita (tramite FFmpeg): WAV, AIFF, FLAC, MP3, M4A/AAC, OGG, OPUS

## Piattaforme

- Windows (exe)
- macOS (app)

Le versioni compilate vengono prodotte automaticamente con GitHub Actions.

## Tecnologie

- Python 3
- PySide6 (interfaccia)
- numpy, scipy (calcolo)
- sounddevice (ascolto A/B)
- pyloudnorm (misura LUFS secondo ITU-R BS.1770)
- FFmpeg (lettura e scrittura dei formati audio): incluso nelle versioni compilate; avviando dal codice viene usato quello di imageio-ffmpeg

## Guida

La guida in italiano è in [src/Guida_AudioOptimizer.pdf](src/Guida_AudioOptimizer.pdf) e si apre dal programma (Informazioni → Apri la guida). Si rigenera con:

```
QT_QPA_PLATFORM=offscreen python strumenti/guida/immagini.py /tmp/guida_img
python strumenti/guida/crea_guida.py /tmp/guida_img src/Guida_AudioOptimizer.pdf
```

## Base e app

Il programma compilato è diviso in due parti:

- **base** (`base/avvio.py`, numero in `BASE_VERSIONE`): l'exe con Python, Qt, librerie, FFmpeg e una copia interna del programma. Si scarica una volta sola.
- **app** (`src/`, versione in `VERSIONE`): il codice del programma, nella cartella `app` accanto all'exe. Gli aggiornamenti normali sono solo questa cartella (`AudioOptimizer_App.zip`).

Ogni app dichiara in `BASE_MINIMA` la base di cui ha bisogno: se serve una libreria nuova si aumenta `BASE_VERSIONE` nella base e `BASE_MINIMA` nell'app.

## Avvio dal codice sorgente

```
pip install -r requirements.txt
python src/main.py
```

## Stato

Versione 1.0 pubblicata; lo sviluppo continua. Si procede un passo alla volta, con una compilazione e una prova dopo ciascun passo.

- 0.1 - apertura e salvataggio in tutti i formati
- 0.2 - analisi del riferimento e profilo
- 0.3 - EQ match (fase lineare) e nuova interfaccia, tema chiaro/scuro automatico
- 0.4 - programma diviso in base (scaricata una volta) e app (aggiornamenti leggeri); icona; versione Mac
- 0.5 - volume (LUFS del riferimento o scelto) e limiter true peak
- 0.6 - base 2 (più leggera, icona, audio) e ascolto A/B di un estratto di 30 secondi
- 0.7 - ampiezza stereo per bande verso il riferimento, bassi in mono
- 0.8 - calore (saturazione nastro o valvola ed enfasi medio-bassi)
- 0.9 - elaborazione in serie di una cartella
- 0.10 - pulsante Aggiorna (scarica e installa l'app nuova)
- 0.11 - interruttori per accendere e spegnere equalizzazione, ampiezza stereo e calore
- 0.12 - limiter più trasparente (clipper morbido + release adattivo), opzione Non schiacciare, indicatore del limiter
- 0.13 - EQ e ampiezza stereo misurati sulle parti forti del brano (intro e break non spostano la correzione)
- 0.14 - controlli sul file in entrata: già distorto, già schiacciato, uguale al riferimento
- 0.15 - l'estratto di ascolto parte dai 30 secondi più forti (pulsante «Più forte»)
- 0.16 - uscita senza limiter (volume esatto in WAV 32 bit float, altrimenti picchi sotto il tetto)
- 0.17 - ampiezza stereo con precisione Bande o Fine (curva dei lati a 1/2 ottava)
- **1.0** - prima versione ufficiale (Windows, Mac Intel e Mac Apple Silicon)
- 1.1 - finestra Informazioni e Impostazioni (tema, riapri riferimento, ricorda regolazioni e cartelle, controllo aggiornamenti)
- 1.2 - guida PDF in italiano ([src/Guida_AudioOptimizer.pdf](src/Guida_AudioOptimizer.pdf)), apribile da Informazioni
- 1.3 - restauro vinile: declick, ascolto «C  Rumore tolto» e contatore dei clic riparati
- 1.3.1 - barra di avanzamento del salvataggio; tempo e «Stesso volume» nella riga dell'estratto
- 1.3.2 - nella Serie la percentuale e la fase del file in corso
- 1.4 - anti-rumble: toglie il rombo del giradischi sotto 22 Hz
- 1.4.1 - decrackle: toglie il crepitio fitto del vinile (cursore, spento di default); EQ separato sui lati (precisione «EQ lati» nell'ampiezza stereo)
- 1.4.2 - guida PDF aggiornata: restauro vinile, EQ lati, ascolto C, barre di avanzamento
- 1.5 - de-hiss (riduzione del fruscio) nel restauro vinile; preset salvabili con un nome
- 1.6 - Ambienza (riverbero leggero: stanza, sala, piatto); regolazioni divise in schede
- 1.6.1 - guida PDF aggiornata: schede, preset, de-hiss, Ambienza
- 1.6.2 - alla chiusura e al riavvio dopo un aggiornamento chiede se salvare il brano; il riavvio ricorda le regolazioni
- 1.7 - scheda Dividi: divide la registrazione di una facciata in brani (pause trovate da sole, tagli da spostare, titoli e tag, regolazioni sul lato intero); guida con il capitolo Dividi
- 1.7.1 - Mac: messaggio chiaro quando macOS avvia l'app da una copia in sola lettura (App Translocation), controllato prima di scaricare; l'avviso «già distorto» non scatta più per i pochi «piani» di un limiter
- 1.8 - de-esser nella scheda EQ (abbassa le sibilanti della voce); l'ascolto C diventa «Tolto» (restauro e de-esser)
- 1.8.1 - apre il file passato all'avvio (da VinylRecord «Apri in AudioOptimizer»)
- 1.9 - «Bilancia sinistra e destra» nella scheda Stereo: i due canali allo stesso livello
- 1.9.1 - Impostazioni: «_ottimizzato» nel nome facoltativo e «Togli _ottimizzato dai file già salvati» (anteprima, rinomina, annulla)

Versione ufficiale: [pagina delle release](https://github.com/paolopapinutto-rgb/AudioLab-AudioOptimizer/releases/latest). Versione di sviluppo (ultima compilata): [Windows](https://github.com/paolopapinutto-rgb/AudioLab-AudioOptimizer/releases/download/sviluppo/AudioOptimizer_Windows.zip) · [Mac Intel](https://github.com/paolopapinutto-rgb/AudioLab-AudioOptimizer/releases/download/sviluppo/AudioOptimizer_Mac_Intel.zip)

## Licenza

GPL-3.0 - vedi il file [LICENSE](LICENSE).
