"""AudioLab - AudioOptimizer

Scheda Riferimento: analizza un brano che suona bene e salva il profilo.
Scheda Elabora: apre un file piatto, applica l'EQ match verso il profilo e lo salva.
"""

import os
import sys

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFrame,
    QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox, QSpinBox,
    QInputDialog, QProgressBar, QPushButton, QScrollArea, QSlider, QTableWidget, QTableWidgetItem,
    QTabWidget, QVBoxLayout, QWidget,
)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aggiorna  # noqa: E402
import analisi  # noqa: E402
import ascolto  # noqa: E402
import audio_io  # noqa: E402
import calore  # noqa: E402
import catena  # noqa: E402
import controlli  # noqa: E402
import ambienza  # noqa: E402
import bilancia  # noqa: E402
import declick  # noqa: E402
import deesser  # noqa: E402
import dividi  # noqa: E402
import preset  # noqa: E402
import quarantena  # noqa: E402
import loudness  # noqa: E402
import serie  # noqa: E402
import stereo  # noqa: E402
import eq_match  # noqa: E402
import finestra_info  # noqa: E402
import impostazioni  # noqa: E402
import tema  # noqa: E402
from grafico import (BarreConfronto, BarreStereo, FormaOnda, GraficoCorrezione, GraficoCurve,  # noqa: E402
                     Interruttore)

NOME_APP = "AudioLab - AudioOptimizer"
VERSIONE = "2.0"
BASE_MINIMA = 3  # versione minima della base (exe) necessaria a questo codice


class _Segnali(QObject):
    finito = Signal(object)
    errore = Signal(str)
    progresso = Signal(str, int)   # fase, percentuale


class _SegnaliSerie(QObject):
    passo = Signal(int, int, str, str, str)
    percento = Signal(int, str, int)   # indice, fase, percentuale del file in corso
    finito = Signal(object)
    errore = Signal(str)


class LavoroSerie(QRunnable):
    """Elaborazione in serie in secondo piano, con avanzamento file per file."""

    def __init__(self, file, uscita, profilo, imp, formato, fermati):
        super().__init__()
        self.args = (file, uscita, profilo, imp, formato)
        self.fermati = fermati
        self.segnali = _SegnaliSerie()

    @Slot()
    def run(self):
        file, uscita, profilo, imp, formato = self.args
        try:
            ris = serie.elabora_tutti(file, uscita, profilo, imp, formato,
                                      avanzamento=lambda *a: self.segnali.passo.emit(*a),
                                      fermati=self.fermati,
                                      percento=lambda *a: self.segnali.percento.emit(*a))
        except Exception as e:
            self.segnali.errore.emit(str(e))
        else:
            self.segnali.finito.emit(ris)


class Lavoro(QRunnable):
    """Esegue una funzione in un thread separato, per non bloccare la finestra."""

    def __init__(self, funzione, *args):
        super().__init__()
        self.funzione = funzione
        self.args = args
        self.segnali = _Segnali()

    @Slot()
    def run(self):
        try:
            risultato = self.funzione(*self.args)
        except Exception as e:  # mostrato all'utente
            self.segnali.errore.emit(str(e))
        else:
            self.segnali.finito.emit(risultato)


# --- piccoli aiuti per l'interfaccia ---

def _durata(secondi):
    if secondi is None:
        return "?"
    m, s = divmod(round(float(secondi), 1), 60)   # arrotonda prima: niente «3:60.0»
    return "%d:%04.1f" % (m, s)


def _db_testo(v, unita="dB"):
    return "-" if v is None else "%.1f %s" % (v, unita)


def _etichetta_banda(b):
    def hz(f):
        return "%gk" % (f / 1000) if f >= 1000 else "%d" % f
    if b["da"] <= 20:
        return "< %s Hz" % hz(b["a"])
    if b["a"] >= 20000:
        return "> %s Hz" % hz(b["da"])
    return "%s-%s" % (hz(b["da"]), hz(b["a"]))


def _label(testo="", nome=None, a_capo=False):
    l = QLabel(testo)
    if nome:
        l.setObjectName(nome)
    l.setWordWrap(a_capo)
    return l


def _scheda(layout):
    f = QFrame()
    f.setObjectName("scheda")
    layout.setContentsMargins(16, 14, 16, 14)
    f.setLayout(layout)
    return f


def np_max_abs(v):
    return max(abs(float(x)) for x in v) if len(v) else 0.0


def _titolo_con_interruttore(testo, acceso, suggerimento):
    riga = QHBoxLayout()
    riga.addWidget(_label(testo, "sezione"))
    riga.addStretch(1)
    inter = Interruttore(acceso)
    inter.setToolTip(suggerimento)
    riga.addWidget(inter)
    return riga, inter


def _separatore():
    f = QFrame()
    f.setObjectName("separatore")
    f.setFixedHeight(1)
    return f


def _segmenti(genitore, voci, scelta):
    """Pulsanti affiancati a scelta singola. voci = [(chiave, testo, suggerimento)]."""
    gruppo = QButtonGroup(genitore)
    riga = QHBoxLayout()
    riga.setSpacing(0)
    for i, (k, testo, sugg) in enumerate(voci):
        b = QPushButton(testo)
        b.setCheckable(True)
        b.setObjectName("segmento")
        b.setProperty("chiave", k)
        b.setToolTip(sugg)
        if i == 0:
            b.setStyleSheet("border-top-left-radius: 8px; border-bottom-left-radius: 8px;")
        if i == len(voci) - 1:
            b.setStyleSheet("border-top-right-radius: 8px; border-bottom-right-radius: 8px;")
        b.setChecked(k == scelta)
        gruppo.addButton(b)
        riga.addWidget(b, 1)
    return gruppo, riga


TESTO_RESTAURO_SPENTO = ("Toglie i clic della puntina e, se vuoi, crepitio, fruscio e rombo del giradischi. "
                         "Lavora per primo, prima dell'EQ.")


def _testo_crepitio(v):  # anche per il fruscio
    return "Spento" if v <= 0 else "%d%%" % v


def _clic(n):
    """1248 -> "1.248 clic"; 1 -> "1 clic"."""
    return "%s clic" % "{:,}".format(int(n)).replace(",", ".")


def _scelta(gruppo, predefinita):
    b = gruppo.checkedButton()
    return b.property("chiave") if b else predefinita


class Display(QWidget):
    """Valore in evidenza con la sua etichetta (es. LUFS)."""

    def __init__(self, etichetta):
        super().__init__()
        self.valore = _label("-", "display")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        lay.addWidget(_label(etichetta.upper(), "etichetta"))
        lay.addWidget(self.valore)

    def imposta(self, testo):
        self.valore.setText(testo)


