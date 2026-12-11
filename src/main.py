"""AudioLab - AudioOptimizer

Scheda Riferimento: analizza un brano che suona bene e salva il profilo.
Scheda Elabora: apre un file piatto, applica l'EQ match verso il profilo e lo salva.
"""

import os
import sys

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal, Slot
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton, QSizePolicy,
    QSlider, QTabWidget, QVBoxLayout, QWidget,
)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analisi  # noqa: E402
import audio_io  # noqa: E402
import eq_match  # noqa: E402
import tema  # noqa: E402
from grafico import BarreStereo, GraficoCorrezione, GraficoCurve  # noqa: E402

NOME_APP = "AudioLab - AudioOptimizer"
VERSIONE = "0.4.2"
BASE_MINIMA = 1  # versione minima della base (exe) necessaria a questo codice


class _Segnali(QObject):
    finito = Signal(object)
    errore = Signal(str)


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
    m, s = divmod(secondi, 60)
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
        self.resize(1000, 780)
        self.setMinimumSize(860, 680)

        self.profilo = None
        self.percorso_riferimento = None
        self.audio = None
        self.frequenza = None
        self.info = None
        self.profilo_file = None
        self.pool = QThreadPool.globalInstance()
        self.lavoro = None  # lavoro in corso: tenuto finché non è finito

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

        self.schede = QTabWidget()
        self.schede.setDocumentMode(True)
        self.schede.addTab(self._scheda_riferimento(), "Riferimento")
        self.schede.addTab(self._scheda_elabora(), "Elabora")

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
        alto_l.addWidget(self.lbl_avviso)
        alto = _scheda(alto_l)

        self.grafico_el = GraficoCurve(messaggio_vuoto="Apri il file da trattare")
        self.grafico_corr = GraficoCorrezione()
        g = QVBoxLayout()
        g.addWidget(_label("Curva di frequenza", "sezione"))
        g.addWidget(self.grafico_el, 3)
        g.addSpacing(4)
        g.addWidget(_label("Correzione EQ applicata", "sezione"))
        g.addWidget(self.grafico_corr, 1)
        centro = _scheda(g)

        # comandi
        self.cursore = QSlider(Qt.Horizontal)
        self.cursore.setRange(0, 100)
        self.cursore.setValue(70)
        self.cursore.setMinimumWidth(220)
        self.lbl_percento = _label("70%", "percentuale")
        self.lbl_percento.setMinimumWidth(80)
        q = QVBoxLayout()
        q.setSpacing(4)
        q.addWidget(_label("QUANTO APPLICARE", "etichetta"))
        qr = QHBoxLayout()
        qr.addWidget(self.cursore, 1)
        qr.addWidget(self.lbl_percento)
        q.addLayout(qr)

        self.gruppo_dettaglio = QButtonGroup(self)
        seg = QHBoxLayout()
        seg.setSpacing(0)
        chiavi = list(eq_match.DETTAGLI)
        for i, k in enumerate(chiavi):
            b = QPushButton(eq_match.DETTAGLI[k][0])
            b.setCheckable(True)
            b.setObjectName("segmento")
            if i == 0:
                b.setStyleSheet("border-top-left-radius: 8px; border-bottom-left-radius: 8px;")
            if i == len(chiavi) - 1:
                b.setStyleSheet("border-top-right-radius: 8px; border-bottom-right-radius: 8px;")
            b.setProperty("chiave", k)
            b.setToolTip({
                "morbido": "Correzione ampia e dolce (1 ottava)",
                "medio": "Via di mezzo (1/2 ottava)",
                "preciso": "Segue più da vicino il riferimento (1/3 di ottava)",
            }[k])
            self.gruppo_dettaglio.addButton(b)
            seg.addWidget(b)
            if k == "medio":
                b.setChecked(True)
        d = QVBoxLayout()
        d.setSpacing(4)
        d.addWidget(_label("DETTAGLIO", "etichetta"))
        d.addLayout(seg)

        self.combo_formato = QComboBox()
        try:
            disponibili = audio_io.formati_disponibili()
        except audio_io.ErroreAudio as e:
            disponibili = []
            QMessageBox.critical(self, NOME_APP, str(e))
        for k in disponibili:
            self.combo_formato.addItem(audio_io.FORMATI[k][0], k)
        fm = QVBoxLayout()
        fm.setSpacing(4)
        fm.addWidget(_label("FORMATO", "etichetta"))
        fm.addWidget(self.combo_formato)

        self.btn_salva = QPushButton("Salva…")
        self.btn_salva.setObjectName("primario")
        self.btn_salva.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

        comandi = QHBoxLayout()
        comandi.setSpacing(22)
        comandi.addLayout(q, 2)
        comandi.addLayout(d)
        comandi.addLayout(fm)
        comandi.addWidget(self.btn_salva, 0, Qt.AlignBottom)
        basso = _scheda(comandi)

        lay = QVBoxLayout()
        lay.setContentsMargins(0, 10, 0, 0)
        lay.setSpacing(12)
        lay.addWidget(alto)
        lay.addWidget(centro, 1)
        lay.addWidget(basso)
        w = QWidget()
        w.setLayout(lay)

        self.btn_apri.clicked.connect(self.apri)
        self.btn_salva.clicked.connect(self.salva)
        self.cursore.valueChanged.connect(self._cursore_mosso)
        self.gruppo_dettaglio.buttonClicked.connect(lambda _b: self._aggiorna_anteprima())
        return w

    # ------------------------------------------------------------------
    # lavori in secondo piano
    def _pulsanti(self):
        return [self.btn_analizza, self.btn_salva_profilo, self.btn_apri_profilo,
                self.btn_apri, self.btn_salva]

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
            self, "Brano di riferimento", "", self._filtro_audio()
        )
        if not percorso:
            return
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
        self.lbl_rif_analizzata.setText(
            "" if a is None else "Analizzato il %d%% del brano (il silenzio non conta)" % round(a * 100))
        f = p["frequenze"]
        zero = eq_match.normalizza(f, p["mid_db"])
        side = [s - (m - z) for s, m, z in zip(p["side_db"], p["mid_db"], zero)]
        self.grafico_rif.imposta(f, [
            {"nome": "Mid (centro)", "colore": c["accento"], "valori": list(zero)},
            {"nome": "Side (lati)", "colore": c["arancio"], "valori": side},
        ])
        self.barre.imposta([(_etichetta_banda(b), b["larghezza"]) for b in p.get("bande_stereo", [])])

    def salva_profilo(self):
        if not self.profilo:
            return
        if self.percorso_riferimento:
            proposto = analisi.nome_profilo_proposto(self.percorso_riferimento)
        else:
            proposto = "profilo.profilo.json"
        percorso, _ = QFileDialog.getSaveFileName(
            self, "Salva profilo", proposto, "Profilo AudioOptimizer (*.profilo.json)"
        )
        if not percorso:
            return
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
            self, "Apri profilo", "", "Profilo AudioOptimizer (*.profilo.json *.json)"
        )
        if not percorso:
            return
        try:
            self.profilo = analisi.apri_profilo(percorso)
        except (OSError, ValueError) as e:
            QMessageBox.critical(self, NOME_APP, str(e))
            return
        self.percorso_riferimento = None
        self._mostra_profilo()
        self._aggiorna_anteprima()
        self._libero("Profilo aperto: %s" % percorso)

    # ------------------------------------------------------------------
    # Elabora
    def _dettaglio(self):
        b = self.gruppo_dettaglio.checkedButton()
        return b.property("chiave") if b else "medio"

    def _quantita(self):
        return self.cursore.value() / 100.0

    def _cursore_mosso(self, v):
        self.lbl_percento.setText("%d%%" % v)
        self._aggiorna_anteprima()

    def _aggiorna_avviso(self):
        if self.profilo is None:
            self.lbl_avviso.setText("Nessun riferimento caricato: il file verrà solo convertito. "
                                    "Analizza un brano o apri un profilo nella scheda Riferimento.")
            self.lbl_avviso.show()
        else:
            self.lbl_avviso.hide()
        attivo = self.profilo is not None
        self.cursore.setEnabled(attivo)
        for b in self.gruppo_dettaglio.buttons():
            b.setEnabled(attivo)

    def _aggiorna_anteprima(self):
        c = tema.colori()
        if self.profilo_file is None:
            self.grafico_el.svuota()
            self.grafico_corr.svuota()
            return
        pf = self.profilo_file
        if self.profilo is None:
            f = pf["frequenze"]
            self.grafico_el.imposta(f, [{"nome": "File", "colore": c["grigio_curva"],
                                         "valori": list(eq_match.normalizza(f, pf["mid_db"]))}])
            self.grafico_corr.svuota()
            return
        f, d, rif, fil = eq_match.correzione(self.profilo, pf, self._dettaglio(), self._quantita())
        self.grafico_el.imposta(f, [
            {"nome": "Riferimento", "colore": c["accento"], "valori": list(rif)},
            {"nome": "Originale", "colore": c["grigio_curva"], "valori": list(fil),
             "tratteggio": True, "spessore": 1.6},
            {"nome": "Risultato", "colore": c["arancio"], "valori": list(fil + d)},
        ])
        self.grafico_corr.imposta(f, list(d))

    def apri(self):
        percorso, _ = QFileDialog.getOpenFileName(
            self, "File da trattare", "", self._filtro_audio()
        )
        if not percorso:
            return
        self._occupato("Lettura e analisi del file…")
        self._avvia(Lavoro(self._leggi_e_analizza, percorso), self._aperto)

    @staticmethod
    def _leggi_e_analizza(percorso):
        audio, sr, info = audio_io.leggi(percorso)
        return audio, sr, info, analisi.analizza(audio, sr, os.path.basename(percorso))

    def _aperto(self, risultato):
        self.audio, self.frequenza, self.info, self.profilo_file = risultato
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
        self._aggiorna_anteprima()
        self._libero("File pronto. Regola la correzione e salva.")

    def salva(self):
        if self.audio is None:
            return
        k = self.combo_formato.currentData()
        descr, est = audio_io.FORMATI[k][0], audio_io.FORMATI[k][1]
        base = os.path.splitext(self.info["percorso"])[0]
        tratta = self.profilo is not None and self._quantita() > 0
        proposto = base + ("_ottimizzato" if tratta else "_copia") + est
        percorso, _ = QFileDialog.getSaveFileName(
            self, "Salva come", proposto, "%s (*%s)" % (descr, est)
        )
        if not percorso:
            return
        if not percorso.lower().endswith(est):
            percorso += est
        if os.path.abspath(percorso) == os.path.abspath(self.info["percorso"]):
            QMessageBox.warning(self, NOME_APP, "Scegli un nome diverso dal file originale.")
            return
        correzione = None
        if tratta:
            f, d, _, _ = eq_match.correzione(self.profilo, self.profilo_file,
                                             self._dettaglio(), self._quantita())
            correzione = (f, d)
        self._occupato("Elaborazione e salvataggio…")
        self._avvia(
            Lavoro(self._elabora_e_scrivi, percorso, self.audio, self.frequenza, k,
                   self.info["percorso"], correzione, self.profilo_file.get("lufs")),
            self._salvato,
        )

    @staticmethod
    def _elabora_e_scrivi(percorso, audio, sr, formato, originale, correzione, lufs):
        abbassamento = 0.0
        if correzione is not None:
            audio, abbassamento = eq_match.applica(audio, sr, correzione[0], correzione[1], lufs)
        audio_io.scrivi(percorso, audio, sr, formato, originale)
        return percorso, abbassamento

    def _salvato(self, risultato):
        percorso, abbassamento = risultato
        testo = "Salvato: %s" % percorso
        if abbassamento > 0.05:
            testo += "  ·  livello abbassato di %.1f dB per evitare distorsioni" % abbassamento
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
        righe.append("ok")
    except Exception as e:
        righe.append("errore: %s" % e)
    with open(file_risultato, "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")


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
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(NOME_APP)
    icona = icona_programma()
    if not icona.isNull():
        app.setWindowIcon(icona)
    tema.applica(app)
    f = Finestra()

    def cambio_tema(*_):
        tema.applica(app)
        f.aggiorna_tema()

    try:
        QGuiApplication.styleHints().colorSchemeChanged.connect(cambio_tema)
    except Exception:
        pass
    f.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
