"""Crea la guida PDF di AudioOptimizer (in italiano) con ReportLab.

Uso (dalla cartella del progetto):
    QT_QPA_PLATFORM=offscreen python strumenti/guida/immagini.py /tmp/guida_img
    python strumenti/guida/crea_guida.py /tmp/guida_img src/Guida_AudioOptimizer.pdf
"""

import io
import os
import re
import sys

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

QUI = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(QUI, "..", "..", "src")
sys.path.insert(0, SRC)

IMMAGINI = sys.argv[1] if len(sys.argv) > 1 else "/tmp/guida_img"
USCITA = sys.argv[2] if len(sys.argv) > 2 else os.path.join(SRC, "Guida_AudioOptimizer.pdf")

with open(os.path.join(SRC, "main.py"), encoding="utf-8") as f:
    VERSIONE = re.search(r'^VERSIONE = "([^"]+)"', f.read(), re.M).group(1)

# --- caratteri ---
FONT = "/usr/share/fonts/truetype/google-fonts/ofl/firasans/"
for nome, file in (("Fira", "FiraSans-Regular.ttf"), ("Fira-B", "FiraSans-SemiBold.ttf"),
                   ("Fira-I", "FiraSans-Italic.ttf"), ("Fira-Bl", "FiraSans-Bold.ttf")):
    pdfmetrics.registerFont(TTFont(nome, os.path.join(FONT, file)))
pdfmetrics.registerFontFamily("Fira", normal="Fira", bold="Fira-B", italic="Fira-I", boldItalic="Fira-B")

AZZURRO = colors.HexColor("#1a8cff")
ROSSO = colors.HexColor("#d9293a")
GRIGIO = colors.HexColor("#5b6570")
CHIARO = colors.HexColor("#eef3f9")

st = {
    "titolo": ParagraphStyle("titolo", fontName="Fira-Bl", fontSize=30, leading=36, alignment=TA_CENTER),
    "sotto": ParagraphStyle("sotto", fontName="Fira", fontSize=13, leading=18, alignment=TA_CENTER,
                            textColor=GRIGIO),
    "h1": ParagraphStyle("h1", fontName="Fira-Bl", fontSize=19, leading=24, spaceBefore=4, spaceAfter=8,
                         textColor=AZZURRO),
    "h2": ParagraphStyle("h2", fontName="Fira-B", fontSize=13, leading=17, spaceBefore=10, spaceAfter=4),
    "p": ParagraphStyle("p", fontName="Fira", fontSize=10.5, leading=15, spaceAfter=5),
    "pu": ParagraphStyle("pu", fontName="Fira", fontSize=10.5, leading=15, leftIndent=14, bulletIndent=3,
                         spaceAfter=3),
    "nota": ParagraphStyle("nota", fontName="Fira", fontSize=10, leading=14, textColor=colors.black,
                           backColor=CHIARO, borderPadding=(7, 9, 7, 9), spaceBefore=6, spaceAfter=10),
    "didascalia": ParagraphStyle("didascalia", fontName="Fira-I", fontSize=9, leading=12,
                                 textColor=GRIGIO, alignment=TA_CENTER, spaceAfter=10),
    "cella": ParagraphStyle("cella", fontName="Fira", fontSize=9.5, leading=13),
    "cella_b": ParagraphStyle("cella_b", fontName="Fira-B", fontSize=9.5, leading=13),
}

LARGH = A4[0] - 36 * mm


def P(t, s="p"):
    return Paragraph(t, st[s])


def punti(*voci):
    return [Paragraph(v, st["pu"], bulletText="•") for v in voci]


def nota(t):
    return Paragraph(t, st["nota"])


def immagine(nome, larghezza=LARGH, didascalia=None, ritaglio=None, semplice=False):
    p = os.path.join(IMMAGINI, nome)
    im = PILImage.open(p).convert("RGB")
    if ritaglio:
        im = im.crop(ritaglio)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=86, optimize=True)
    buf.seek(0)
    h = larghezza * im.height / im.width
    el = [Image(buf, width=larghezza, height=h)]
    if semplice:  # dentro una tabella: solo l'immagine
        return el[0]
    if didascalia:
        el.append(Paragraph(didascalia, st["didascalia"]))
    return KeepTogether(el)


def tabella(righe, colonne):
    dati = [[Paragraph(c, st["cella_b" if i == 0 else "cella"]) for c in r] for i, r in enumerate(righe)]
    t = Table(dati, colWidths=colonne)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), CHIARO),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d6dde6")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def piede(canvas, doc):
    canvas.saveState()
    canvas.setFont("Fira", 8.5)
    canvas.setFillColor(GRIGIO)
    canvas.drawString(18 * mm, 10 * mm, "AudioLab · AudioOptimizer %s · Guida" % VERSIONE)
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, "pagina %d" % doc.page)
    canvas.restoreState()