class Finestra(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("%s %s" % (NOME_APP, VERSIONE))
        self.resize(1120, 800)
        self.setMinimumSize(980, 700)

        self.imp = impostazioni.Impostazioni()
        self.profilo = None
        self.percorso_riferimento = None
        self.audio = None
        self.frequenza = None
        self.info = None
        self.profilo_file = None
        self.pool = QThreadPool.globalInstance()
        self.lavoro = None  # lavoro in corso: tenuto finché non è finito
        self.lettore = ascolto.Lettore()
        self.inizio_estratto = 0.0
        self.lufs_a = None
        self.gettone_b = 0
        self.lavoro_b = None
        self.timer_b = QTimer(self)
        self.timer_b.setSingleShot(True)
        self.timer_b.setInterval(400)
        self.timer_b.timeout.connect(self._prepara_b)
        self.timer_estratto = QTimer(self)
        self.timer_estratto.setSingleShot(True)
        self.timer_estratto.setInterval(300)
        self.timer_estratto.timeout.connect(self._nuovo_estratto)
        self.timer_tempo = QTimer(self)
        self.timer_tempo.setInterval(100)
        self.timer_tempo.timeout.connect(self._aggiorna_tempo)

        # intestazione
        titoli = QVBoxLayout()
        titoli.setSpacing(0)
        titoli.addWidget(_label("AUDIOLAB", "sottotitolo"))
        titoli.addWidget(_label("AudioOptimizer", "titolo"))
        intestazione = QHBoxLayout()
        intestazione.addLayout(titoli)
        intestazione.addStretch(1)
        testo_versione = "versione %s" % VERSIONE
        if os.environ.get("AUDIOOPTIMIZER_BASE"):
            testo_versione += "  ·  base %s" % os.environ["AUDIOOPTIMIZER_BASE"]
        if os.environ.get("AUDIOOPTIMIZER_ORIGINE") == "interna":
            testo_versione += "  ·  copia interna"
        intestazione.addWidget(_label(testo_versione, "etichetta"))
        self.btn_aggiorna = QPushButton("Aggiorna")
        self.btn_aggiorna.setObjectName("piccolo")
        self.btn_aggiorna.setToolTip("Controlla se c'è una versione nuova e la installa")
        self.btn_aggiorna.clicked.connect(self.controlla_aggiornamenti)
        intestazione.addSpacing(10)
        intestazione.addWidget(self.btn_aggiorna)
        self.btn_info = QPushButton("ⓘ  Informazioni")
        self.btn_info.setObjectName("piccolo")
        self.btn_info.setToolTip("Versione, guida, crediti e impostazioni")
        self.btn_info.clicked.connect(lambda: self.mostra_info())
        intestazione.addWidget(self.btn_info)

        self.schede = QTabWidget()
        self.schede.setDocumentMode(True)
        self.schede.addTab(self._scheda_riferimento(), "Riferimento")
        self.schede.addTab(self._scheda_elabora(), "Elabora")
        self.uscita_serie_scelta = False
        self.lavoro_serie = None
        self._firma_salvata = None      # regolazioni dell'ultimo salvataggio del brano aperto
        self._firma_in_corso = None
        self._dopo_salvataggio = None   # "chiudi" / "riavvia" quando si salva uscendo
        self._riavvia = False
        self.schede.addTab(self._scheda_serie(), "Serie")
        self.schede.addTab(self._scheda_dividi(), "Dividi")
        self.schede.currentChanged.connect(lambda _i: self._aggiorna_serie())

        self.lbl_stato = _label("", "stato")

        layout = QVBoxLayout()
        layout.setContentsMargins(20, 14, 20, 10)
        layout.setSpacing(10)
        layout.addLayout(intestazione)
        layout.addWidget(self.schede, 1)
        layout.addWidget(self.lbl_stato)
        centro = QWidget()
        centro.setObjectName("radice")
        centro.setLayout(layout)
        self.setCentralWidget(centro)
        self._libero("Benvenuto! Inizia analizzando un brano di riferimento, o apri un profilo salvato.")
        self._ripristina_avvio()

    # ------------------------------------------------------------------
    # scheda Riferimento
    def _scheda_riferimento(self):
        self.btn_analizza = QPushButton("Analizza riferimento…")
        self.btn_analizza.setObjectName("primario")
        self.btn_apri_profilo = QPushButton("Apri profilo…")
        self.btn_salva_profilo = QPushButton("Salva profilo…")
        self.lbl_rif_brano = _label("Nessun riferimento", "nomefile", True)
        self.lbl_rif_dettagli = _label("", "etichetta")

        nomi = QVBoxLayout()
        nomi.setSpacing(2)
        nomi.addWidget(self.lbl_rif_brano)
        nomi.addWidget(self.lbl_rif_dettagli)
        riga = QHBoxLayout()
        riga.addWidget(self.btn_analizza)
        riga.addSpacing(8)
        riga.addLayout(nomi, 1)
        riga.addWidget(self.btn_apri_profilo)
        riga.addWidget(self.btn_salva_profilo)
        alto = _scheda(riga)

        self.grafico_rif = GraficoCurve(messaggio_vuoto="Analizza un brano o apri un profilo")
        g = QVBoxLayout()
        g.addWidget(_label("Curva di frequenza", "sezione"))
        g.addWidget(self.grafico_rif, 1)
        centro = _scheda(g)

        self.d_lufs = Display("Loudness")
        self.d_tp = Display("True peak")
        self.d_crest = Display("Crest factor")
        self.d_corr = Display("Correlazione L/R")
        misure = QGridLayout()
        misure.setHorizontalSpacing(24)
        misure.setVerticalSpacing(14)
        misure.addWidget(_label("Misure", "sezione"), 0, 0, 1, 2)
        misure.addWidget(self.d_lufs, 1, 0)
        misure.addWidget(self.d_tp, 1, 1)
        misure.addWidget(self.d_crest, 2, 0)
        misure.addWidget(self.d_corr, 2, 1)
        self.lbl_rif_analizzata = _label("", "etichetta")
        misure.addWidget(self.lbl_rif_analizzata, 3, 0, 1, 2)
        misure.setRowStretch(4, 1)

        self.barre = BarreStereo()
        st = QVBoxLayout()
        st.addWidget(_label("Larghezza stereo (lati / centro)", "sezione"))
        st.addWidget(self.barre, 1)

        basso = QHBoxLayout()
        basso.setSpacing(12)
        basso.addWidget(_scheda(misure), 1)
        basso.addWidget(_scheda(st), 1)

        lay = QVBoxLayout()
        lay.setContentsMargins(0, 10, 0, 0)
        lay.setSpacing(12)
        lay.addWidget(alto)
        lay.addWidget(centro, 1)
        lay.addLayout(basso)
        w = QWidget()
        w.setLayout(lay)

        self.btn_analizza.clicked.connect(self.analizza_riferimento)
        self.btn_salva_profilo.clicked.connect(self.salva_profilo)
        self.btn_apri_profilo.clicked.connect(self.apri_profilo)
        return w

    # ------------------------------------------------------------------
    # scheda Elabora
    def _scheda_elabora(self):
        self.btn_apri = QPushButton("Apri file da trattare…")
        self.btn_apri.setObjectName("primario")
        self.lbl_file = _label("Nessun file aperto", "nomefile", True)
        self.lbl_file_dettagli = _label("", "etichetta")
        self.lbl_avviso = _label("", "avviso", True)
        self.lbl_controlli = _label("", "controlli", True)
        self.lbl_controlli.hide()
        nomi = QVBoxLayout()
        nomi.setSpacing(2)
        nomi.addWidget(self.lbl_file)
        nomi.addWidget(self.lbl_file_dettagli)
        riga = QHBoxLayout()
        riga.addWidget(self.btn_apri)
        riga.addSpacing(8)
        riga.addLayout(nomi, 1)
        alto_l = QVBoxLayout()
        alto_l.addLayout(riga)
        alto_l.addWidget(self.lbl_controlli)
        alto_l.addWidget(self.lbl_avviso)
        alto = _scheda(alto_l)

        # grafici
        self.grafico_el = GraficoCurve(messaggio_vuoto="Apri il file da trattare")
        self.grafico_corr = GraficoCorrezione()
        g = QVBoxLayout()
        g.addWidget(_label("Curva di frequenza", "sezione"))
        g.addWidget(self.grafico_el, 3)
        g.addSpacing(4)
        g.addWidget(_label("Correzione EQ applicata", "sezione"))
        g.addWidget(self.grafico_corr, 1)
        grafici = _scheda(g)

        # --- pannello impostazioni: preset in cima, poi una scheda per sezione ---
        pagine = []

        def nuova_pagina(titolo):
            lay = QVBoxLayout()
            lay.setSpacing(8)
            pagine.append((titolo, lay))
            return lay

        testa = QVBoxLayout()
        testa.setSpacing(8)
        imp = testa

        # Preset
        imp.addWidget(_label("PRESET", "etichetta"))
        self.combo_preset = QComboBox()
        self.combo_preset.setToolTip("Richiama le regolazioni salvate con un nome")
        self.btn_salva_preset = QPushButton("Salva…")
        self.btn_salva_preset.setObjectName("piccolo")
        self.btn_salva_preset.setToolTip("Salva tutte le regolazioni attuali con un nome")
        self.btn_elimina_preset = QPushButton("✕")
        self.btn_elimina_preset.setObjectName("piccolo")
        self.btn_elimina_preset.setToolTip("Elimina il preset scelto")
        rp = QHBoxLayout()
        rp.addWidget(self.combo_preset, 1)
        rp.addWidget(self.btn_salva_preset)
        rp.addWidget(self.btn_elimina_preset)
        imp.addLayout(rp)
        imp = nuova_pagina("Vinile")
        # Restauro vinile
        riga, self.int_restauro = _titolo_con_interruttore(
            "Restauro vinile", catena.PREDEFINITE["restauro_attivo"],
            "Accendi o spegni il declick per le registrazioni da disco")
        imp.addLayout(riga)
        imp.addWidget(_label("DECLICK · SENSIBILITÀ", "etichetta"))
        self.gruppo_declick, segd = _segmenti(self, [
            (k, declick.SENSIBILITA[k][0], t) for k, t in (
                ("bassa", "Solo i clic più evidenti: la scelta più prudente"),
                ("media", "Va bene per la maggior parte dei dischi"),
                ("alta", "Anche i clic piccoli: per dischi molto rovinati"))
        ], catena.PREDEFINITE["declick_sensibilita"])
        imp.addLayout(segd)
        imp.addWidget(_label("DECRACKLE · CREPITIO", "etichetta"))
        self.cursore_crepitio = QSlider(Qt.Horizontal)
        self.cursore_crepitio.setRange(0, 100)
        self.cursore_crepitio.setValue(int(catena.PREDEFINITE["decrackle_quantita"] * 100))
        self.cursore_crepitio.setToolTip("Toglie il crepitio fitto e leggero che resta sotto i clic. "
                                         "A zero è spento")
        self.lbl_crepitio = _label(_testo_crepitio(self.cursore_crepitio.value()), "percentuale")
        self.lbl_crepitio.setMinimumWidth(76)
        self.lbl_crepitio.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        rcr = QHBoxLayout()
        rcr.addWidget(self.cursore_crepitio, 1)
        rcr.addWidget(self.lbl_crepitio)
        imp.addLayout(rcr)
        imp.addWidget(_label("DE-HISS · FRUSCIO", "etichetta"))
        self.cursore_fruscio = QSlider(Qt.Horizontal)
        self.cursore_fruscio.setRange(0, 100)
        self.cursore_fruscio.setValue(int(catena.PREDEFINITE["dehiss_quantita"] * 100))
        self.cursore_fruscio.setToolTip("Riduce il fruscio di fondo costante di dischi e cassette, "
                                        "soprattutto negli alti e nei passaggi quieti. A zero è spento")
        self.lbl_fruscio = _label(_testo_crepitio(self.cursore_fruscio.value()), "percentuale")
        self.lbl_fruscio.setMinimumWidth(76)
        self.lbl_fruscio.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        rfr = QHBoxLayout()
        rfr.addWidget(self.cursore_fruscio, 1)
        rfr.addWidget(self.lbl_fruscio)
        imp.addLayout(rfr)
        self.chk_antirumble = QCheckBox("Togli il rombo (sotto 22 Hz)")
        self.chk_antirumble.setToolTip("Anti-rumble: toglie il rombo del motore del giradischi e il "
                                       "«pompaggio» dei dischi ondulati, senza toccare i bassi della musica")
        imp.addWidget(self.chk_antirumble)
        self.lbl_clic = _label(TESTO_RESTAURO_SPENTO, "etichetta", True)
        imp.addWidget(self.lbl_clic)

        imp = nuova_pagina("EQ")
        # Equalizzazione
        riga, self.int_eq = _titolo_con_interruttore(
            "Equalizzazione", catena.PREDEFINITE["eq_attivo"], "Accendi o spegni l'EQ match")
        imp.addLayout(riga)
        self.cursore = QSlider(Qt.Horizontal)
        self.cursore.setRange(0, 100)
        self.cursore.setValue(int(catena.PREDEFINITE["eq_quantita"] * 100))
        self.lbl_percento = _label("%d%%" % self.cursore.value(), "percentuale")
        self.lbl_percento.setMinimumWidth(76)
        self.lbl_percento.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        imp.addWidget(_label("QUANTO APPLICARE", "etichetta"))
        qr = QHBoxLayout()
        qr.addWidget(self.cursore, 1)
        qr.addWidget(self.lbl_percento)
        imp.addLayout(qr)
        imp.addWidget(_label("DETTAGLIO", "etichetta"))
        self.gruppo_dettaglio, seg = _segmenti(self, [
            (k, eq_match.DETTAGLI[k][0], t) for k, t in (
                ("morbido", "Correzione ampia e dolce (1 ottava)"),
                ("medio", "Via di mezzo (1/2 ottava)"),
                ("preciso", "Segue più da vicino il riferimento (1/3 di ottava)"))
        ], catena.PREDEFINITE["eq_dettaglio"])
        imp.addLayout(seg)

        # De-esser (sibilanti della voce)
        imp.addSpacing(10)
        imp.addWidget(_separatore())
        imp.addSpacing(4)
        riga, self.int_deesser = _titolo_con_interruttore(
            "De-esser", catena.PREDEFINITE["deesser_attivo"], "Accendi o spegni il de-esser")
        imp.addLayout(riga)
        imp.addWidget(_label("RIDUZIONE MASSIMA", "etichetta"))
        self.cursore_deesser = QSlider(Qt.Horizontal)
        self.cursore_deesser.setRange(2, 10)
        self.cursore_deesser.setValue(int(catena.PREDEFINITE["deesser_db"]))
        self.cursore_deesser.setToolTip("Quanto può abbassare, al massimo, una sibilante")
        self.lbl_deesser = _label("%d dB" % self.cursore_deesser.value(), "percentuale")
        self.lbl_deesser.setMinimumWidth(76)
        self.lbl_deesser.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        rd = QHBoxLayout()
        rd.addWidget(self.cursore_deesser, 1)
        rd.addWidget(self.lbl_deesser)
        imp.addLayout(rd)
        imp.addWidget(_label("FREQUENZA", "etichetta"))
        self.gruppo_deesser, segde = _segmenti(self, [
            ("auto", deesser.FREQUENZE["auto"], "Trova da solo dove sibila questa voce (tra 4,5 e 10 kHz)"),
            ("5k", deesser.FREQUENZE["5k"], "Voci maschili, sibilanti scure"),
            ("7k", deesser.FREQUENZE["7k"], "La via di mezzo"),
            ("9k", deesser.FREQUENZE["9k"], "Voci femminili, sibilanti chiare e taglienti"),
        ], catena.PREDEFINITE["deesser_frequenza"])
        imp.addLayout(segde)
        self.lbl_sibilanti = _label("Abbassa solo le «s» troppo forti della voce, solo per quell'istante. "
                                    "Ascolta «C  Tolto»: devono sentirsi solo le «sss».",
                                    "etichetta", True)
        imp.addWidget(self.lbl_sibilanti)

        imp = nuova_pagina("Stereo")
        # Bilanciamento sinistra/destra (indipendente dall'ampiezza stereo)
        self.chk_bilancia = QCheckBox("Bilancia sinistra e destra")
        self.chk_bilancia.setToolTip("Porta i due canali allo stesso volume, con un guadagno fisso su tutto "
                                     "il brano (utile per i vinili con un canale più forte)")
        imp.addWidget(self.chk_bilancia)
        self.lbl_bilancia = _label("Apri un file per misurare i due canali.", "etichetta", True)
        imp.addWidget(self.lbl_bilancia)
        imp.addSpacing(10)
        imp.addWidget(_separatore())
        imp.addSpacing(4)
        # Ampiezza stereo
        riga, self.int_stereo = _titolo_con_interruttore(
            "Ampiezza stereo", catena.PREDEFINITE["stereo_attivo"], "Accendi o spegni l'ampiezza stereo")
        imp.addLayout(riga)
        imp.addWidget(_label("QUANTO APPLICARE", "etichetta"))
        self.cursore_stereo = QSlider(Qt.Horizontal)
        self.cursore_stereo.setRange(0, 100)
        self.cursore_stereo.setValue(int(catena.PREDEFINITE["stereo_quantita"] * 100))
        self.lbl_stereo = _label("%d%%" % self.cursore_stereo.value(), "percentuale")
        self.lbl_stereo.setMinimumWidth(76)
        self.lbl_stereo.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        rs = QHBoxLayout()
        rs.addWidget(self.cursore_stereo, 1)
        rs.addWidget(self.lbl_stereo)
        imp.addLayout(rs)
        imp.addWidget(_label("PRECISIONE", "etichetta"))
        self.gruppo_precisione, segp = _segmenti(self, [
            ("bande", "Bande", "8 bande larghe: correzione prudente"),
            ("fine", "Fine", "Curva dei lati a 1/2 ottava: segue più da vicino il riferimento"),
            ("eq", "EQ lati", "Equalizzatore separato sui lati: porta lo spettro dei lati su quello "
                              "del riferimento, con il dettaglio scelto per l'EQ"),
        ], catena.PREDEFINITE["stereo_precisione"])
        imp.addLayout(segp)
        self.chk_bassi_mono = QCheckBox("Bassi in mono (sotto 120 Hz)")
        self.chk_bassi_mono.setToolTip("Toglie i lati sotto 120 Hz: bassi più compatti, utile per club e vinile")
        imp.addWidget(self.chk_bassi_mono)
        self.barre_confronto = BarreConfronto()
        imp.addWidget(self.barre_confronto)
        self.lbl_stereo_nota = _label("", "etichetta", True)
        imp.addWidget(self.lbl_stereo_nota)

        imp = nuova_pagina("Calore")
        # Calore
        riga, self.int_calore = _titolo_con_interruttore(
            "Calore", catena.PREDEFINITE["calore_attivo"], "Accendi o spegni il calore")
        imp.addLayout(riga)
        imp.addWidget(_label("QUANTITÀ", "etichetta"))
        self.cursore_calore = QSlider(Qt.Horizontal)
        self.cursore_calore.setRange(0, 100)
        self.cursore_calore.setValue(int(catena.PREDEFINITE["calore_quantita"] * 100))
        self.lbl_calore = _label("%d%%" % self.cursore_calore.value(), "percentuale")
        self.lbl_calore.setMinimumWidth(76)
        self.lbl_calore.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        rc = QHBoxLayout()
        rc.addWidget(self.cursore_calore, 1)
        rc.addWidget(self.lbl_calore)
        imp.addLayout(rc)
        imp.addWidget(_label("CARATTERE", "etichetta"))
        self.gruppo_calore, segc = _segmenti(self, [
            ("nastro", calore.CARATTERI["nastro"], "Saturazione morbida da nastro: armoniche dispari, alti più dolci"),
            ("valvola", calore.CARATTERI["valvola"], "Saturazione da valvola: armoniche pari, suono più pieno"),
        ], catena.PREDEFINITE["calore_carattere"])
        imp.addLayout(segc)
        imp.addWidget(_label("Aggiunge armoniche e un leggero rialzo dei medio-bassi. "
                             "Dal 10 al 30% di solito basta.", "etichetta", True))

        imp = nuova_pagina("Ambienza")
        # Ambienza
        riga, self.int_ambienza = _titolo_con_interruttore(
            "Ambienza", catena.PREDEFINITE["ambienza_attivo"], "Accendi o spegni il riverbero leggero")
        imp.addLayout(riga)
        imp.addWidget(_label("QUANTITÀ", "etichetta"))
        self.cursore_ambienza = QSlider(Qt.Horizontal)
        self.cursore_ambienza.setRange(0, 100)
        self.cursore_ambienza.setValue(int(catena.PREDEFINITE["ambienza_quantita"] * 100))
        self.lbl_ambienza = _label("%d%%" % self.cursore_ambienza.value(), "percentuale")
        self.lbl_ambienza.setMinimumWidth(76)
        self.lbl_ambienza.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        ra = QHBoxLayout()
        ra.addWidget(self.cursore_ambienza, 1)
        ra.addWidget(self.lbl_ambienza)
        imp.addLayout(ra)
        imp.addWidget(_label("AMBIENTE", "etichetta"))
        self.gruppo_ambienza, sega = _segmenti(self, [
            ("stanza", ambienza.TIPI["stanza"][0], "Piccola stanza: coda corta, appena un po' d'aria"),
            ("sala", ambienza.TIPI["sala"][0], "Sala: coda più lunga e morbida"),
            ("piatto", ambienza.TIPI["piatto"][0], "Piatto (plate): coda densa e brillante, da studio"),
        ], catena.PREDEFINITE["ambienza_tipo"])
        imp.addLayout(sega)
        imp.addWidget(_label("Aggiunge un po' di «stanza» ai file troppo secchi. Non tocca i bassi e sta "
                             "più sui lati che al centro. Dal 15 al 35% di solito basta.",
                             "etichetta", True))

        imp = nuova_pagina("Volume")
        # Volume
        riga, self.int_limiter = _titolo_con_interruttore(
            "Volume e limiter", catena.PREDEFINITE["limiter"],
            "Spento: niente limiter, i picchi non vengono toccati (per un mastering fatto altrove)")
        imp.addLayout(riga)
        imp.addWidget(_label("VOLUME D'USCITA", "etichetta"))
        self.gruppo_volume, segv = _segmenti(self, [
            ("riferimento", "Riferimento", "Stesso LUFS del brano di riferimento"),
            ("scelto", "Scelto", "Un valore di LUFS scelto da te"),
            ("invariato", "Invariato", "Il volume non cambia: solo protezione dei picchi"),
        ], catena.PREDEFINITE["volume"])
        imp.addLayout(segv)
        self.spin_lufs = QDoubleSpinBox()
        self.spin_lufs.setRange(-30.0, -4.0)
        self.spin_lufs.setSingleStep(0.5)
        self.spin_lufs.setDecimals(1)
        self.spin_lufs.setSuffix(" LUFS")
        self.spin_lufs.setValue(catena.PREDEFINITE["lufs_scelto"])
        self.spin_lufs.setToolTip("−14 streaming · −9/−8 club e DJ")
        self.combo_tetto = QComboBox()
        for t in catena.TETTI:
            self.combo_tetto.addItem("%.1f dBTP" % t, t)
        self.combo_tetto.setCurrentIndex(catena.TETTI.index(catena.PREDEFINITE["tetto_db"]))
        self.combo_tetto.setToolTip("Tetto dei picchi veri (true peak) dopo il limiter")
        griglia = QGridLayout()
        griglia.setHorizontalSpacing(10)
        griglia.addWidget(_label("LUFS SCELTO", "etichetta"), 0, 0)
        griglia.addWidget(_label("TETTO PICCHI", "etichetta"), 0, 1)
        griglia.addWidget(self.spin_lufs, 1, 0)
        griglia.addWidget(self.combo_tetto, 1, 1)
        imp.addLayout(griglia)
        self.chk_non_schiacciare = QCheckBox("Non schiacciare")
        self.chk_non_schiacciare.setChecked(catena.PREDEFINITE["non_schiacciare"])
        self.chk_non_schiacciare.setToolTip(
            "Se per arrivare al volume il limiter dovesse lavorare più di %.0f dB, "
            "il volume finale viene abbassato quanto basta" % loudness.MAX_SCHIACCIO)
        imp.addWidget(self.chk_non_schiacciare)
        self.lbl_uscita = _label("", "etichetta", True)
        imp.addWidget(self.lbl_uscita)
        self.lbl_limiter = _label("", "limiter", True)
        imp.addWidget(self.lbl_limiter)

        self.schede_reg = QTabWidget()
        self.schede_reg.setObjectName("regolazioni")
        self.schede_reg.setDocumentMode(True)   # così le linguette si allargano a tutta la riga
        self.schede_reg.tabBar().setUsesScrollButtons(False)
        self.schede_reg.tabBar().setExpanding(True)
        self.schede_reg.tabBar().setDrawBase(False)
        for titolo, lay in pagine:
            lay.addStretch(1)
            lay.setContentsMargins(14, 12, 14, 12)
            contenuto = QWidget()
            contenuto.setObjectName("trasparente")
            contenuto.setLayout(lay)
            scorri = QScrollArea()   # solo se la finestra è molto bassa
            scorri.setWidgetResizable(True)
            scorri.setFrameShape(QFrame.NoFrame)
            scorri.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            scorri.setWidget(contenuto)
            scorri.setObjectName("trasparente")
            self.schede_reg.addTab(scorri, titolo)
        contenitore = QVBoxLayout()
        contenitore.setContentsMargins(14, 14, 14, 14)
        contenitore.setSpacing(10)
        contenitore.addLayout(testa)
        contenitore.addWidget(self.schede_reg, 1)
        pannello = QFrame()
        pannello.setObjectName("scheda")
        pannello.setLayout(contenitore)
        pannello.setFixedWidth(360)

        centro = QHBoxLayout()
        centro.setSpacing(12)
        centro.addWidget(grafici, 1)
        centro.addWidget(pannello)

        # --- barra di salvataggio ---
        self.combo_formato = QComboBox()
        try:
            disponibili = audio_io.formati_disponibili()
        except audio_io.ErroreAudio as e:
            disponibili = []
            QMessageBox.critical(self, NOME_APP, str(e))
        for k in disponibili:
            self.combo_formato.addItem(audio_io.FORMATI[k][0], k)
        self.btn_salva = QPushButton("Elabora e salva…")
        self.btn_salva.setObjectName("primario")
        sv = QVBoxLayout()
        sv.setSpacing(6)
        sv.addWidget(_label("FORMATO DEL FILE", "etichetta"))
        sv.addWidget(self.combo_formato)
        sv.addWidget(self.btn_salva)
        self.barra_salva = QProgressBar()
        self.barra_salva.setRange(0, 100)
        self.barra_salva.setTextVisible(True)
        self.barra_salva.setAlignment(Qt.AlignCenter)
        self.barra_salva.hide()
        sv.addWidget(self.barra_salva)
        salva = _scheda(sv)
        salva.setFixedWidth(300)

        # ascolto A/B
        self.btn_play = QPushButton("▶  Ascolta")
        self.btn_play.setObjectName("play")
        self.btn_play.setCheckable(True)
        self.btn_play.setMinimumWidth(140)
        self.gruppo_ab, seg_ab = _segmenti(self, [
            ("A", "A  Originale", "Il file com'è adesso"),
            ("B", "B  Risultato", "Il file con le impostazioni attuali"),
            ("C", "C  Tolto", "Solo quello che restauro vinile e de-esser hanno tolto: "
                                     "devono sentirsi clic, crepitio e fruscio, non musica"),
        ], "B")
        self.lbl_tempo = _label("0:00 / 0:30", "tempo")
        self.chk_stesso_volume = QCheckBox("Stesso volume")
        self.chk_stesso_volume.setToolTip("Confronta A e B allo stesso volume, per giudicare solo il suono")
        self.cursore_estratto = QSlider(Qt.Horizontal)
        self.cursore_estratto.setRange(0, 0)
        self.lbl_estratto = _label("", "etichetta")
        self.btn_forte = QPushButton("Più forte")
        self.btn_forte.setObjectName("piccolo")
        self.btn_forte.setToolTip("Riporta l'estratto sui 30 secondi più forti del brano (di solito il drop)")
        self.inizio_forte = 0
        r1 = QHBoxLayout()
        r1.setSpacing(12)
        r1.addWidget(self.btn_play)
        r1.addLayout(seg_ab)
        r1.addStretch(1)
        r2 = QHBoxLayout()
        self.lbl_tempo.ensurePolished()
        self.lbl_tempo.setMinimumWidth(self.lbl_tempo.fontMetrics().horizontalAdvance("00:00 / 00:00") + 8)
        r2.addWidget(self.lbl_tempo)
        r2.addSpacing(8)
        r2.addWidget(_label("ESTRATTO DA", "etichetta"))
        r2.addWidget(self.cursore_estratto, 1)
        r2.addWidget(self.lbl_estratto)
        r2.addWidget(self.btn_forte)
        r2.addSpacing(8)
        r2.addWidget(self.chk_stesso_volume)
        av = QVBoxLayout()
        av.setSpacing(8)
        av.addLayout(r1)
        av.addLayout(r2)
        ascolta = _scheda(av)

        basso = QHBoxLayout()
        basso.setSpacing(12)
        basso.addWidget(ascolta, 1)
        basso.addWidget(salva)

        lay = QVBoxLayout()
        lay.setContentsMargins(0, 10, 0, 0)
        lay.setSpacing(12)
        lay.addWidget(alto)
        lay.addLayout(centro, 1)
        lay.addLayout(basso)
        w = QWidget()
        w.setLayout(lay)

        self.btn_apri.clicked.connect(self.apri)
        self.btn_salva.clicked.connect(self.salva)
        self.cursore.valueChanged.connect(self._cursore_mosso)
        self.gruppo_dettaglio.buttonClicked.connect(lambda _b: self._aggiorna_anteprima())
        self.gruppo_volume.buttonClicked.connect(lambda _b: self._aggiorna_volume())
        self.spin_lufs.valueChanged.connect(lambda _v: self._aggiorna_volume())
        self.combo_tetto.currentIndexChanged.connect(lambda _i: self._aggiorna_volume())
        self.chk_non_schiacciare.toggled.connect(lambda _c: self._aggiorna_volume())
        self.int_limiter.cambiato.connect(lambda _a: self._aggiorna_volume())
        self.combo_formato.currentIndexChanged.connect(lambda _i: self._aggiorna_volume())
        self.int_eq.cambiato.connect(lambda _a: (self._aggiorna_avviso(), self._aggiorna_anteprima()))
        self.int_stereo.cambiato.connect(lambda _a: (self._aggiorna_avviso(), self._aggiorna_stereo()))
        self.int_calore.cambiato.connect(lambda _a: (self._aggiorna_avviso(), self._programma_b()))
        self.int_ambienza.cambiato.connect(lambda _a: (self._aggiorna_avviso(), self._programma_b()))
        self.chk_bilancia.toggled.connect(lambda _c: (self._aggiorna_bilancia(), self._programma_b()))
        self.int_deesser.cambiato.connect(lambda _a: (self._aggiorna_avviso(), self._aggiorna_restauro()))
        self.cursore_deesser.valueChanged.connect(
            lambda v: (self.lbl_deesser.setText("%d dB" % v), self._programma_b()))
        self.gruppo_deesser.buttonClicked.connect(lambda _b: self._programma_b())
        self.cursore_ambienza.valueChanged.connect(
            lambda v: (self.lbl_ambienza.setText("%d%%" % v), self._programma_b()))
        self.gruppo_ambienza.buttonClicked.connect(lambda _b: self._programma_b())
        self.int_restauro.cambiato.connect(lambda _a: (self._aggiorna_avviso(), self._aggiorna_restauro()))
        self.gruppo_declick.buttonClicked.connect(lambda _b: self._aggiorna_restauro())
        self.chk_antirumble.toggled.connect(lambda _c: self._aggiorna_restauro())
        self.cursore_crepitio.valueChanged.connect(
            lambda v: (self.lbl_crepitio.setText(_testo_crepitio(v)), self._programma_b()))
        self.combo_preset.activated.connect(self._scegli_preset)
        self.btn_salva_preset.clicked.connect(self.salva_preset)
        self.btn_elimina_preset.clicked.connect(self.elimina_preset)
        self._carica_elenco_preset()
        self.cursore_fruscio.valueChanged.connect(
            lambda v: (self.lbl_fruscio.setText(_testo_crepitio(v)), self._programma_b()))
        self.cursore_stereo.valueChanged.connect(self._stereo_mosso)
        self.cursore_calore.valueChanged.connect(
            lambda v: (self.lbl_calore.setText("%d%%" % v), self._programma_b()))
        self.gruppo_calore.buttonClicked.connect(lambda _b: self._programma_b())
        self.chk_bassi_mono.toggled.connect(lambda _c: self._aggiorna_stereo())
        self.gruppo_precisione.buttonClicked.connect(lambda _b: self._aggiorna_stereo())
        self.btn_play.toggled.connect(self._play)
        self.gruppo_ab.buttonClicked.connect(lambda b: self.lettore.scegli(b.property("chiave")))
        self.chk_stesso_volume.toggled.connect(lambda _c: self._aggiorna_guadagni())
        self.cursore_estratto.valueChanged.connect(self._estratto_mosso)
        self.btn_forte.clicked.connect(lambda: self.cursore_estratto.setValue(self.inizio_forte))
        self._abilita_ascolto()
        return w

    # ------------------------------------------------------------------
    # aggiornamenti
    def controlla_aggiornamenti(self):
        self.btn_aggiorna.setEnabled(False)
        self.btn_aggiorna.setText("Controllo…")
        lavoro = Lavoro(aggiorna.controlla)
        lavoro.setAutoDelete(False)
        lavoro.segnali.finito.connect(self._esito_controllo)
        lavoro.segnali.errore.connect(self._errore_aggiornamento)
        self.lavoro_aggiorna = lavoro
        self.pool.start(lavoro)

    def _fine_aggiornamento(self):
        self.lavoro_aggiorna = None
        self.btn_aggiorna.setEnabled(True)
        self.btn_aggiorna.setText("Aggiorna")

    def _errore_aggiornamento(self, messaggio):
        self._fine_aggiornamento()
        QMessageBox.warning(self, NOME_APP, messaggio)

    def _esito_controllo(self, info):
        self._fine_aggiornamento()
        nuova = info["versione"]
        if aggiorna.versione_tupla(nuova) <= aggiorna.versione_tupla(VERSIONE):
            QMessageBox.information(self, NOME_APP, "Hai già l'ultima versione (%s)." % VERSIONE)
            return
        base = int(os.environ.get("AUDIOOPTIMIZER_BASE", "0") or 0)
        cartella = aggiorna.cartella_installazione()
        if cartella is None:
            QMessageBox.information(self, NOME_APP, "È disponibile la versione %s.\n"
                                    "Stai usando il programma dal codice sorgente: "
                                    "aggiorna con git." % nuova)
            return
        if info["base_minima"] > base:
            box = QMessageBox(self)
            box.setWindowTitle(NOME_APP)
            box.setTextFormat(Qt.RichText)
            box.setText("È disponibile la versione <b>%s</b>, che richiede la <b>base %d</b> "
                        "(hai la base %d).<br><br>Scarica il pacchetto completo dalla pagina:<br>"
                        "<a href='%s'>%s</a>" % (nuova, info["base_minima"], base,
                                                 aggiorna.URL_PAGINA, aggiorna.URL_PAGINA))
            box.exec()
            return
        problema = aggiorna.problema_cartella(cartella)
        if problema:   # prima di scaricare: inutile scaricare se non si può installare
            QMessageBox.warning(self, NOME_APP, "È disponibile la versione %s, ma non si può installare "
                                "qui.\n\n%s" % (nuova, problema))
            return
        r = QMessageBox.question(self, NOME_APP, "È disponibile la versione %s (tu hai la %s).\n\n"
                                 "Scaricarla e installarla adesso? Sono pochi KB." % (nuova, VERSIONE))
        if r != QMessageBox.Yes:
            return
        self.btn_aggiorna.setEnabled(False)
        self.btn_aggiorna.setText("Installo…")
        lavoro = Lavoro(aggiorna.scarica_e_installa, info["url_zip"], cartella)
        lavoro.setAutoDelete(False)
        lavoro.segnali.finito.connect(self._installato)
        lavoro.segnali.errore.connect(self._errore_aggiornamento)
        self.lavoro_aggiorna = lavoro
        self.pool.start(lavoro)

    def _installato(self, versione):
        self._fine_aggiornamento()
        r = QMessageBox.question(self, NOME_APP, "Versione %s installata.\n\n"
                                 "Riavviare adesso il programma per usarla?" % versione)
        if r == QMessageBox.Yes:
            # passa dalla chiusura normale: chiede se salvare e ricorda le regolazioni
            self._riavvia = True
            self.close()

    # ------------------------------------------------------------------
    # informazioni e impostazioni
    def mostra_info(self, scheda=0):
        cartella = os.path.dirname(os.path.abspath(__file__))
        d = finestra_info.FinestraInfo(self, VERSIONE, os.environ.get("AUDIOOPTIMIZER_BASE", ""),
                                       self.imp, os.path.join(cartella, "icona_256.png"), scheda)
        d.tema_cambiato.connect(self.cambia_tema)
        d.ripristina_predefinite.connect(self.ripristina_predefinite)
        d.exec()

    def cambia_tema(self, modo=None):
        tema.applica(QApplication.instance(), modo or self.imp.get("tema"))
        self.aggiorna_tema()

    def _regolazioni_correnti(self):
        d = {k: v for k, v in self._impostazioni().items() if k != "uscita_float"}
        d["formato"] = self.combo_formato.currentData()
        d["formato_serie"] = self.combo_formato_serie.currentData()
        return d

    # ------------------------------------------------------------------
    # preset
    def _carica_elenco_preset(self, scelto=None):
        self.combo_preset.blockSignals(True)
        self.combo_preset.clear()
        self.combo_preset.addItem("Scegli un preset…", None)
        try:
            nomi = preset.elenco()
        except OSError:
            nomi = []
        for n in nomi:
            self.combo_preset.addItem(n, n)
        i = self.combo_preset.findData(scelto) if scelto else 0
        self.combo_preset.setCurrentIndex(max(0, i))
        self.combo_preset.blockSignals(False)
        self.btn_elimina_preset.setEnabled(self.combo_preset.currentData() is not None)

    def _scegli_preset(self, _i):
        nome = self.combo_preset.currentData()
        self.btn_elimina_preset.setEnabled(nome is not None)
        if nome is None:
            return
        d = preset.apri(nome)
        if d is None:
            QMessageBox.warning(self, NOME_APP, "Il preset «%s» non si può leggere." % nome)
            self._carica_elenco_preset()
            return
        self._applica_regolazioni(d)
        self.lbl_stato.setText("Preset «%s» applicato." % nome)

    def salva_preset(self):
        attuale = self.combo_preset.currentData() or ""
        nome, ok = QInputDialog.getText(self, "Salva preset", "Nome del preset:", text=attuale)
        if not ok:
            return
        n = preset.nome_valido(nome)
        if not n:
            QMessageBox.warning(self, NOME_APP, "Scrivi un nome per il preset.")
            return
        if preset.esiste(n) and QMessageBox.question(
                self, NOME_APP, "Il preset «%s» esiste già. Sostituirlo con le regolazioni attuali?" % n
        ) != QMessageBox.Yes:
            return
        try:
            n = preset.salva(n, self._regolazioni_correnti())
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, NOME_APP, "Il preset non è stato salvato:\n%s" % e)
            return
        self._carica_elenco_preset(n)
        self.lbl_stato.setText("Preset «%s» salvato." % n)

    def elimina_preset(self):
        nome = self.combo_preset.currentData()
        if nome is None:
            return
        if QMessageBox.question(self, NOME_APP, "Eliminare il preset «%s»?" % nome) != QMessageBox.Yes:
            return
        preset.elimina(nome)
        self._carica_elenco_preset()
        self.lbl_stato.setText("Preset «%s» eliminato." % nome)

    def _applica_regolazioni(self, d):
        imp = catena.impostazioni(**{k: v for k, v in d.items() if k in catena.PREDEFINITE})

        def scegli(gruppo, chiave):
            for b in gruppo.buttons():
                b.setChecked(b.property("chiave") == chiave)

        self.int_eq.setChecked(bool(imp["eq_attivo"]))
        self.int_stereo.setChecked(bool(imp["stereo_attivo"]))
        self.int_calore.setChecked(bool(imp["calore_attivo"]))
        self.int_ambienza.setChecked(bool(imp["ambienza_attivo"]))
        self.chk_bilancia.setChecked(bool(imp["bilancia_lr"]))
        self.int_deesser.setChecked(bool(imp["deesser_attivo"]))
        self.cursore_deesser.setValue(int(round(float(imp["deesser_db"]))))
        self.cursore_ambienza.setValue(int(round(float(imp["ambienza_quantita"]) * 100)))
        self.int_restauro.setChecked(bool(imp["restauro_attivo"]))
        self.chk_antirumble.setChecked(bool(imp["antirumble"]))
        self.cursore_crepitio.setValue(int(round(float(imp["decrackle_quantita"]) * 100)))
        self.cursore_fruscio.setValue(int(round(float(imp["dehiss_quantita"]) * 100)))
        self.int_limiter.setChecked(bool(imp["limiter"]))
        self.cursore.setValue(int(round(float(imp["eq_quantita"]) * 100)))
        self.cursore_stereo.setValue(int(round(float(imp["stereo_quantita"]) * 100)))
        self.cursore_calore.setValue(int(round(float(imp["calore_quantita"]) * 100)))
        scegli(self.gruppo_declick, imp["declick_sensibilita"])
        scegli(self.gruppo_dettaglio, imp["eq_dettaglio"])
        scegli(self.gruppo_precisione, imp["stereo_precisione"])
        scegli(self.gruppo_calore, imp["calore_carattere"])
        scegli(self.gruppo_ambienza, imp["ambienza_tipo"])
        scegli(self.gruppo_deesser, imp["deesser_frequenza"])
        scegli(self.gruppo_volume, imp["volume"])
        self.chk_bassi_mono.setChecked(bool(imp["bassi_mono"]))
        self.chk_non_schiacciare.setChecked(bool(imp["non_schiacciare"]))
        self.spin_lufs.setValue(float(imp["lufs_scelto"]))
        i = self.combo_tetto.findData(float(imp["tetto_db"]))
        if i >= 0:
            self.combo_tetto.setCurrentIndex(i)
        for combo, chiave in ((self.combo_formato, "formato"), (self.combo_formato_serie, "formato_serie")):
            if chiave in d:
                i = combo.findData(d[chiave])
                if i >= 0:
                    combo.setCurrentIndex(i)
        self._aggiorna_avviso()
        self._aggiorna_restauro()
        self._aggiorna_anteprima()
        self._aggiorna_stereo()

    def ripristina_predefinite(self):
        self.imp.cancella_regolazioni()
        self._applica_regolazioni(dict(catena.PREDEFINITE))
        self.lbl_stato.setText("Regolazioni riportate ai valori predefiniti.")

    def _ricorda_profilo(self):
        try:
            p = impostazioni.Impostazioni.file_ultimo_profilo()
            os.makedirs(os.path.dirname(p), exist_ok=True)
            analisi.salva_profilo(self.profilo, p, VERSIONE)
        except Exception:
            pass

    def _ripristina_avvio(self):
        if self.imp.get("ricorda_regolazioni"):
            d = self.imp.regolazioni()
            if d:
                try:
                    self._applica_regolazioni(d)
                except Exception:
                    pass
        if self.imp.get("riapri_profilo"):
            p = impostazioni.Impostazioni.file_ultimo_profilo()
            if os.path.isfile(p):
                try:
                    self.profilo = analisi.apri_profilo(p)
                    self._mostra_profilo()
                    self._aggiorna_anteprima()
                    self._aggiorna_volume()
                    self._aggiorna_stereo()
                    self._libero("Riaperto l'ultimo riferimento: %s" % (self.profilo.get("brano") or "profilo"))
                except Exception:
                    self.profilo = None
        if quarantena.in_quarantena():
            QTimer.singleShot(1200, self._chiedi_quarantena)
        if self.imp.get("controlla_aggiornamenti") and aggiorna.cartella_installazione():
            QTimer.singleShot(2500, self._controllo_silenzioso)

    def _chiedi_quarantena(self):
        """Mac: l'app gira da una copia temporanea (quarantena). Si offre di sistemarla."""
        vera = quarantena.posizione_vera()
        box = QMessageBox(self)
        box.setWindowTitle(NOME_APP)
        box.setIcon(QMessageBox.Information)
        box.setText("macOS sta facendo girare AudioOptimizer «in quarantena», da una copia "
                    "temporanea: succede alle app scaricate da internet.")
        if vera:
            box.setInformativeText("Posso togliere la quarantena dalla cartella\n%s\ne riaprire il "
                                   "programma da lì. Gli aggiornamenti funzionano comunque."
                                   % quarantena.cartella_da_liberare(vera))
            b_si = box.addButton("Togli la quarantena e riavvia", QMessageBox.AcceptRole)
            box.addButton("Più tardi", QMessageBox.RejectRole)
            box.setDefaultButton(b_si)
            box.exec()
            if box.clickedButton() is b_si:
                if quarantena.libera_e_riavvia(vera):
                    self.close()
                else:
                    QMessageBox.warning(self, NOME_APP, "Non sono riuscito a togliere la quarantena.\n\n"
                                        + quarantena.ISTRUZIONI)
        else:
            box.setInformativeText(quarantena.ISTRUZIONI)
            box.exec()

    def _controllo_silenzioso(self):
        lavoro = Lavoro(aggiorna.controlla)
        lavoro.setAutoDelete(False)
        lavoro.segnali.finito.connect(self._esito_silenzioso)
        self.lavoro_controllo = lavoro
        self.pool.start(lavoro)

    def _esito_silenzioso(self, info):
        if aggiorna.versione_tupla(info["versione"]) > aggiorna.versione_tupla(VERSIONE):
            self.btn_aggiorna.setText("Aggiorna ●")
            self.lbl_stato.setText("È disponibile la versione %s: premi «Aggiorna» in alto a destra."
                                   % info["versione"])

    # ------------------------------------------------------------------
    # scheda Serie
    def _scheda_serie(self):
        self.cartella_serie = None
        self.uscita_serie = None
        self.file_serie = []
        self.ferma_serie = False

        self.btn_cartella = QPushButton("Scegli cartella…")
        self.btn_cartella.setObjectName("primario")
        self.lbl_cartella = _label("Nessuna cartella", "nomefile", True)
        self.lbl_cartella_info = _label("Tutti i file audio della cartella (non delle sottocartelle)", "etichetta")
        nomi = QVBoxLayout()
        nomi.setSpacing(2)
        nomi.addWidget(self.lbl_cartella)
        nomi.addWidget(self.lbl_cartella_info)
        r1 = QHBoxLayout()
        r1.addWidget(self.btn_cartella)
        r1.addSpacing(8)
        r1.addLayout(nomi, 1)

        self.btn_uscita = QPushButton("Cartella di uscita…")
        self.lbl_uscita_serie = _label("", "etichetta", True)
        self.combo_formato_serie = QComboBox()
        self.combo_formato_serie.addItem("Come l'originale", None)
        for i in range(self.combo_formato.count()):
            self.combo_formato_serie.addItem(self.combo_formato.itemText(i), self.combo_formato.itemData(i))
        r2 = QHBoxLayout()
        r2.addWidget(self.btn_uscita)
        r2.addWidget(self.lbl_uscita_serie, 1)
        r2.addWidget(_label("FORMATO", "etichetta"))
        r2.addWidget(self.combo_formato_serie)

        alto_l = QVBoxLayout()
        alto_l.setSpacing(10)
        alto_l.addLayout(r1)
        alto_l.addWidget(_separatore())
        alto_l.addLayout(r2)
        alto = _scheda(alto_l)

        self.tab_serie = QTableWidget(0, 3)
        self.tab_serie.setHorizontalHeaderLabels(["File", "Stato", "Risultato"])
        self.tab_serie.verticalHeader().setVisible(False)
        self.tab_serie.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tab_serie.setSelectionMode(QTableWidget.NoSelection)
        self.tab_serie.setShowGrid(False)
        intest = self.tab_serie.horizontalHeader()
        intest.setSectionResizeMode(0, QHeaderView.Stretch)
        intest.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        intest.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        lista = QVBoxLayout()
        lista.addWidget(_label("File da elaborare", "sezione"))
        lista.addWidget(self.tab_serie, 1)
        centro = _scheda(lista)

        self.lbl_imp_serie = _label("", "etichetta", True)
        self.barra_serie = QProgressBar()
        self.barra_serie.setRange(0, 100)
        self.barra_serie.setValue(0)
        self.barra_serie.setTextVisible(True)
        self.barra_serie.setFormat("0 di 0")
        self.btn_avvia_serie = QPushButton("Elabora tutti")
        self.btn_avvia_serie.setObjectName("primario")
        self.btn_ferma_serie = QPushButton("Ferma")
        self.btn_ferma_serie.setEnabled(False)
        r3 = QHBoxLayout()
        r3.addWidget(self.barra_serie, 1)
        r3.addWidget(self.btn_ferma_serie)
        r3.addWidget(self.btn_avvia_serie)
        basso_l = QVBoxLayout()
        basso_l.addWidget(self.lbl_imp_serie)
        basso_l.addLayout(r3)
        basso = _scheda(basso_l)

        lay = QVBoxLayout()
        lay.setContentsMargins(0, 10, 0, 0)
        lay.setSpacing(12)
        lay.addWidget(alto)
        lay.addWidget(centro, 1)
        lay.addWidget(basso)
        w = QWidget()
        w.setLayout(lay)

        self.btn_cartella.clicked.connect(self.scegli_cartella_serie)
        self.btn_uscita.clicked.connect(self.scegli_uscita_serie)
        self.btn_avvia_serie.clicked.connect(self.avvia_serie)
        self.btn_ferma_serie.clicked.connect(self._ferma_serie)
        return w

    # ------------------------------------------------------------------
    # scheda Dividi: una facciata registrata divisa in brani
    def _scheda_dividi(self):
        self.lato = None            # (audio, sr, info)
        self.lettore_lato = ascolto.Lettore()
        self.timer_lato = QTimer(self)
        self.timer_lato.setSingleShot(True)
        self.timer_lato.timeout.connect(self._ferma_ascolto_lato)

        self.btn_apri_lato = QPushButton("Apri facciata…")
        self.btn_apri_lato.setObjectName("primario")
        self.lbl_lato = _label("Nessun file", "nomefile", True)
        self.lbl_lato_info = _label("Un lato intero di disco o cassetta", "etichetta")
        nomi = QVBoxLayout()
        nomi.setSpacing(2)
        nomi.addWidget(self.lbl_lato)
        nomi.addWidget(self.lbl_lato_info)
        self.spin_pausa = QDoubleSpinBox()
        self.spin_pausa.setRange(0.5, 6.0)
        self.spin_pausa.setSingleStep(0.5)
        self.spin_pausa.setDecimals(1)
        self.spin_pausa.setSuffix(" s")
        self.spin_pausa.setValue(1.5)
        self.spin_pausa.setToolTip("Quanto deve durare il silenzio tra due brani")
        self.spin_brani = QSpinBox()
        self.spin_brani.setRange(0, 40)
        self.spin_brani.setSpecialValueText("Auto")
        self.spin_brani.setToolTip("Quanti brani ci sono sul lato, se lo sai (Auto: li conta il programma)")
        self.btn_trova = QPushButton("Trova le pause")
        r1 = QHBoxLayout()
        r1.addWidget(self.btn_apri_lato)
        r1.addSpacing(8)
        r1.addLayout(nomi, 1)
        r1.addWidget(_label("PAUSA MINIMA", "etichetta"))
        r1.addWidget(self.spin_pausa)
        r1.addSpacing(8)
        r1.addWidget(_label("BRANI", "etichetta"))
        r1.addWidget(self.spin_brani)
        r1.addSpacing(8)
        r1.addWidget(self.btn_trova)

        self.onda = FormaOnda()
        self.onda.setMinimumHeight(120)
        self.btn_aggiungi_taglio = QPushButton("＋  Aggiungi taglio")
        self.btn_aggiungi_taglio.setToolTip("Aggiunge un taglio nel punto scelto con un clic "
                                            "sulla forma d'onda")
        self.btn_togli_taglio = QPushButton("－  Togli taglio")
        self.btn_togli_taglio.setToolTip("Toglie il taglio scelto: i due brani diventano uno")
        self.btn_ascolta_taglio = QPushButton("▶  Ascolta il taglio")
        self.btn_ascolta_taglio.setCheckable(True)
        self.btn_ascolta_taglio.setToolTip("3 secondi prima e 3 dopo il taglio scelto (o dal punto scelto)")
        r2 = QHBoxLayout()
        r2.addWidget(self.btn_aggiungi_taglio)
        r2.addWidget(self.btn_togli_taglio)
        r2.addWidget(self.btn_ascolta_taglio)
        r2.addSpacing(8)
        r2.addWidget(_label("Clic: scegli un punto o un taglio. Trascina i tagli (arancio) e i bordi "
                            "(verdi) per spostarli.", "etichetta", True), 1)
        alto_l = QVBoxLayout()
        alto_l.setSpacing(10)
        alto_l.addLayout(r1)
        alto_l.addWidget(self.onda, 1)
        alto_l.addLayout(r2)
        alto = _scheda(alto_l)

        self.tab_brani = QTableWidget(0, 4)
        self.tab_brani.setHorizontalHeaderLabels(["N°", "Titolo", "Inizio", "Durata"])
        self.tab_brani.verticalHeader().setVisible(False)
        self.tab_brani.setShowGrid(False)
        self.tab_brani.setSelectionBehavior(QTableWidget.SelectRows)
        self.tab_brani.setSelectionMode(QTableWidget.SingleSelection)
        intest = self.tab_brani.horizontalHeader()
        intest.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        intest.setSectionResizeMode(1, QHeaderView.Stretch)
        intest.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        intest.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        lista = QVBoxLayout()
        lista.addWidget(_label("Brani (doppio clic sul titolo per scriverlo)", "sezione"))
        lista.addWidget(self.tab_brani, 1)
        centro = _scheda(lista)

        self.edit_artista = QLineEdit()
        self.edit_artista.setPlaceholderText("Artista (tag)")
        self.edit_album = QLineEdit()
        self.edit_album.setPlaceholderText("Album (tag)")
        self.combo_formato_lato = QComboBox()
        self.combo_formato_lato.setToolTip("Formato dei brani salvati")
        for i in range(self.combo_formato.count()):
            self.combo_formato_lato.addItem(self.combo_formato.itemText(i), self.combo_formato.itemData(i))
        k = self.combo_formato_lato.findData("flac24")
        self.combo_formato_lato.setCurrentIndex(max(0, k))
        self.chk_applica_lato = QCheckBox("Applica le regolazioni")
        self.chk_applica_lato.setChecked(True)
        self.chk_applica_lato.setToolTip("Restauro, EQ, stereo, calore, ambienza e volume, sul lato intero "
                                         "prima di dividerlo (il volume resta uguale per tutti i brani)")
        self.barra_lato = QProgressBar()
        self.barra_lato.setRange(0, 100)
        self.barra_lato.setTextVisible(True)
        self.barra_lato.setFormat("")
        self.btn_salva_brani = QPushButton("Salva i brani…")
        self.btn_salva_brani.setObjectName("primario")
        destra = QVBoxLayout()
        destra.setSpacing(8)
        destra.addWidget(self.edit_artista)
        destra.addWidget(self.edit_album)
        destra.addWidget(self.combo_formato_lato)
        destra.addWidget(self.chk_applica_lato)
        destra.addStretch(1)
        destra.addWidget(self.barra_lato)
        destra.addWidget(self.btn_salva_brani)
        lato_destro = _scheda(destra)
        lato_destro.setFixedWidth(300)

        basso = QHBoxLayout()
        basso.setSpacing(12)
        basso.addWidget(centro, 1)
        basso.addWidget(lato_destro)
        lay = QVBoxLayout()
        lay.setContentsMargins(0, 10, 0, 0)
        lay.setSpacing(12)
        lay.addWidget(alto, 3)
        lay.addLayout(basso, 2)
        self.tab_brani.setMinimumHeight(90)
        w = QWidget()
        w.setLayout(lay)

        self.btn_apri_lato.clicked.connect(self.apri_lato)
        self.btn_trova.clicked.connect(self.trova_pause)
        self.btn_aggiungi_taglio.clicked.connect(self.aggiungi_taglio)
        self.btn_togli_taglio.clicked.connect(self.togli_taglio)
        self.btn_ascolta_taglio.toggled.connect(self._ascolta_taglio)
        self.btn_salva_brani.clicked.connect(self.salva_brani)
        self.onda.cambiato.connect(self._aggiorna_brani)
        self.onda.selezione.connect(lambda _i: self._abilita_dividi())
        self.onda.cursore_mosso.connect(lambda _c: self._abilita_dividi())
        self._abilita_dividi()
        return w

    def _abilita_dividi(self):
        c = self.lato is not None
        libero = self.lavoro is None
        self.btn_trova.setEnabled(c and libero)
        self.btn_aggiungi_taglio.setEnabled(c and self.onda.cursore is not None)
        self.btn_togli_taglio.setEnabled(c and self.onda.scelto >= 0)
        self.btn_ascolta_taglio.setEnabled(c and (self.onda.scelto >= 0 or self.onda.cursore is not None))
        self.btn_salva_brani.setEnabled(c and libero)

    def apri_lato(self):
        cartella = self.imp.cartella("apri")
        percorso, _ = QFileDialog.getOpenFileName(self, "Apri la registrazione di una facciata",
                                                  cartella, self._filtro_audio())
        if not percorso:
            return
        self.imp.ricorda_cartella("apri", percorso)
        self._occupato("Lettura della facciata…")
        self._avvia(Lavoro(self._leggi_e_dividi, percorso, self.spin_pausa.value(), self.spin_brani.value()),
                    self._lato_aperto)

    @staticmethod
    def _leggi_e_dividi(percorso, pausa, brani):
        audio, sr, info = audio_io.leggi(percorso)
        return audio, sr, info, dividi.trova(audio, sr, pausa, brani)

    def _lato_aperto(self, risultato):
        audio, sr, info, (inizio, fine, tagli) = risultato
        self._ferma_ascolto_lato()
        self.lato = (audio, sr, info)
        self.lbl_lato.setText(os.path.basename(info["percorso"]))
        self.lbl_lato_info.setText("%s  ·  %d Hz" % (_durata(len(audio) / sr), sr))
        self.onda.imposta_audio(audio, sr)
        self.onda.imposta_tagli(inizio, fine, tagli)
        self.tab_brani.setRowCount(0)
        self._aggiorna_brani()
        self._libero("Trovati %d brani: controlla i tagli e scrivi i titoli." % (len(tagli) + 1))

    def trova_pause(self):
        if self.lato is None:
            return
        audio, sr, _ = self.lato
        inizio, fine, tagli = dividi.trova(audio, sr, self.spin_pausa.value(), self.spin_brani.value())
        self.onda.imposta_tagli(inizio, fine, tagli)
        self._aggiorna_brani()
        self.lbl_stato.setText("Trovati %d brani." % (len(tagli) + 1))

    def aggiungi_taglio(self):
        c = self.onda.cursore
        if c is None or not (self.onda.inizio < c < self.onda.fine):
            return
        tagli = sorted(self.onda.tagli + [c])
        titoli = self._titoli()
        titoli.insert(tagli.index(c) + 1, "")      # il brano nuovo, senza titolo
        self.onda.imposta_tagli(self.onda.inizio, self.onda.fine, tagli)
        self.onda.scelto = tagli.index(c)
        self.onda.cursore = None
        self.onda.update()
        self._aggiorna_brani(titoli)

    def togli_taglio(self):
        i = self.onda.scelto
        if i < 0:
            return
        tagli = list(self.onda.tagli)
        del tagli[i]
        # i titoli dei brani dopo quello unito scalano di uno
        titoli = self._titoli()
        if i + 1 < len(titoli):
            del titoli[i + 1]
        self.onda.imposta_tagli(self.onda.inizio, self.onda.fine, tagli)
        self._aggiorna_brani(titoli)

    def _titoli(self):
        out = []
        for r in range(self.tab_brani.rowCount()):
            it = self.tab_brani.item(r, 1)
            out.append(it.text() if it else "")
        return out

    def _aggiorna_brani(self, titoli=None):
        if self.lato is None:
            return
        _, sr, _ = self.lato
        titoli = self._titoli() if titoli is None else titoli
        brani = dividi.tratti(self.onda.inizio, self.onda.fine, self.onda.tagli)
        self.tab_brani.setRowCount(len(brani))
        for r, (a, b) in enumerate(brani):
            celle = ["%d" % (r + 1), titoli[r] if r < len(titoli) else "",
                     _durata(a / sr), _durata((b - a) / sr)]
            for k, testo in enumerate(celle):
                it = QTableWidgetItem(testo)
                if k != 1:
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if k in (0, 2, 3):
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.tab_brani.setItem(r, k, it)
        self._abilita_dividi()

    def _ascolta_taglio(self, acceso):
        if not acceso:
            self._ferma_ascolto_lato()
            return
        audio, sr, _ = self.lato
        punto = self.onda.tagli[self.onda.scelto] if self.onda.scelto >= 0 else self.onda.cursore
        a = max(0, punto - 3 * sr)
        b = min(len(audio), punto + 3 * sr)
        if self.btn_play.isChecked():
            self.btn_play.setChecked(False)       # ferma l'ascolto A/B
        self.lettore_lato.carica(sr, a=audio[a:b], b=audio[a:b])
        self.lettore_lato.scegli("A")
        self.lettore_lato.pos = 0
        try:
            self.lettore_lato.avvia()
        except ascolto.ErroreAscolto as e:
            self.btn_ascolta_taglio.setChecked(False)
            QMessageBox.critical(self, NOME_APP, str(e))
            return
        self.btn_ascolta_taglio.setText("■  Ferma")
        self.timer_lato.start(int(1000 * (b - a) / sr) + 100)

    def _ferma_ascolto_lato(self):
        self.lettore_lato.ferma()
        self.timer_lato.stop()
        self.btn_ascolta_taglio.blockSignals(True)
        self.btn_ascolta_taglio.setChecked(False)
        self.btn_ascolta_taglio.blockSignals(False)
        self.btn_ascolta_taglio.setText("▶  Ascolta il taglio")

    def salva_brani(self):
        if self.lato is None:
            return
        audio, sr, info = self.lato
        cartella = QFileDialog.getExistingDirectory(self, "Cartella dove salvare i brani",
                                                    self.imp.cartella("salva"))
        if not cartella:
            return
        self._ferma_ascolto_lato()
        brani = dividi.tratti(self.onda.inizio, self.onda.fine, self.onda.tagli)
        titoli = self._titoli()
        k = self.combo_formato_lato.currentData()
        est = audio_io.FORMATI[k][1]
        file = [os.path.join(cartella, dividi.nome_file(i + 1, titoli[i] if i < len(titoli) else "", est))
                for i in range(len(brani))]
        esistenti = [f for f in file if os.path.exists(f)]
        if esistenti and QMessageBox.question(
                self, NOME_APP, "%d file con lo stesso nome esistono già nella cartella. Sostituirli?"
                % len(esistenti)) != QMessageBox.Yes:
            return
        tag = {"artist": self.edit_artista.text().strip(), "album": self.edit_album.text().strip()}
        applica = self.chk_applica_lato.isChecked()
        imp = dict(self._impostazioni(), uscita_float=(k == "wav32f"))
        self._occupato("Divisione in brani…")
        self.barra_lato.setValue(0)
        lavoro = Lavoro(self._dividi_e_scrivi, audio, sr, brani, file, titoli, tag, k,
                        self.profilo if applica else None, imp if applica else None)
        lavoro.args += (lavoro.segnali.progresso.emit,)
        lavoro.segnali.progresso.connect(self._progresso_lato)
        lavoro.segnali.errore.connect(lambda _m: self.barra_lato.setFormat(""))
        self._avvia(lavoro, self._brani_salvati)

    def _progresso_lato(self, fase, percento):
        self.barra_lato.setValue(percento)
        self.barra_lato.setFormat("%s  %d%%" % (fase, percento))

    @staticmethod
    def _dividi_e_scrivi(audio, sr, brani, file, titoli, tag, formato, profilo, imp, richiamo):
        quota_elab = 0.0
        if imp is not None:
            # tutto il lato insieme: restauro su tutto il disco, volume uguale per tutti i brani
            quota_elab = 0.6
            richiamo("Analisi del lato…", 0)
            p_lato = analisi.analizza(audio, sr, "lato")
            fasi = catena.fasi_attive(imp, profilo, p_lato)
            av = catena.Avanzamento(fasi, lambda f, pc: richiamo(f + "…", int(pc * quota_elab)))
            audio, _ = catena.elabora(audio, sr, profilo, p_lato, imp, av)
        n = len(brani)
        for i, (a, b) in enumerate(brani):
            richiamo("Brano %d di %d" % (i + 1, n), int(100 * (quota_elab + (1 - quota_elab) * i / n)))
            t = dict(tag, title=titoli[i] if i < len(titoli) and titoli[i] else "Brano %d" % (i + 1),
                     track="%d/%d" % (i + 1, n))
            audio_io.scrivi(file[i], dividi.taglia(audio, sr, a, b), sr, formato, tag=t)
        richiamo("Fatto", 100)
        return file

    def _brani_salvati(self, file):
        self.barra_lato.setValue(100)
        self.barra_lato.setFormat("%d brani salvati" % len(file))
        cartella = os.path.dirname(file[0]) if file else ""
        self.imp.ricorda_cartella("salva", os.path.join(cartella, "x"))
        self._libero("%d brani salvati in %s" % (len(file), cartella))

    def _riassunto_impostazioni(self):
        imp = self._impostazioni()
        if self.profilo is None:
            return ("Nessun riferimento: si applicano solo volume e limiter "
                    "(tetto %.1f dBTP)." % imp["tetto_db"])
        parti = ["riferimento «%s»" % (self.profilo.get("brano") or "profilo")]
        parti.append("EQ %d%% (%s)" % (imp["eq_quantita"] * 100,
                                       eq_match.DETTAGLI[imp["eq_dettaglio"]][0].lower())
                     if imp["eq_attivo"] else "EQ spento")
        parti.append("stereo %d%% (%s%s)" % (imp["stereo_quantita"] * 100,
                                              {"fine": "fine", "eq": "EQ lati"}.get(
                                                  imp["stereo_precisione"], "bande"),
                                              ", bassi in mono" if imp["bassi_mono"] else "")
                     if imp["stereo_attivo"] else "stereo spento")
        parti.append("calore %d%% (%s)" % (imp["calore_quantita"] * 100,
                                            calore.CARATTERI[imp["calore_carattere"]].lower())
                     if imp["calore_attivo"] else "calore spento")
        ob = catena.lufs_obiettivo(imp, self.profilo)
        parti.append("volume %s" % ("invariato" if ob is None else "%.1f LUFS" % ob))
        if imp["limiter"]:
            parti.append("tetto %.1f dBTP" % imp["tetto_db"])
            if imp["non_schiacciare"] and ob is not None:
                parti.append("senza schiacciare")
        else:
            parti.append("limiter spento")
        return "Impostazioni della scheda Elabora: " + ", ".join(parti) + "."

    def _aggiorna_serie(self):
        self.lbl_imp_serie.setText(self._riassunto_impostazioni())
        pronto = bool(self.file_serie) and self.uscita_serie is not None
        if not self.btn_ferma_serie.isEnabled():
            self.btn_avvia_serie.setEnabled(pronto)

    def scegli_cartella_serie(self):
        cartella = QFileDialog.getExistingDirectory(self, "Cartella con i file da elaborare",
                                                    self.imp.cartella("serie"))
        if not cartella:
            return
        self.imp.ricorda_cartella("serie", cartella)
        self.cartella_serie = cartella
        self.file_serie = serie.trova_file(cartella)
        self.lbl_cartella.setText(cartella)
        self.lbl_cartella_info.setText("%d file audio trovati" % len(self.file_serie))
        if self.uscita_serie is None or not self.uscita_serie_scelta:
            self.uscita_serie = os.path.join(cartella, "AudioOptimizer")
            self.uscita_serie_scelta = False
        self.lbl_uscita_serie.setText(self.uscita_serie)
        self.tab_serie.setRowCount(len(self.file_serie))
        for i, p in enumerate(self.file_serie):
            self.tab_serie.setItem(i, 0, QTableWidgetItem(os.path.basename(p)))
            self.tab_serie.setItem(i, 1, QTableWidgetItem("in attesa"))
            self.tab_serie.setItem(i, 2, QTableWidgetItem(""))
        self._barra_serie(0, 0)
        self._aggiorna_serie()

    def scegli_uscita_serie(self):
        cartella = QFileDialog.getExistingDirectory(self, "Cartella dove salvare i file elaborati",
                                                    self.uscita_serie or "")
        if cartella:
            self.imp.ricorda_cartella("serie_uscita", cartella)
            self.uscita_serie = cartella
            self.uscita_serie_scelta = True
            self.lbl_uscita_serie.setText(cartella)
            self._aggiorna_serie()

    def avvia_serie(self):
        if not self.file_serie or self.uscita_serie is None:
            return
        self.ferma_serie = False
        self.btn_avvia_serie.setEnabled(False)
        self.btn_ferma_serie.setEnabled(True)
        for b in (self.btn_cartella, self.btn_uscita, self.btn_apri, self.btn_salva,
                  self.btn_analizza, self.btn_apri_profilo):
            b.setEnabled(False)
        for i in range(self.tab_serie.rowCount()):
            self.tab_serie.item(i, 1).setText("in attesa")
            self.tab_serie.item(i, 2).setText("")
        self._barra_serie(0, 0)
        imp_serie = dict(self._impostazioni(),
                         suffisso_nome=serie.SUFFISSO if self.imp.get("aggiungi_suffisso") else "")
        lavoro = LavoroSerie(list(self.file_serie), self.uscita_serie, self.profilo,
                             imp_serie, self.combo_formato_serie.currentData(),
                             lambda: self.ferma_serie)
        lavoro.setAutoDelete(False)
        lavoro.segnali.passo.connect(self._passo_serie)
        lavoro.segnali.percento.connect(self._percento_serie)
        lavoro.segnali.finito.connect(self._fine_serie)
        lavoro.segnali.errore.connect(self._fine_serie_errore)
        self.lavoro_serie = lavoro
        self.lbl_stato.setText("Elaborazione in serie…")
        self.pool.start(lavoro)

    def _ferma_serie(self):
        self.ferma_serie = True
        self.btn_ferma_serie.setEnabled(False)
        self.lbl_stato.setText("Mi fermo dopo il file in corso…")

    def _passo_serie(self, i, totale, _percorso, stato, testo):
        c = tema.colori()
        it = self.tab_serie.item(i, 1)
        it.setText(stato)
        colore = {"fatto": c["verde"], "errore": c["rosso"], "in corso": c["accento"]}.get(stato)
        if colore:
            it.setForeground(QColor(colore))
        self.tab_serie.item(i, 2).setText(testo)
        self.tab_serie.item(i, 2).setToolTip(testo)
        if stato in ("fatto", "errore"):
            self._barra_serie(i + 1, 0)
        else:
            self.tab_serie.scrollToItem(it)

    def _percento_serie(self, i, fase, percento):
        self.tab_serie.item(i, 1).setText("%d%%" % percento)
        self.tab_serie.item(i, 2).setText(fase + "…")
        self._barra_serie(i, percento)

    def _barra_serie(self, fatti, percento_in_corso):
        """Barra della Serie: file finiti più la parte del file in corso."""
        totale = max(1, len(self.file_serie))
        self.barra_serie.setValue(int(100 * (fatti + percento_in_corso / 100.0) / totale))
        testo = "%d di %d" % (fatti, len(self.file_serie))
        if percento_in_corso:
            testo += "  ·  file in corso %d%%" % percento_in_corso
        self.barra_serie.setFormat(testo)

    def _fine_serie(self, risultati):
        self.lavoro_serie = None
        fatti = sum(1 for r in risultati if r[1])
        errori = sum(1 for r in risultati if not r[1])
        self.btn_ferma_serie.setEnabled(False)
        self._libero("")
        self.btn_cartella.setEnabled(True)
        self.btn_uscita.setEnabled(True)
        self._aggiorna_serie()
        testo = "Serie finita: %d file elaborati" % fatti
        if errori:
            testo += ", %d con errori" % errori
        if len(risultati) < len(self.file_serie):
            testo += " (fermata prima della fine)"
        self.lbl_stato.setText(testo + "  ·  " + self.uscita_serie)

    def _fine_serie_errore(self, messaggio):
        self._fine_serie([])
        QMessageBox.critical(self, NOME_APP, messaggio)

    # ------------------------------------------------------------------
    # lavori in secondo piano
    def _pulsanti(self):
        return [self.btn_analizza, self.btn_salva_profilo, self.btn_apri_profilo,
                self.btn_apri, self.btn_salva, self.btn_apri_lato, self.btn_trova, self.btn_salva_brani]

    def _occupato(self, testo):
        self.lbl_stato.setText(testo)
        for b in self._pulsanti():
            b.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)

    def _avvia(self, lavoro, quando_finito):
        lavoro.setAutoDelete(False)
        lavoro.segnali.finito.connect(quando_finito)
        lavoro.segnali.errore.connect(self._errore)
        self.lavoro = lavoro
        self.pool.start(lavoro)

    def _libero(self, testo=""):
        if self.lavoro is not None:
            QApplication.restoreOverrideCursor()
        self.lavoro = None
        self.lbl_stato.setText(testo)
        self.btn_analizza.setEnabled(True)
        self.btn_apri_profilo.setEnabled(True)
        self.btn_salva_profilo.setEnabled(self.profilo is not None)
        self.btn_apri.setEnabled(True)
        self.btn_salva.setEnabled(self.audio is not None)
        self.btn_apri_lato.setEnabled(True)
        self._abilita_dividi()
        self._aggiorna_avviso()

    def _errore(self, messaggio):
        self._libero("")
        QMessageBox.critical(self, NOME_APP, messaggio)

    def _filtro_audio(self):
        return "File audio (%s);;Tutti i file (*)" % " ".join(
            "*" + e for e in audio_io.ESTENSIONI_INGRESSO
        )

    def aggiorna_tema(self):
        for w in (self.grafico_rif, self.grafico_el, self.grafico_corr, self.barre):
            w.update()
        if self.profilo:
            self._mostra_profilo()
        self._aggiorna_anteprima()

    # ------------------------------------------------------------------
    # Riferimento
    def analizza_riferimento(self):
        percorso, _ = QFileDialog.getOpenFileName(
            self, "Brano di riferimento", self.imp.cartella("riferimento"), self._filtro_audio()
        )
        if not percorso:
            return
        self.imp.ricorda_cartella("riferimento", percorso)
        self.percorso_riferimento = percorso
        self._occupato("Analisi del riferimento in corso…")
        self._avvia(Lavoro(self._esegui_analisi, percorso), self._analizzato)

    @staticmethod
    def _esegui_analisi(percorso):
        audio, sr, _ = audio_io.leggi(percorso)
        return analisi.analizza(audio, sr, os.path.basename(percorso))

    def _analizzato(self, profilo):
        self.profilo = profilo
        self._mostra_profilo()
        self._aggiorna_anteprima()
        self._aggiorna_volume()
        self._aggiorna_stereo()
        self._ricorda_profilo()
        self._libero("Analisi completata. Salva il profilo per riusarlo, poi passa a Elabora.")

    def _mostra_profilo(self):
        p = self.profilo
        c = tema.colori()
        self.lbl_rif_brano.setText(p.get("brano") or "Profilo senza nome")
        self.lbl_rif_dettagli.setText("%s  ·  %d Hz  ·  %s canali" % (
            _durata(p.get("durata")), p.get("frequenza_campionamento", 0), p.get("canali", "?")))
        self.d_lufs.imposta(_db_testo(p.get("lufs"), "LUFS"))
        self.d_tp.imposta(_db_testo(p.get("true_peak_db"), "dBTP"))
        self.d_crest.imposta(_db_testo(p.get("crest_db")))
        corr = p.get("correlazione")
        self.d_corr.imposta("-" if corr is None else "%.2f" % (round(corr, 2) + 0.0))
        a = p.get("parte_analizzata")
        pf = p.get("parte_forte")
        if a is None:
            testo = ""
        elif pf is None:
            testo = ("Analizzato il %d%% del brano. Profilo di una versione precedente: "
                     "rianalizza il riferimento per usare le parti forti." % round(a * 100))
        else:
            testo = ("Analizzato il %d%% del brano (il silenzio non conta); EQ e stereo "
                     "sulle parti forti: %d%%" % (round(a * 100), round(pf * 100)))
        self.lbl_rif_analizzata.setText(testo)
        f = p["frequenze"]
        mid = analisi.dato(p, "mid_db")
        zero = eq_match.normalizza(f, mid)
        side = [s - (m - z) for s, m, z in zip(analisi.dato(p, "side_db"), mid, zero)]
        self.grafico_rif.imposta(f, [
            {"nome": "Mid (centro)", "colore": c["accento"], "valori": list(zero)},
            {"nome": "Side (lati)", "colore": c["arancio"], "valori": side},
        ])
        self.barre.imposta([(_etichetta_banda(b), b["larghezza"])
                            for b in (analisi.dato(p, "bande_stereo") if "bande_stereo" in p else [])])

    def salva_profilo(self):
        if not self.profilo:
            return
        if self.percorso_riferimento:
            proposto = analisi.nome_profilo_proposto(self.percorso_riferimento)
        else:
            proposto = "profilo.profilo.json"
        if self.imp.cartella("profili"):
            proposto = os.path.join(self.imp.cartella("profili"), os.path.basename(proposto))
        percorso, _ = QFileDialog.getSaveFileName(
            self, "Salva profilo", proposto, "Profilo AudioOptimizer (*.profilo.json)"
        )
        if not percorso:
            return
        self.imp.ricorda_cartella("profili", percorso)
        if not percorso.lower().endswith(".json"):
            percorso += ".profilo.json"
        try:
            analisi.salva_profilo(self.profilo, percorso, VERSIONE)
        except OSError as e:
            QMessageBox.critical(self, NOME_APP, "Salvataggio non riuscito:\n%s" % e)
            return
        self._libero("Profilo salvato: %s" % percorso)

    def apri_profilo(self):
        percorso, _ = QFileDialog.getOpenFileName(
            self, "Apri profilo", self.imp.cartella("profili"),
            "Profilo AudioOptimizer (*.profilo.json *.json)"
        )
        if not percorso:
            return
        self.imp.ricorda_cartella("profili", percorso)
        try:
            self.profilo = analisi.apri_profilo(percorso)
        except (OSError, ValueError) as e:
            QMessageBox.critical(self, NOME_APP, str(e))
            return
        self.percorso_riferimento = None
        self._mostra_profilo()
        self._aggiorna_anteprima()
        self._aggiorna_volume()
        self._aggiorna_stereo()
        self._ricorda_profilo()
        self._libero("Profilo aperto: %s" % percorso)

    # ------------------------------------------------------------------
    # Elabora
    def _dettaglio(self):
        return _scelta(self.gruppo_dettaglio, "medio")

    def _impostazioni(self):
        return catena.impostazioni(
            restauro_attivo=self.int_restauro.isChecked(),
            declick_sensibilita=_scelta(self.gruppo_declick, "media"),
            antirumble=self.chk_antirumble.isChecked(),
            decrackle_quantita=self.cursore_crepitio.value() / 100.0,
            dehiss_quantita=self.cursore_fruscio.value() / 100.0,
            eq_attivo=self.int_eq.isChecked(),
            stereo_attivo=self.int_stereo.isChecked(),
            calore_attivo=self.int_calore.isChecked(),
            ambienza_attivo=self.int_ambienza.isChecked(),
            bilancia_lr=self.chk_bilancia.isChecked(),
            deesser_attivo=self.int_deesser.isChecked(),
            deesser_db=float(self.cursore_deesser.value()),
            deesser_frequenza=_scelta(self.gruppo_deesser, "auto"),
            ambienza_quantita=self.cursore_ambienza.value() / 100.0,
            ambienza_tipo=_scelta(self.gruppo_ambienza, "stanza"),
            eq_quantita=self._quantita(),
            eq_dettaglio=self._dettaglio(),
            stereo_quantita=self.cursore_stereo.value() / 100.0,
            bassi_mono=self.chk_bassi_mono.isChecked(),
            stereo_precisione=_scelta(self.gruppo_precisione, "bande"),
            calore_quantita=self.cursore_calore.value() / 100.0,
            calore_carattere=_scelta(self.gruppo_calore, "nastro"),
            volume=_scelta(self.gruppo_volume, "riferimento"),
            lufs_scelto=self.spin_lufs.value(),
            tetto_db=self.combo_tetto.currentData(),
            non_schiacciare=self.chk_non_schiacciare.isChecked(),
            limiter=self.int_limiter.isChecked(),
            uscita_float=self.combo_formato.currentData() == "wav32f",
        )

    def _stereo_mosso(self, v):
        self.lbl_stereo.setText("%d%%" % v)
        self._aggiorna_stereo()

    def _aggiorna_stereo(self):
        self._programma_b()
        pf = self.profilo_file
        if pf is None:
            self.barre_confronto.imposta([])
            self.lbl_stereo_nota.setText("")
            return
        imp = self._impostazioni()
        lati = catena.correzione_lati(imp, self.profilo, pf)
        g = lati[2] if lati is not None else None
        forti = analisi.usa_forti(self.profilo, pf) if self.profilo else True
        bande = analisi.dato(pf, "bande_stereo", forti)
        ris = stereo.risultato_bande(bande, g) if g is not None else bande
        bande_rif = analisi.dato(self.profilo, "bande_stereo", forti) if self.profilo else []
        rif = {(b["da"], b["a"]): b["larghezza"] for b in bande_rif}
        self.barre_confronto.imposta([
            (_etichetta_banda(b), b["larghezza"], r["larghezza"], rif.get((b["da"], b["a"])))
            for b, r in zip(bande, ris)])
        if pf.get("canali", 2) < 2 or max(b["larghezza"] for b in bande) < stereo.QUASI_MONO:
            nota = "Il file è mono: non c'è stereo da regolare."
        elif self.profilo is None:
            nota = "Serve un riferimento per regolare la larghezza."
        elif lati is not None and float(max(lati[1])) >= stereo.LIMITE_SU_DB * imp["stereo_quantita"] - 0.01 \
                and imp["stereo_quantita"] > 0:
            nota = "In alcuni punti la larghezza è al massimo consentito (+8 dB ai lati)."
        else:
            nota = ""
        self.lbl_stereo_nota.setText(nota)

    def _aggiorna_volume(self):
        imp = self._impostazioni()
        ha_rif = self.profilo is not None and self.profilo.get("lufs") is not None
        for b in self.gruppo_volume.buttons():
            if b.property("chiave") == "riferimento":
                b.setToolTip("Stesso LUFS del brano di riferimento" if ha_rif else
                             "Serve un riferimento: finché manca, il volume resta invariato")
        self.spin_lufs.setEnabled(imp["volume"] == "scelto")
        self.chk_non_schiacciare.setEnabled(imp["limiter"])
        self._programma_b()
        obiettivo = catena.lufs_obiettivo(imp, self.profilo)
        if obiettivo is None:
            att = self.profilo_file.get("lufs") if self.profilo_file else None
            testo = ("Nessun riferimento: " if imp["volume"] == "riferimento" else "") + \
                "Volume invariato%s, picchi sotto %.1f dBTP." % (
                " (%.1f LUFS)" % att if att is not None else "", imp["tetto_db"])
        else:
            testo = "In uscita: circa %.1f LUFS, picchi sotto %.1f dBTP." % (obiettivo, imp["tetto_db"])
            if imp["volume"] == "riferimento":
                testo = "Come il riferimento. " + testo
        if not imp["limiter"]:
            if obiettivo is None:
                testo = "Limiter spento: volume invariato, picchi non toccati."
            elif imp["uscita_float"]:
                testo = ("Limiter spento: %.1f LUFS esatti (WAV 32 bit float, i picchi possono "
                         "superare 0 dB)." % obiettivo)
            else:
                testo = ("Limiter spento: fino a %.1f LUFS, meno se i picchi superano il tetto "
                         "(per il volume esatto salva in WAV 32 bit float)." % obiettivo)
        self.lbl_uscita.setText(testo)

    def _quantita(self):
        return self.cursore.value() / 100.0

    def _cursore_mosso(self, v):
        self.lbl_percento.setText("%d%%" % v)
        self._aggiorna_anteprima()

    def _aggiorna_controlli(self):
        if self.profilo_file is None:
            self.lbl_controlli.hide()
            return
        lista = controlli.avvisi(self.profilo_file, self.profilo)
        if lista:
            self.lbl_controlli.setText("\n".join("⚠  " + t for _, t in lista))
            self.lbl_controlli.show()
        else:
            self.lbl_controlli.hide()

    def _aggiorna_avviso(self):
        if self.profilo is None:
            self.lbl_avviso.setText("Nessun riferimento caricato: niente EQ match, solo volume e limiter. "
                                    "Analizza un brano o apri un profilo nella scheda Riferimento.")
            self.lbl_avviso.show()
        else:
            self.lbl_avviso.hide()
        self._aggiorna_controlli()
        attivo = self.profilo is not None and self.int_eq.isChecked()
        self.cursore.setEnabled(attivo)
        self.lbl_percento.setEnabled(attivo)
        for b in self.gruppo_dettaglio.buttons():
            b.setEnabled(attivo)
        st = self.int_stereo.isChecked()
        for w in [self.cursore_stereo, self.lbl_stereo, self.chk_bassi_mono, self.barre_confronto] + \
                list(self.gruppo_precisione.buttons()):
            w.setEnabled(st)
        ca = self.int_calore.isChecked()
        for w in [self.cursore_calore, self.lbl_calore] + list(self.gruppo_calore.buttons()):
            w.setEnabled(ca)
        de = self.int_deesser.isChecked()
        for w in [self.cursore_deesser, self.lbl_deesser] + list(self.gruppo_deesser.buttons()):
            w.setEnabled(de)
        am = self.int_ambienza.isChecked()
        for w in [self.cursore_ambienza, self.lbl_ambienza] + list(self.gruppo_ambienza.buttons()):
            w.setEnabled(am)
        for b in list(self.gruppo_declick.buttons()) + [self.chk_antirumble, self.cursore_crepitio,
                                                        self.lbl_crepitio, self.cursore_fruscio,
                                                        self.lbl_fruscio]:
            b.setEnabled(self.int_restauro.isChecked())
        self._aggiorna_volume()

    def _aggiorna_anteprima(self):
        self._programma_b()
        c = tema.colori()
        if self.profilo_file is None:
            self.grafico_el.svuota()
            self.grafico_corr.svuota()
            return
        pf = self.profilo_file
        if self.profilo is None:
            f = pf["frequenze"]
            self.grafico_el.imposta(f, [{"nome": "File", "colore": c["grigio_curva"],
                                         "valori": list(eq_match.normalizza(f, analisi.dato(pf, "mid_db")))}])
            self.grafico_corr.svuota()
            return
        quanto = self._quantita() if self.int_eq.isChecked() else 0.0
        f, d, rif, fil = eq_match.correzione(self.profilo, pf, self._dettaglio(), quanto)
        self.grafico_el.imposta(f, [
            {"nome": "Riferimento", "colore": c["accento"], "valori": list(rif)},
            {"nome": "Originale", "colore": c["grigio_curva"], "valori": list(fil),
             "tratteggio": True, "spessore": 1.6},
            {"nome": "Risultato", "colore": c["arancio"], "valori": list(fil + d)},
        ])
        self.grafico_corr.imposta(f, list(d))
        if _scelta(self.gruppo_precisione, "bande") == "eq":
            self._aggiorna_stereo()   # l'EQ dei lati dipende da quello generale

    # ------------------------------------------------------------------
    # ascolto A/B
    def _abilita_ascolto(self):
        c_e = self.audio is not None
        for w in [self.btn_play, self.cursore_estratto, self.chk_stesso_volume, self.btn_forte] + \
                list(self.gruppo_ab.buttons()):
            w.setEnabled(c_e)
        self._bottone_ab("C").setEnabled(c_e and self._c_attivo())

    def _bottone_ab(self, chiave):
        for b in self.gruppo_ab.buttons():
            if b.property("chiave") == chiave:
                return b

    def _aggiorna_bilancia(self):
        if self.profilo_file is None:
            self.lbl_bilancia.setText("Apri un file per misurare i due canali.")
            return
        diff = self.profilo_file.get("sbilanciamento_db")
        testo = bilancia.descrizione(diff)
        if self.chk_bilancia.isChecked() and bilancia.da_correggere(diff):
            testo += ": corretto (%s dB a sinistra, %s dB a destra)." % (
                ("%+.1f" % (diff / 2)).replace(".", ","), ("%+.1f" % (-diff / 2)).replace(".", ","))
        elif bilancia.da_correggere(diff):
            testo += "."
        self.lbl_bilancia.setText(testo)

    def _c_attivo(self):
        """L'ascolto «C  Tolto» ha senso solo se qualcosa toglie: restauro o de-esser."""
        return self.int_restauro.isChecked() or self.int_deesser.isChecked()

    def _aggiorna_restauro(self):
        acceso = self.int_restauro.isChecked()
        if not self._c_attivo():
            self.lettore.svuota("C")
            if self.lettore.scelta == "C":
                self._bottone_ab("B").setChecked(True)
                self.lettore.scegli("B")
        if not acceso:
            self.lbl_clic.setText(TESTO_RESTAURO_SPENTO)
        else:
            self.lbl_clic.setText("Ascolta «C  Tolto» per controllare: devono sentirsi "
                                  "solo clic, crepitio e fruscio, non musica.")
        self._abilita_ascolto()
        self._programma_b()

    def _mostra_restauro(self, info):
        if self.int_deesser.isChecked() and info and "sibilanti" in info:
            self.lbl_sibilanti.setText("Estratto di 30 s: %d sibilanti abbassate. Ascolta «C  Tolto»: "
                                       "devono sentirsi solo le «sss»." % info["sibilanti"])
        if not self.int_restauro.isChecked():
            return
        if info and "clic" in info:
            self.lbl_clic.setText("Estratto di 30 s: %s riparati. Ascolta «C  Tolto»: "
                                  "devono sentirsi solo clic, crepitio e fruscio, non musica."
                                  % _clic(info["clic"]))

    def _estratto_mosso(self, v):
        self.lbl_estratto.setText(_durata(v)[:-2])
        self.timer_estratto.start()

    def _nuovo_estratto(self):
        if self.audio is None:
            return
        pezzo, self.inizio_estratto = catena.estratto(
            self.audio, self.frequenza, self.cursore_estratto.value())
        self.lbl_estratto.setText(_durata(self.inizio_estratto)[:-2])
        self.lufs_a = loudness.misura_lufs(pezzo, self.frequenza)
        self.lettore.svuota("B")
        self.lettore.carica(self.frequenza, a=pezzo)
        self._aggiorna_tempo()
        self._programma_b(subito=True)

    def _programma_b(self, subito=False):
        if self.audio is None:
            return
        self._segna_b(False)
        if subito:
            self.timer_b.stop()
            self._prepara_b()
        else:
            self.timer_b.start()

    def _segna_b(self, pronto):
        for b in self.gruppo_ab.buttons():
            if b.property("chiave") == "B":
                b.setText("B  Risultato" if pronto else "B  Preparo…")
            b.ensurePolished()  # così il carattere è quello del tema, non quello predefinito
            b.setMinimumWidth(max(118, b.fontMetrics().horizontalAdvance(b.text()) + 36))

    def _prepara_b(self):
        if self.audio is None:
            return
        self.gettone_b += 1
        gettone = self.gettone_b
        pezzo, _ = catena.estratto(self.audio, self.frequenza, self.inizio_estratto)
        lavoro = Lavoro(self._calcola_b, gettone, pezzo, self.frequenza, self.profilo,
                        self.profilo_file, self._impostazioni())
        lavoro.setAutoDelete(False)
        lavoro.segnali.finito.connect(self._b_pronto)
        lavoro.segnali.errore.connect(lambda m: self.lbl_stato.setText("Anteprima non riuscita: " + m))
        self.lavoro_b = lavoro
        self.pool.start(lavoro)

    @staticmethod
    def _calcola_b(gettone, pezzo, sr, profilo, profilo_file, imp):
        out, info = catena.elabora_anteprima(pezzo, sr, profilo, profilo_file, imp)
        return gettone, out, loudness.misura_lufs(out, sr), info

    def _b_pronto(self, risultato):
        gettone, out, lufs_b, info = risultato
        if gettone != self.gettone_b:
            return  # nel frattempo sono cambiate le impostazioni
        self.lufs_b = lufs_b
        self._mostra_limiter(info)
        self._mostra_restauro(info)
        rumore = (info or {}).get("rumore")
        if rumore is None:
            self.lettore.svuota("C")
        self.lettore.carica(self.frequenza, b=out, c=rumore)
        self._aggiorna_guadagni()
        self._segna_b(True)

    def _mostra_limiter(self, info):
        if info and info.get("limiter") is False:
            testo = "Limiter spento: i picchi non vengono toccati."
            if info.get("abbassato_db", 0) > 0.05:
                testo += "<br>In ascolto il volume è più basso di %.1f dB per non distorcere." % \
                    info["abbassato_db"]
            self.lbl_limiter.setText(testo)
            return
        if not info or "riduzione_tipica_db" not in info:
            self.lbl_limiter.setText("")
            return
        c = tema.colori()
        tip, mx = info["riduzione_tipica_db"], info["riduzione_max_db"]
        if tip <= 1.5:
            colore, giudizio = c["verde"], "trasparente"
        elif tip <= loudness.MAX_SCHIACCIO + 0.2:
            colore, giudizio = c["arancio"], "si sente un po'"
        else:
            colore, giudizio = c["rosso"], "schiaccia"
        testo = ("<span style='color:%s'>●</span> Limiter sull'estratto: −%.1f dB nei punti forti, "
                 "−%.1f dB sui picchi (%s)" % (colore, tip, mx, giudizio))
        if info.get("abbassato_db", 0) > 0.05:
            testo += "<br>Volume abbassato di %.1f dB per non schiacciare." % info["abbassato_db"]
        self.lbl_limiter.setText(testo)

    def _aggiorna_guadagni(self):
        ga = gb = 1.0
        if self.chk_stesso_volume.isChecked() and self.lufs_a is not None \
                and getattr(self, "lufs_b", None) is not None:
            diff = self.lufs_b - self.lufs_a
            if diff > 0:
                gb = 10 ** (-diff / 20)   # si abbassa il più forte
            else:
                ga = 10 ** (diff / 20)
        self.lettore.imposta_guadagni(ga, gb)

    def _play(self, acceso):
        if acceso:
            try:
                self.lettore.avvia()
            except ascolto.ErroreAscolto as e:
                self.btn_play.setChecked(False)
                QMessageBox.critical(self, NOME_APP, str(e))
                return
            self.btn_play.setText("❚❚  Pausa")
            self.timer_tempo.start()
        else:
            self.lettore.pausa()
            self.btn_play.setText("▶  Ascolta")
            self.timer_tempo.stop()
        self._aggiorna_tempo()

    def _aggiorna_tempo(self):
        self.lbl_tempo.setText("%s / %s" % (
            _durata(self.inizio_estratto + self.lettore.secondi())[:-2],
            _durata(self.inizio_estratto + self.lettore.durata())[:-2]))

    def _firma(self):
        """Ciò che decide il file salvato: brano aperto, riferimento, regolazioni e formato."""
        import json
        d = dict(self._impostazioni(), formato=self.combo_formato.currentData(),
                 riferimento=(self.profilo or {}).get("brano"),
                 brano=(self.info or {}).get("percorso"))
        return json.dumps(d, sort_keys=True, default=str)

    def _da_salvare(self):
        return self.audio is not None and self._firma() != self._firma_salvata

    def closeEvent(self, e):
        riavvia, self._riavvia = self._riavvia, False
        if self.lavoro is not None and self._dopo_salvataggio:
            e.ignore()          # salvataggio in corso: si chiude appena finisce
            return
        if self.lavoro_serie is not None:
            r = QMessageBox.question(self, NOME_APP, "È in corso una Serie: chiudendo, il lavoro si ferma "
                                     "dopo il file in corso.\n\nChiudere comunque?")
            if r != QMessageBox.Yes:
                e.ignore()
                return
            self._ferma_serie()
        if self.imp.get("chiedi_salvare") and self._da_salvare():
            box = QMessageBox(self)
            box.setWindowTitle(NOME_APP)
            box.setIcon(QMessageBox.Question)
            box.setText("Il brano «%s» non è stato salvato con le regolazioni attuali."
                        % os.path.basename(self.info["percorso"]))
            box.setInformativeText("Vuoi salvarlo prima di %s?" % ("riavviare" if riavvia else "chiudere"))
            b_salva = box.addButton("Salva…", QMessageBox.AcceptRole)
            b_no = box.addButton("Non salvare", QMessageBox.DestructiveRole)
            box.addButton("Annulla", QMessageBox.RejectRole)
            box.setDefaultButton(b_salva)
            box.exec()
            scelto = box.clickedButton()
            if scelto is b_salva:
                e.ignore()
                if self.lavoro is None and self.salva() is not False and self.lavoro is not None:
                    self._dopo_salvataggio = "riavvia" if riavvia else "chiudi"
                return
            if scelto is not b_no:
                e.ignore()
                return
        if riavvia:
            from PySide6.QtCore import QProcess
            QProcess.startDetached(sys.executable, [])
        self.lettore.chiudi()
        self.lettore_lato.chiudi()
        try:
            if self.imp.get("ricorda_regolazioni"):
                self.imp.salva_regolazioni(self._regolazioni_correnti())
        except Exception:
            pass
        super().closeEvent(e)

    def apri(self, percorso=None):
        """Apre il file da trattare: quello indicato (per esempio da VinylRecord all'avvio)
        o, se manca, quello scelto nella finestra di dialogo."""
        if not isinstance(percorso, str) or not percorso:
            percorso, _ = QFileDialog.getOpenFileName(
                self, "File da trattare", self.imp.cartella("file"), self._filtro_audio()
            )
        if not percorso:
            return
        self.imp.ricorda_cartella("file", percorso)
        self.btn_play.setChecked(False)
        self._occupato("Lettura e analisi del file…")
        self._avvia(Lavoro(self._leggi_e_analizza, percorso), self._aperto)

    @staticmethod
    def _leggi_e_analizza(percorso):
        audio, sr, info = audio_io.leggi(percorso)
        profilo = analisi.analizza(audio, sr, os.path.basename(percorso))
        profilo["inizio_forte"] = catena.inizio_piu_forte(audio, sr)
        return audio, sr, info, profilo

    def _aperto(self, risultato):
        self.audio, self.frequenza, self.info, self.profilo_file = risultato
        self._firma_salvata = None
        self._aggiorna_bilancia()
        i = self.info
        formato = i["codec"]
        senza_perdita = i["codec"].startswith("pcm_") or i["codec"] in ("flac", "alac", "wavpack", "ape")
        if i.get("bit") and senza_perdita:
            formato += " %d bit%s" % (i["bit"], " float" if i.get("float") else "")
        self.lbl_file.setText(os.path.basename(i["percorso"]))
        self.lbl_file.setToolTip(i["percorso"])
        self.lbl_file_dettagli.setText("%s  ·  %s  ·  %d Hz  ·  %s  ·  %s" % (
            formato, _durata(len(self.audio) / self.frequenza), self.frequenza,
            i["nome_canali"], _db_testo(self.profilo_file.get("lufs"), "LUFS")))
        k = audio_io.formato_simile(i)
        idx = self.combo_formato.findData(k)
        if idx >= 0:
            self.combo_formato.setCurrentIndex(idx)
        durata = len(self.audio) / self.frequenza
        massimo = max(0, int(durata - catena.DURATA_ANTEPRIMA))
        self.cursore_estratto.blockSignals(True)
        self.cursore_estratto.setRange(0, massimo)
        self.inizio_forte = min(massimo, int(round(self.profilo_file.get("inizio_forte", massimo / 3))))
        self.cursore_estratto.setValue(self.inizio_forte)
        self.cursore_estratto.blockSignals(False)
        self._nuovo_estratto()
        self._aggiorna_anteprima()
        self._aggiorna_volume()
        self._aggiorna_stereo()
        self._abilita_ascolto()
        self._libero("File pronto. Ascolta A/B, regola le impostazioni e salva.")

    def salva(self):
        if self.audio is None:
            return
        k = self.combo_formato.currentData()
        descr, est = audio_io.FORMATI[k][0], audio_io.FORMATI[k][1]
        base = os.path.splitext(self.info["percorso"])[0]
        imp = self._impostazioni()
        tratta = (self.profilo is not None and imp["eq_quantita"] > 0) or \
            catena.lufs_obiettivo(imp, self.profilo) is not None
        suffisso = ("_ottimizzato" if tratta else "_protetto") if self.imp.get("aggiungi_suffisso") else ""
        proposto = base + suffisso + est
        if self.imp.cartella("salva"):
            proposto = os.path.join(self.imp.cartella("salva"), os.path.basename(proposto))
        if os.path.abspath(proposto) == os.path.abspath(self.info["percorso"]):
            proposto = base + "_ottimizzato" + est     # mai proporre di sovrascrivere l'originale
        percorso, _ = QFileDialog.getSaveFileName(
            self, "Salva come", proposto, "%s (*%s)" % (descr, est)
        )
        if not percorso:
            return False
        self.imp.ricorda_cartella("salva", percorso)
        if not percorso.lower().endswith(est):
            percorso += est
        if os.path.abspath(percorso) == os.path.abspath(self.info["percorso"]):
            QMessageBox.warning(self, NOME_APP, "Scegli un nome diverso dal file originale.")
            return False
        self._firma_in_corso = self._firma()
        self._occupato("Elaborazione e salvataggio…")
        lavoro = Lavoro(self._elabora_e_scrivi, percorso, self.audio, self.frequenza, k,
                        self.info["percorso"], self.profilo, self.profilo_file, self._impostazioni())
        lavoro.args += (lavoro.segnali.progresso.emit,)
        lavoro.segnali.progresso.connect(self._progresso_salva)
        lavoro.segnali.errore.connect(lambda _m: (self._mostra_barra_salva(False),
                                                  setattr(self, "_dopo_salvataggio", None)))
        self._mostra_barra_salva(True)
        self._avvia(lavoro, self._salvato)

    def _mostra_barra_salva(self, si):
        if si:
            self.barra_salva.setMinimumHeight(self.btn_salva.height())
            self.barra_salva.setValue(0)
            self.barra_salva.setFormat("Preparo…")
        self.btn_salva.setVisible(not si)
        self.barra_salva.setVisible(si)

    def _progresso_salva(self, fase, percento):
        self.barra_salva.setValue(percento)
        self.barra_salva.setFormat("%s…  %d%%" % (fase, percento))

    @staticmethod
    def _elabora_e_scrivi(percorso, audio, sr, formato, originale, profilo, profilo_file, imp,
                          richiamo=None):
        av = None
        if richiamo is not None:
            av = catena.Avanzamento(catena.fasi_attive(imp, profilo, profilo_file, formato),
                                    richiamo, formato)
        audio, info = catena.elabora(audio, sr, profilo, profilo_file, imp, av)
        if av is not None:
            av("scrittura", 0)
        audio_io.scrivi(percorso, audio, sr, formato, originale,
                        av.fase("scrittura") if av is not None else None)
        return percorso, info

    def _salvato(self, risultato):
        self._mostra_barra_salva(False)
        self._firma_salvata = self._firma_in_corso
        if self._dopo_salvataggio:
            # si stava chiudendo (o riavviando): finito il salvataggio, si continua
            self._riavvia = self._dopo_salvataggio == "riavvia"
            self._dopo_salvataggio = None
            QTimer.singleShot(300, self.close)
        percorso, info = risultato
        testo = "Salvato: %s" % os.path.basename(percorso)
        if "clic" in info:
            testo += "  ·  %s riparati" % _clic(info["clic"])
        if info.get("lufs") is not None:
            testo += "  ·  %.1f LUFS" % info["lufs"]
        testo += "  ·  picchi %.1f dBTP" % info["true_peak_db"]
        if info.get("riduzione_max_db", 0) > 0.1:
            testo += "  ·  limiter −%.1f dB nei punti forti" % info.get("riduzione_tipica_db", 0)
        if info.get("abbassato_db", 0) > 0.05:
            if info.get("limiter") is False:
                testo += "  ·  senza limiter: volume abbassato di %.1f dB per non distorcere" % \
                    info["abbassato_db"]
            else:
                testo += "  ·  volume abbassato di %.1f dB per non schiacciare" % info["abbassato_db"]
        self._libero(testo)