def copertina(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(CHIARO)
    canvas.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
    canvas.restoreState()


def contenuto():
    s = []
    # --- copertina ---
    s.append(Spacer(1, 50 * mm))
    icona = os.path.join(SRC, "icona_256.png")
    if os.path.isfile(icona):
        s.append(Image(icona, width=42 * mm, height=42 * mm))
    s.append(Spacer(1, 10 * mm))
    s.append(P("AudioOptimizer", "titolo"))
    s.append(P("AudioLab · Guida all'uso · versione %s" % VERSIONE, "sotto"))
    s.append(Spacer(1, 14 * mm))
    s.append(P("Il suono del tuo brano preferito, sui file che suonano piatti: restauro dei vinili, "
               "equalizzazione, ampiezza stereo, calore, ambienza e volume, con un limiter trasparente. "
               "Tutto sul tuo computer, senza internet.", "sotto"))
    s.append(PageBreak())

    # --- indice ---
    s.append(P("In questa guida", "h1"))
    for v in ["1. Cosa fa AudioOptimizer", "2. Installazione e aggiornamenti", "3. La finestra",
              "4. Scheda Riferimento", "5. Scheda Elabora", "6. Ascolto A/B e salvataggio",
              "7. Scheda Serie", "8. Scheda Dividi", "9. Informazioni e Impostazioni",
              "10. Consigli pratici", "11. Problemi e soluzioni", "12. Licenza e crediti"]:
        s.append(P(v))
    s.append(Spacer(1, 6 * mm))

    # --- 1 ---
    s.append(P("1. Cosa fa AudioOptimizer", "h1"))
    s.append(P("Scegli un brano che suona come vuoi tu: il <b>riferimento</b>. AudioOptimizer lo analizza "
               "e salva le sue caratteristiche in un <b>profilo</b>. Poi apri un file che suona piatto e il "
               "programma lo avvicina al riferimento:"))
    s += punti("<b>Restauro vinile</b> (facoltativo): toglie i clic della puntina, il crepitio, il fruscio "
               "e il rombo del giradischi dalle registrazioni da disco.",
               "<b>Equalizzazione</b>: la curva di frequenza (bassi, medi, alti) si avvicina a quella del "
               "riferimento.",
               "<b>De-esser</b> (facoltativo): abbassa le «s» troppo forti della voce.",
               "<b>Ampiezza stereo</b>: i lati si allargano o si stringono come nel riferimento, banda per banda; "
               "il centro non viene toccato.",
               "<b>Calore</b>: una saturazione leggera da nastro o da valvola, a tua scelta.",
               "<b>Ambienza</b> (facoltativa): un riverbero leggero per i file troppo secchi.",
               "<b>Volume e limiter</b>: il file arriva allo stesso volume (LUFS) del riferimento, o a quello "
               "che scegli tu, senza distorcere.")
    s.append(P("Puoi ascoltare il prima e il dopo (A/B) prima di salvare, elaborare una cartella intera "
               "con le stesse impostazioni e dividere la registrazione di un lato di disco in brani."))
    s.append(nota("<b>Da sapere:</b> il programma migliora il suono di un mix, non lo può rifare. Un file "
                  "registrato male, già distorto o già schiacciato resta tale: AudioOptimizer te lo segnala."))
    s.append(PageBreak())

    # --- 2 ---
    s.append(P("2. Installazione e aggiornamenti", "h1"))
    s.append(P("Scarica il file per il tuo sistema dalla pagina delle release su GitHub:"))
    s.append(P("<font color='#1a8cff'>github.com/paolopapinutto-rgb/AudioLab-AudioOptimizer/releases</font>"))
    s.append(tabella([
        ["Sistema", "File da scaricare", "Requisiti"],
        ["Windows", "AudioOptimizer_Setup.exe (installatore) o _Windows.zip", "Windows 10 o 11, 64 bit"],
        ["Mac Intel", "AudioOptimizer_Mac_Intel.dmg o .zip", "macOS 11 o più recente"],
        ["Mac con chip M", "AudioOptimizer_Mac_AppleSilicon.dmg o .zip", "macOS 12.3 o più recente"],
    ], [28 * mm, 86 * mm, LARGH - 114 * mm]))
    s.append(P("Che Mac ho?", "h2"))
    s.append(P("Menu Apple → Informazioni su questo Mac: «Chip Apple M…» vuol dire Apple Silicon, "
               "«Processore Intel…» vuol dire Intel."))
    s.append(P("Windows", "h2"))
    s += punti("Avvia <b>AudioOptimizer_Setup.exe</b> e segui i passi: crea il collegamento nel menu "
               "Start (e, se vuoi, sul desktop) e non chiede la password di amministratore, perché "
               "installa nella cartella del tuo utente (così anche il pulsante Aggiorna può lavorare).",
               "Se Windows mostra «PC protetto», scegli <i>Ulteriori informazioni → Esegui comunque</i>: "
               "il programma non è firmato.",
               "Per toglierlo: Impostazioni → App → AudioLab AudioOptimizer → Disinstalla. I tuoi file "
               "audio e i preset restano.",
               "In alternativa: estrai lo zip dove vuoi e avvia <b>AudioOptimizer.exe</b>.")
    s.append(P("Mac", "h2"))
    s += punti("Apri il file <b>.dmg</b> e trascina la cartella AudioOptimizer su <b>Applicazioni</b> "
               "(oppure estrai lo zip e <b>sposta col Finder</b> la cartella dove vuoi tenerla) "
               "<b>prima</b> del primo avvio.",
               "La prima volta: tasto destro su AudioOptimizer.app → <i>Apri</i> → <i>Apri</i>.",
               "Se macOS dice che l'app «è danneggiata»: apri il Terminale, scrivi "
               "<font name='Fira-B'>xattr -dr com.apple.quarantine</font> seguito da uno spazio, trascina "
               "nella finestra la cartella AudioOptimizer e premi Invio.",
               "Se all'avvio il programma dice che gira «in quarantena» (macOS lo fa partire da una "
               "copia temporanea), premi <b>Togli la quarantena e riavvia</b>: fa la stessa cosa del "
               "comando qui sopra, senza Terminale.")
    s.append(P("Aggiornare", "h2"))
    s.append(P("Il programma è diviso in due parti: la <b>base</b> (il programma vero e proprio con Python, "
               "Qt e FFmpeg, circa 100 MB) e l'<b>app</b> (il codice, pochi KB, nella cartella <i>app</i>). "
               "Gli aggiornamenti normali cambiano solo l'app:"))
    s += punti("Premi <b>Aggiorna</b> in alto a destra: il programma controlla l'ultima release, scarica "
               "e installa la versione nuova, poi ti propone di riavviare.",
               "La versione nuova va nella cartella del tuo utente, dove si può sempre scrivere: sul Mac "
               "<i>Libreria › Application Support › AudioOptimizer</i>, su Windows "
               "<i>AppData\\Local\\AudioLab\\AudioOptimizer</i>. All'avvio si usa la versione più nuova "
               "tra questa e quella installata con il pacchetto.",
               "In alternativa scarica <b>AudioOptimizer_App.zip</b> ed estrailo in quella cartella "
               "(o nella cartella AudioOptimizer), sostituendo la cartella <i>app</i>.",
               "Se un aggiornamento richiede una base più nuova, il programma te lo dice e ti indica il "
               "pacchetto completo da scaricare.")
    s.append(PageBreak())

    # --- 3 ---
    s.append(P("3. La finestra", "h1"))
    s.append(P("In alto a destra trovi la <b>versione</b> dell'app e della base, il pulsante <b>Aggiorna</b> e "
               "il pulsante <b>Informazioni</b> (guida, crediti e impostazioni). Sotto ci sono quattro schede:"))
    s += punti("<b>Riferimento</b>: analizzi il brano che suona bene e salvi il profilo.",
               "<b>Elabora</b>: apri il file da migliorare, regoli, ascolti e salvi.",
               "<b>Serie</b>: elabori una cartella intera con le stesse impostazioni.",
               "<b>Dividi</b>: dividi la registrazione di un lato di disco in un file per brano.")
    s.append(P("Il tema chiaro o scuro segue quello del sistema; puoi sceglierlo anche nelle Impostazioni. "
               "Passando il mouse sui grafici vedi i valori in ogni punto."))

    # --- 4 ---
    s.append(PageBreak())
    s.append(P("4. Scheda Riferimento", "h1"))
    s.append(immagine("riferimento.png", didascalia="La scheda Riferimento dopo l'analisi di un brano."))
    s += punti("<b>Analizza riferimento…</b>: scegli il brano che suona bene. L'analisi richiede pochi secondi.",
               "<b>Salva profilo…</b>: salva le misure in un file <i>.profilo.json</i>, da riaprire quando vuoi "
               "con <b>Apri profilo…</b> senza rianalizzare il brano.",
               "Il <b>grafico</b> mostra la curva del centro (Mid, azzurro) e dei lati (Side, arancione).",
               "<b>Misure</b>: loudness in LUFS, picchi veri (true peak), crest factor (quanto il brano è "
               "dinamico) e correlazione tra sinistro e destro (1 = mono).",
               "<b>Larghezza stereo</b>: quanto sono larghi i lati rispetto al centro in 8 bande di frequenza.")
    s.append(nota("EQ e stereo si confrontano sulle <b>parti forti</b> del brano (drop, ritornelli): intro e "
                  "break non spostano la correzione. Sotto le misure leggi quanta parte del brano conta. "
                  "I profili salvati con versioni prima della 0.13 vanno rianalizzati per avere questo "
                  "vantaggio."))
    s.append(PageBreak())

    # --- 5 ---
    s.append(P("5. Scheda Elabora", "h1"))
    s.append(immagine("elabora.png", didascalia="La scheda Elabora: grafici a sinistra, regolazioni a destra, "
                                                "ascolto e salvataggio in basso."))
    s.append(P("Premi <b>Apri file da trattare…</b>. Sotto il nome compaiono formato, durata e LUFS, ed "
               "eventuali <b>avvisi</b> in arancione: file già distorto (clipping), già forte e schiacciato, "
               "oppure uguale al riferimento."))
    s.append(P("I grafici", "h2"))
    s += punti("<b>Curva di frequenza</b>: riferimento (azzurro), originale (grigio tratteggiato) e "
               "risultato (arancione).",
               "<b>Correzione EQ applicata</b>: verde dove il programma alza, rosso dove abbassa.")
    s.append(P("Le regolazioni sono divise in <b>schede</b>: Vinile, EQ, Stereo, Calore, Ambienza e "
               "Volume. Ognuna ha un <b>interruttore</b>: spento, quella parte non viene applicata e i suoi "
               "cursori tengono il valore. Le sezioni lavorano nell'ordine delle schede, da sinistra a "
               "destra."))
    s.append(P("Preset", "h2"))
    s += punti("In cima alle regolazioni, sempre visibile. <b>Salva…</b> chiede un nome (per esempio "
               "«Vinile anni 70» o «Club») e salva tutte le regolazioni, formato d'uscita compreso.",
               "Scegli un nome dal menu e le regolazioni si impostano subito, anche per la scheda Serie.",
               "Il pulsante con la crocetta (<b>×</b>) elimina il preset scelto (chiede conferma). "
               "Ogni preset è un piccolo file nella "
               "cartella dei dati del programma: si può copiare su un altro computer.")
    s.append(PageBreak())
    s.append(P("Restauro vinile", "h2"))
    riga = Table([[immagine("restauro.png", 72 * mm, semplice=True),
                   [P("Per le registrazioni da disco. L'interruttore è <b>spento</b> di default: accendilo solo "
                      "per i vinili (o i 78 giri), sugli altri file non serve."),
                    *punti("<b>Declick</b>: trova i clic della puntina e ricostruisce i pochi campioni rovinati "
                           "partendo dal suono prima e dopo. <i>Bassa</i> toglie solo i clic evidenti, "
                           "<i>Media</i> va bene per la maggior parte dei dischi, <i>Alta</i> anche i clic "
                           "piccoli dei dischi molto rovinati.",
                           "<b>Decrackle</b>: il cursore toglie il crepitio fitto e leggero che resta sotto i "
                           "clic. A zero è spento. Si sente soprattutto nei passaggi quieti e tra un brano e "
                           "l'altro; sotto la musica forte resta in parte, perché lì è coperto.",
                           "<b>De-hiss</b>: il cursore riduce il fruscio di fondo costante (dischi, cassette), "
                           "soprattutto sopra i 2 kHz e nei passaggi quieti. A zero è spento; il programma "
                           "misura da solo il fruscio del brano.",
                           "<b>Togli il rombo</b>: un filtro sotto i 22 Hz contro il rumore del motore e il "
                           "«pompaggio» dei dischi ondulati. I bassi della musica non cambiano.",
                           "Gli attacchi veri (batteria, piatti) vengono riconosciuti e lasciati stare.",
                           "Sotto leggi quanti clic sono stati riparati nell'estratto; dopo il salvataggio, "
                           "il totale sul brano intero.")]]],
                 colWidths=[76 * mm, LARGH - 76 * mm])
    riga.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    s.append(riga)
    s.append(nota("<b>Per controllare</b>: nell'ascolto scegli <b>C Tolto</b>. Senti solo quello che il "
                  "restauro ha tolto: devono essere clic, crepitio e fruscio, non musica. Se senti pezzi di "
                  "batteria o di piatti, abbassa la sensibilità, il decrackle o il de-hiss."))
    s.append(P("Equalizzazione", "h2"))
    s += punti("<b>Quanto applicare</b>: da 0 a 100%. Si parte dal 70%.",
               "<b>Dettaglio</b>: <i>Morbido</i> (correzione ampia, 1 ottava), <i>Medio</i>, <i>Preciso</i> "
               "(segue più da vicino il riferimento).",
               "Protezioni automatiche: massimo ±12 dB, niente spinta dove il file non ha contenuto (per "
               "esempio un MP3 tagliato in alto), sub-bassi sotto i 30 Hz lasciati stare.")
    s.append(P("De-esser", "h2"))
    s += punti("Nella scheda <b>EQ</b>, spento di default: abbassa le sibilanti della voce («s», «z», "
               "«c» dolci) solo quando sono troppo forti e solo per quell'istante.",
               "<b>Riduzione massima</b>: da 2 a 10 dB (si parte da 6). <b>Frequenza</b>: <i>Auto</i> trova "
               "da solo dove sibila la voce; <i>5 kHz</i> per voci maschili, <i>9 kHz</i> per voci femminili "
               "e sibilanti taglienti.",
               "Lavora al centro, dove sta la voce, e lascia stare i colpi brevi (charleston, piatti). "
               "Con <b>C Tolto</b> devono sentirsi solo le «sss».")
    s.append(PageBreak())
    s.append(P("Ampiezza stereo", "h2"))
    riga = Table([[immagine("stereo.png", 72 * mm, semplice=True),
                   [P("Avvicina la larghezza dei lati a quella del riferimento; il centro non cambia, quindi "
                      "in mono il brano suona uguale."),
                    *punti("<b>Precisione</b>: <i>Bande</i> (8 bande larghe, prudente), <i>Fine</i> "
                           "(curva dei lati a mezza ottava) oppure <i>EQ lati</i>: un equalizzatore tutto "
                           "per i lati, che porta il loro spettro su quello del riferimento con il dettaglio "
                           "scelto per l'EQ e tiene conto di quello che l'EQ ha già corretto.",
                           "<b>Bilancia sinistra e destra</b> (in cima alla scheda, spenta di default): misura i due "
                           "canali e, se uno è più forte (capita con i vinili), li porta allo stesso livello "
                           "con un guadagno fisso; sotto 0,2 dB o sopra 6 dB non tocca niente.",
                           "<b>Bassi in mono</b>: toglie i lati sotto i 120 Hz; bassi più compatti, utile "
                           "per club e vinile.",
                           "Le <b>barre</b> mostrano originale (grigio), risultato (azzurro) e riferimento "
                           "(tacca arancione).",
                           "Un file mono non si può allargare: il programma lo dice.")]]],
                 colWidths=[76 * mm, LARGH - 76 * mm])
    riga.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    s.append(riga)
    s.append(P("Calore", "h2"))
    s += punti("<b>Quantità</b>: dal 10 al 30% di solito basta. Si parte dal 20% quando lo accendi.",
               "<b>Carattere</b>: <i>Nastro</i> (armoniche dispari, alti più morbidi) o <i>Valvola</i> "
               "(armoniche pari, suono più pieno).")
    s.append(P("Ambienza", "h2"))
    riga = Table([[immagine("ambienza.png", 72 * mm, semplice=True),
                   [P("Un riverbero leggero per i file troppo secchi, che accanto al riferimento suonano "
                      "«chiusi in una scatola». L'interruttore è <b>spento</b> di default."),
                    *punti("<b>Quantità</b>: dal 15 al 35% di solito basta. Si parte dal 25%.",
                           "<b>Ambiente</b>: <i>Stanza</i> (coda corta, circa mezzo secondo), <i>Sala</i> "
                           "(coda lunga e morbida) o <i>Piatto</i> (denso e brillante, da studio).",
                           "Sotto i 250 Hz non c'è coda: bassi e cassa restano puliti. Sui lati il riverbero è "
                           "il doppio che al centro, così la voce resta definita.",
                           "Lavora prima del volume: il limiter tiene conto anche della coda.")]]],
                 colWidths=[76 * mm, LARGH - 76 * mm])
    riga.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    s.append(riga)
    s.append(PageBreak())
    s.append(P("Volume e limiter", "h2"))
    riga = Table([[immagine("volume.png", 72 * mm, semplice=True),
                   [*punti("<b>Volume d'uscita</b>: <i>Riferimento</i> (stesso LUFS), <i>Scelto</i> (scrivi tu "
                           "il valore) o <i>Invariato</i>.",
                           "<b>Tetto picchi</b>: il massimo dei picchi veri dopo il limiter; −1 dBTP va bene "
                           "quasi sempre.",
                           "<b>Non schiacciare</b>: se il limiter dovesse lavorare più di 3 dB nei punti forti, "
                           "il volume finale viene abbassato quanto basta.",
                           "L'<b>indicatore</b> sotto dice quanto lavora il limiter sull'estratto: verde "
                           "trasparente, arancione si sente un po', rosso schiaccia.",
                           "Interruttore spento: <b>niente limiter</b>. In WAV 32 bit float il volume è "
                           "esatto anche oltre 0 dB; negli altri formati viene abbassato per non distorcere.")]]],
                 colWidths=[76 * mm, LARGH - 76 * mm])
    riga.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    s.append(riga)
    s.append(PageBreak())

    # --- 6 ---
    s.append(P("6. Ascolto A/B e salvataggio", "h1"))
    s += punti("<b>Ascolta</b> riproduce in loop un estratto di 30 secondi. All'apertura parte dai 30 "
               "secondi più forti (di solito il drop); il pulsante <b>Più forte</b> ti ci riporta se sposti "
               "il cursore.",
               "<b>A Originale</b> / <b>B Risultato</b>: passi dall'uno all'altro senza interruzioni. B si "
               "ricalcola da solo ogni volta che cambi una regolazione («B Preparo…» per un attimo).",
               "<b>C Tolto</b> (con il restauro vinile o il de-esser accesi): senti soltanto quello che il "
               "restauro ha tolto, per controllare che non abbia preso anche musica.",
               "<b>Stesso volume</b>: confronta A e B allo stesso livello, per giudicare solo il suono e non "
               "il volume.",
               "<b>Formato del file</b> e <b>Elabora e salva…</b>: il programma elabora il brano intero e lo "
               "salva con il nome <i>…_ottimizzato</i>. I tag dell'originale (titolo, artista…) vengono "
               "copiati. Mentre lavora, al posto del pulsante una barra mostra la fase in corso e la "
               "percentuale. Alla fine, nella barra in basso leggi LUFS, picchi, quanto ha lavorato il "
               "limiter ed eventualmente i clic riparati.")
    s.append(tabella([
        ["Formati", "In entrata", "In uscita"],
        ["WAV, AIFF, FLAC", "sì", "16 o 24 bit (WAV anche 32 bit float)"],
        ["MP3, M4A (AAC)", "sì", "MP3 320 kbps, M4A 256 kbps"],
        ["OGG, OPUS", "sì", "OGG qualità 8, OPUS 192 kbps"],
        ["Altri (WMA, ALAC, CAF…)", "sì", "—"],
    ], [52 * mm, 28 * mm, LARGH - 80 * mm]))

    # --- 7 ---
    s.append(PageBreak())
    s.append(P("7. Scheda Serie", "h1"))
    s.append(immagine("serie.png", didascalia="Una cartella elaborata in serie."))
    s += punti("<b>Scegli cartella…</b>: tutti i file audio della cartella (non delle sottocartelle).",
               "<b>Cartella di uscita</b>: di solito la sottocartella <i>AudioOptimizer</i>; i file non "
               "vengono mai sovrascritti.",
               "<b>Formato</b>: «Come l'originale» o uno a scelta.",
               "Si usano il riferimento e le regolazioni della scheda <b>Elabora</b>: il riepilogo in basso "
               "le elenca, restauro vinile compreso. <b>Ferma</b> interrompe dopo il file in corso.",
               "Durante il lavoro il file in corso mostra la percentuale e la fase; la barra in basso "
               "avanza anche dentro ogni file.",
               "Gli avvisi (file già distorto, schiacciato…) compaiono con un triangolo di avviso nella colonna Risultato, senza "
               "fermare la serie.")
    s.append(PageBreak())

    # --- 8 ---
    s.append(P("8. Scheda Dividi", "h1"))
    s.append(immagine("dividi.png", didascalia="Un lato di disco diviso in cinque brani."))
    s.append(P("Per le registrazioni di un lato intero di un disco (o di una cassetta): diventano un file "
               "per brano. È una scheda a parte, le altre non cambiano."))
    s += punti("<b>Apri facciata…</b>: il programma trova da solo le pause tra i brani, il silenzio "
               "iniziale e il solco finale. La soglia del silenzio la calcola sul disco stesso, così "
               "fruscio, crepitio e rombo non lo ingannano.",
               "<b>Pausa minima</b> (1,5 s): quanto deve durare il silenzio tra due brani. Alzala se un "
               "brano con uno stacco viene tagliato in due; abbassala se due brani non vengono separati.",
               "<b>Brani</b>: «Auto», oppure il numero di brani del lato se lo sai: il programma sceglie "
               "le pause migliori. Dopo un cambio premi <b>Trova le pause</b>.",
               "Sulla forma d'onda i brani sono numerati; i <b>tagli</b> sono arancio, l'<b>inizio</b> e la "
               "<b>fine</b> verdi. Trascinali per spostarli.",
               "Un clic in un punto e <b>+ Aggiungi taglio</b> divide un brano; scelto un taglio, "
               "<b>- Togli taglio</b> unisce i due brani. <b>Ascolta il taglio</b> fa sentire 3 "
               "secondi prima e 3 dopo.",
               "Nella tabella, doppio clic sul titolo per scriverlo. A destra artista e album: finiscono "
               "nei tag di ogni file, con titolo e numero di brano.",
               "<b>Salva i brani…</b>: scegli la cartella; i file si chiamano «01 - Titolo.flac». Ogni brano "
               "ha una dissolvenza brevissima ai bordi, così sui tagli non ci sono «tic».")
    s.append(nota("<b>Applica le regolazioni</b> (accesa di default): prima di dividere, il lato intero passa "
                  "dalle regolazioni della scheda Elabora (restauro vinile, EQ, stereo, calore, ambienza, "
                  "volume). Il restauro lavora su tutto il disco e il volume resta <b>uguale per tutti i "
                  "brani</b>: i pezzi lenti non vengono alzati come quelli forti. Spenta, i brani sono "
                  "identici all'originale."))
    s.append(PageBreak())

    # --- 9 ---
    s.append(P("9. Informazioni e Impostazioni", "h1"))
    riga = Table([[immagine("informazioni.png", LARGH / 2 - 3 * mm, semplice=True),
                   immagine("impostazioni.png", LARGH / 2 - 3 * mm, semplice=True)]],
                 colWidths=[LARGH / 2, LARGH / 2])
    riga.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    s.append(riga)
    s.append(P("Il pulsante <b>Informazioni</b> apre una finestra con due schede. In <b>Informazioni</b> "
               "trovi versione, licenza, le librerie usate e il pulsante per aprire questa guida. In "
               "<b>Impostazioni</b>:"))
    s += punti("<b>Tema</b>: automatico, chiaro o scuro.",
               "<b>Riapri l'ultimo riferimento usato</b> all'avvio.",
               "<b>Ricorda le regolazioni</b>: il programma riparte con gli ultimi valori usati. "
               "<b>Ripristina le regolazioni predefinite</b> torna ai valori di fabbrica.",
               "<b>Ricorda le ultime cartelle usate</b> per aprire e salvare.",
               "<b>Controlla gli aggiornamenti all'avvio</b> (spento di default: senza la spunta il programma "
               "va su internet solo quando premi Aggiorna).",
               "<b>Chiedi di salvare il brano se non è stato salvato</b> (acceso di default): chiudendo il "
               "programma, o riavviandolo dopo un aggiornamento, se il brano aperto non è stato salvato con "
               "le regolazioni attuali puoi scegliere <i>Salva…</i>, <i>Non salvare</i> o <i>Annulla</i>.",
               "<b>Aggiungi «_ottimizzato» al nome dei file salvati</b> (acceso di default): spento, i file "
               "salvati (anche dalla Serie) tengono il nome dell'originale, ma mai sopra l'originale stesso.",
               "<b>Togli «_ottimizzato» dai file già salvati…</b>: scegli una cartella (anche con le "
               "sottocartelle), controlli l'anteprima «nome attuale → nome nuovo» e premi Rinomina. Cambia "
               "solo il nome; se il nome nuovo è già preso quel file viene saltato. Si può annullare.")
    s.append(PageBreak())

    # --- 10 ---
    s.append(P("10. Consigli pratici", "h1"))
    s.append(P("Il riferimento giusto", "h2"))
    s += punti("Scegli un brano dello stesso genere e con un arrangiamento simile al file da trattare.",
               "Meglio un file non compresso (WAV, AIFF, FLAC) o un MP3 a 320 kbps.",
               "Puoi tenere un profilo per ogni genere: house, tech, commerciale…")
    s.append(P("Valori di partenza", "h2"))
    s.append(tabella([
        ["Regolazione", "Partenza", "Note"],
        ["Equalizzazione", "60–70%, Medio", "Morbido se il file è già vicino al riferimento"],
        ["Ampiezza stereo", "40–60%, Bande", "Bassi in mono per club e vinile"],
        ["Calore", "spento o 10–30%", "Valvola per voci e bassi più pieni"],
        ["Volume", "Riferimento", "Non schiacciare acceso"],
        ["Tetto picchi", "−1.0 dBTP", "−0.3 solo se il file non verrà convertito in MP3/AAC"],
    ], [38 * mm, 40 * mm, LARGH - 78 * mm]))
    s.append(P("Dischi in vinile", "h2"))
    s += punti("Accendi <b>Restauro vinile</b> con Declick <i>Media</i> e ascolta <b>C Tolto</b>.",
               "Se restano clic in B passa ad <i>Alta</i>; se in C senti musica scendi a <i>Bassa</i>.",
               "Decrackle dal 20 al 40% per i dischi con crepitio; lascialo a zero sui dischi puliti.",
               "De-hiss dal 20 al 40% se si sente il fruscio nei passaggi quieti; più su il suono può "
               "perdere un po' di aria.",
               "Salva le regolazioni che funzionano come <b>preset</b> (per esempio «Vinile»), così le "
               "ritrovi con un clic.",
               "<b>Togli il rombo</b> quasi sempre: non toglie niente di musicale e lascia più margine al "
               "limiter.",
               "Per il club, con i vinili accendi anche <b>Bassi in mono</b>.")
    s.append(P("Quale volume", "h2"))
    s.append(tabella([
        ["Uso", "LUFS indicativi"],
        ["Club, DJ set", "da −9 a −7"],
        ["Streaming (Spotify, YouTube…)", "circa −14 (le piattaforme abbassano i brani più forti)"],
        ["Radio, podcast", "da −16 a −14"],
    ], [70 * mm, LARGH - 70 * mm]))
    s.append(nota("Ascolta sempre A/B con <b>Stesso volume</b> acceso: un brano più forte sembra sempre "
                  "«migliore». Se l'indicatore del limiter è arancione o rosso e il suono perde limpidezza, "
                  "abbassa il volume d'uscita di 1–2 LUFS."))

    # --- 11 ---
    s.append(P("11. Problemi e soluzioni", "h1"))
    s.append(tabella([
        ["Problema", "Cosa fare"],
        ["Mac: «l'app è danneggiata»", "Comando xattr nel Terminale (capitolo 2)."],
        ["Mac: «gira in quarantena»", "Premi Togli la quarantena e riavvia (capitolo 2)."],
        ["In alto compare «copia interna»", "La cartella app non viene trovata: su Mac sposta la cartella "
                                            "AudioOptimizer col Finder e riavvia; su Windows controlla che "
                                            "app sia accanto all'exe."],
        ["Ascolta non suona", "Controlla l'uscita audio del sistema; chiudi programmi che occupano la scheda "
                              "audio in modo esclusivo."],
        ["B perde limpidezza", "Il limiter lavora troppo: guarda l'indicatore, tieni Non schiacciare, "
                               "abbassa il volume d'uscita."],
        ["Il file è segnalato come già distorto", "Il clipping c'era già: il programma non può ripararlo."],
        ["Salvataggio lento", "I brani lunghi richiedono qualche decina di secondi: è normale."],
        ["Aggiorna non trova GitHub", "Controlla la connessione; oppure scarica AudioOptimizer_App.zip a mano."],
        ["In «C Tolto» si sente musica", "Il restauro prende anche note vere: abbassa la sensibilità "
                                                "del declick o il decrackle."],
    ], [58 * mm, LARGH - 58 * mm]))

    # --- 12 ---
    s.append(KeepTogether([P("12. Licenza e crediti", "h1"), P("AudioOptimizer è software libero con licenza <b>GPL-3.0</b>: puoi usarlo, studiarlo, "
               "modificarlo e ridistribuirlo; chi distribuisce versioni modificate deve pubblicarne anche il "
               "codice.")]))
    s.append(P("Usa: FFmpeg (LGPL/GPL), Qt per Python / PySide6 (LGPL), NumPy e SciPy (BSD), pyloudnorm "
               "(MIT), sounddevice (MIT)."))
    s.append(P("Codice e versioni: <font color='#1a8cff'>github.com/paolopapinutto-rgb/AudioLab-AudioOptimizer"
               "</font>"))
    return s


doc = SimpleDocTemplate(USCITA, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                        topMargin=16 * mm, bottomMargin=18 * mm,
                        title="AudioOptimizer - Guida", author="AudioLab",
                        subject="Guida all'uso di AudioOptimizer %s" % VERSIONE)
doc.build(contenuto(), onFirstPage=copertina, onLaterPages=piede)
print("Guida creata:", USCITA, "(%d KB)" % (os.path.getsize(USCITA) // 1024))