def verifica(file_risultato):
    """Prova senza finestra (per la compilazione automatica): scrive e rilegge
    un tono in tutti i formati disponibili con il FFmpeg incluso, poi prova
    analisi ed EQ match."""
    import tempfile
    import numpy as np
    righe = []
    try:
        righe.append("ffmpeg: " + audio_io.trova_ffmpeg())
        sr = 44100
        t = np.arange(sr) / sr
        a = np.stack([0.5 * np.sin(2 * np.pi * 440 * t)] * 2, axis=1).astype(np.float32)
        cartella = tempfile.mkdtemp()
        for k in audio_io.formati_disponibili():
            p = os.path.join(cartella, "prova_" + k + audio_io.FORMATI[k][1])
            audio_io.scrivi(p, a, sr, k)
            b, _, _ = audio_io.leggi(p)
            righe.append("%s: %d campioni" % (k, len(b)))
        rumore = (0.1 * np.random.default_rng(0).standard_normal((sr * 5, 2))).astype(np.float32)
        p_rif = analisi.analizza(rumore, sr, "rif")
        p_fil = analisi.analizza(np.tile(a, (5, 1)), sr, "prova")
        righe.append("analisi: %s LUFS" % p_fil["lufs"])
        f, d, _, _ = eq_match.correzione(p_rif, p_fil, "medio", 0.7)
        out, _ = eq_match.applica(rumore, sr, f, d, p_rif["lufs"])
        righe.append("eq match: %d campioni" % len(out))
        out, info = catena.elabora(rumore, sr, p_rif, p_rif, catena.impostazioni(volume="scelto",
                                                                              lufs_scelto=-9.0))
        righe.append("volume: %.1f LUFS, picchi %.1f dBTP" % (info["lufs"], info["true_peak_db"]))
        sporco = np.tile(a, (3, 1)) * 0.5
        sporco[sr // 2 + 7:sr // 2 + 11] += 0.4
        _, n_clic = declick.applica(sporco, sr)
        righe.append("declick: %d clic" % n_clic)
        import sounddevice
        righe.append("sounddevice %s" % sounddevice.__version__)
        righe.append("ok")
    except Exception as e:
        righe.append("errore: %s" % e)
    with open(file_risultato, "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")


def prova_finestra(file_risultato, file_immagine=None):
    """Prova della finestra (per la compilazione automatica): la crea, la mostra
    per un attimo e ne salva un'immagine."""
    app = QApplication.instance() or QApplication(sys.argv)
    tema.applica(app)
    f = Finestra()
    f.show()
    for _ in range(20):
        app.processEvents()
    if file_immagine:
        f.grab().save(file_immagine)
    f.close()
    with open(file_risultato, "w", encoding="utf-8") as out:
        out.write("finestra %dx%d\nok\n" % (f.width(), f.height()))


def icona_programma():
    """Icona della finestra (file icona_*.png accanto a questo file)."""
    cartella = os.path.dirname(os.path.abspath(__file__))
    icona = QIcon()
    for s in (16, 32, 48, 256):
        f = os.path.join(cartella, "icona_%d.png" % s)
        if os.path.isfile(f):
            icona.addFile(f)
    return icona


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--verifica":
        verifica(sys.argv[2])
        return
    if len(sys.argv) >= 3 and sys.argv[1] == "--prova-finestra":
        prova_finestra(sys.argv[2], sys.argv[3] if len(sys.argv) >= 4 else None)
        return
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(NOME_APP)
    icona = icona_programma()
    if not icona.isNull():
        app.setWindowIcon(icona)
    tema.applica(app, impostazioni.Impostazioni().get("tema"))
    f = Finestra()

    def cambio_tema(*_):
        if f.imp.get("tema") == "auto":
            f.cambia_tema("auto")

    try:
        QGuiApplication.styleHints().colorSchemeChanged.connect(cambio_tema)
    except Exception:
        pass
    f.show()
    # file passato all'avvio (per esempio da VinylRecord: «Apri in AudioOptimizer»)
    da_aprire = [a for a in sys.argv[1:] if not a.startswith("-") and os.path.isfile(a)]
    if da_aprire:
        QTimer.singleShot(400, lambda: f.apri(da_aprire[0]))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
