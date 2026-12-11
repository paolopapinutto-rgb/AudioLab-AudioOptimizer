"""AudioLab - AudioOptimizer

Scheda Riferimento: analizza un brano e salva il profilo.
Scheda File: apre un file audio e lo risalva (stesso formato o un altro).
"""

import os
import sys

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QMainWindow, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
    QTabWidget, QVBoxLayout, QWidget,
)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analisi  # noqa: E402
import audio_io  # noqa: E402
from grafico import GraficoCurva  # noqa: E402

NOME_APP = "AudioLab - AudioOptimizer"
VERSIONE = "0.2"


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


def _durata(secondi):
    if secondi is None:
        return "?"
    m, s = divmod(secondi, 60)
    return "%d:%05.2f" % (m, s)


def _db_testo(v, unita="dB"):
    return "-" if v is None else "%.1f %s" % (v, unita)


def _etichetta_banda(b):
    def hz(f):
        return "%gk" % (f / 1000) if f >= 1000 else "%d" % f
    if b["da"] <= 20:
        return "sotto %s Hz" % hz(b["a"])
    if b["a"] >= 20000:
        return "sopra %s Hz" % hz(b["da"])
    return "%s-%s Hz" % (hz(b["da"]), hz(b["a"]))


class Finestra(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("%s %s" % (NOME_APP, VERSIONE))
        self.resize(720, 620)

        self.audio = None
        self.frequenza = None
        self.info = None
        self.profilo = None
        self.percorso_riferimento = None
        self.pool = QThreadPool.globalInstance()
        self.lavoro = None  # lavoro in corso: tenuto finché non è finito

        schede = QTabWidget()
        schede.addTab(self._scheda_riferimento(), "Riferimento")
        schede.addTab(self._scheda_file(), "File")

        self.lbl_stato = QLabel("")
        layout = QVBoxLayout()
        layout.addWidget(schede, 1)
        layout.addWidget(self.lbl_stato)
        centro = QWidget()
        centro.setLayout(layout)
        self.setCentralWidget(centro)
        self._libero("")

    # --- costruzione delle schede ---
    def _scheda_riferimento(self):
        self.btn_analizza = QPushButton("Analizza riferimento…")
        self.btn_salva_profilo = QPushButton("Salva profilo…")
        self.btn_apri_profilo = QPushButton("Apri profilo…")
        riga = QHBoxLayout()
        riga.addWidget(self.btn_analizza)
        riga.addWidget(self.btn_salva_profilo)
        riga.addWidget(self.btn_apri_profilo)

        self.lbl_rif_brano = QLabel("Nessun riferimento")
        self.lbl_rif_brano.setWordWrap(True)
        self.lbl_rif_lufs = QLabel("-")
        self.lbl_rif_picchi = QLabel("-")
        self.lbl_rif_crest = QLabel("-")
        self.lbl_rif_correlazione = QLabel("-")
        self.lbl_rif_analizzata = QLabel("-")
        valori = QFormLayout()
        valori.addRow("Brano:", self.lbl_rif_brano)
        valori.addRow("Loudness:", self.lbl_rif_lufs)
        valori.addRow("Picchi:", self.lbl_rif_picchi)
        valori.addRow("Crest factor:", self.lbl_rif_crest)
        valori.addRow("Correlazione L/R:", self.lbl_rif_correlazione)
        valori.addRow("Parte analizzata:", self.lbl_rif_analizzata)

        self.grafico = GraficoCurva()

        self.tab_stereo = QTableWidget(0, 2)
        self.tab_stereo.setHorizontalHeaderLabels(["Banda", "Larghezza stereo"])
        self.tab_stereo.verticalHeader().setVisible(False)
        self.tab_stereo.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tab_stereo.setSelectionMode(QTableWidget.NoSelection)
        self.tab_stereo.horizontalHeader().setStretchLastSection(True)
        self.tab_stereo.setColumnWidth(0, 120)
        self.tab_stereo.setFixedWidth(260)
        self.tab_stereo.setToolTip("Rapporto tra lati (Side) e centro (Mid): 0% = mono")

        sotto = QHBoxLayout()
        sotto.addLayout(valori, 1)
        sotto.addWidget(self.tab_stereo)

        layout = QVBoxLayout()
        layout.addLayout(riga)
        layout.addWidget(self.grafico, 1)
        layout.addLayout(sotto)
        w = QWidget()
        w.setLayout(layout)

        self.btn_analizza.clicked.connect(self.analizza_riferimento)
        self.btn_salva_profilo.clicked.connect(self.salva_profilo)
        self.btn_apri_profilo.clicked.connect(self.apri_profilo)
        return w

    def _scheda_file(self):
        self.btn_apri = QPushButton("Apri file audio…")
        self.btn_salva = QPushButton("Salva…")

        self.combo_formato = QComboBox()
        try:
            disponibili = audio_io.formati_disponibili()
        except audio_io.ErroreAudio as e:
            disponibili = []
            QMessageBox.critical(self, NOME_APP, str(e))
        for k in disponibili:
            self.combo_formato.addItem(audio_io.FORMATI[k][0], k)

        self.lbl_file = QLabel("Nessun file aperto")
        self.lbl_file.setWordWrap(True)
        self.lbl_formato = QLabel("-")
        self.lbl_durata = QLabel("-")
        self.lbl_frequenza = QLabel("-")
        self.lbl_canali = QLabel("-")

        info = QFormLayout()
        info.addRow("File:", self.lbl_file)
        info.addRow("Formato:", self.lbl_formato)
        info.addRow("Durata:", self.lbl_durata)
        info.addRow("Frequenza:", self.lbl_frequenza)
        info.addRow("Canali:", self.lbl_canali)

        riga_salva = QHBoxLayout()
        riga_salva.addWidget(QLabel("Salva come:"))
        riga_salva.addWidget(self.combo_formato, 1)
        riga_salva.addWidget(self.btn_salva)

        layout = QVBoxLayout()
        layout.addWidget(self.btn_apri)
        layout.addLayout(info)
        layout.addStretch(1)
        layout.addLayout(riga_salva)
        w = QWidget()
        w.setLayout(layout)

        self.btn_apri.clicked.connect(self.apri)
        self.btn_salva.clicked.connect(self.salva)
        return w

    # --- lavori in secondo piano ---
    def _pulsanti(self):
        return [self.btn_analizza, self.btn_salva_profilo, self.btn_apri_profilo,
                self.btn_apri, self.btn_salva]

    def _occupato(self, testo):
        self.lbl_stato.setText(testo)
        for b in self._pulsanti():
            b.setEnabled(False)

    def _avvia(self, lavoro, quando_finito):
        lavoro.setAutoDelete(False)
        lavoro.segnali.finito.connect(quando_finito)
        lavoro.segnali.errore.connect(self._errore)
        self.lavoro = lavoro
        self.pool.start(lavoro)

    def _libero(self, testo=""):
        self.lavoro = None
        self.lbl_stato.setText(testo)
        self.btn_analizza.setEnabled(True)
        self.btn_apri_profilo.setEnabled(True)
        self.btn_salva_profilo.setEnabled(self.profilo is not None)
        self.btn_apri.setEnabled(True)
        self.btn_salva.setEnabled(self.audio is not None)

    def _errore(self, messaggio):
        self._libero("")
        QMessageBox.critical(self, NOME_APP, messaggio)

    def _filtro_audio(self):
        return "File audio (%s);;Tutti i file (*)" % " ".join(
            "*" + e for e in audio_io.ESTENSIONI_INGRESSO
        )

    # --- Riferimento ---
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
        self._libero("Analisi completata. Salva il profilo per riusarlo.")

    def _mostra_profilo(self):
        p = self.profilo
        self.lbl_rif_brano.setText(p.get("brano") or "-")
        self.lbl_rif_lufs.setText(_db_testo(p.get("lufs"), "LUFS"))
        self.lbl_rif_picchi.setText("true peak %s   ·   picco %s" % (
            _db_testo(p.get("true_peak_db"), "dBTP"), _db_testo(p.get("picco_db"), "dBFS")))
        self.lbl_rif_crest.setText(_db_testo(p.get("crest_db")))
        c = p.get("correlazione")
        self.lbl_rif_correlazione.setText("-" if c is None else "%.2f" % (round(c, 2) + 0.0))
        a = p.get("parte_analizzata")
        self.lbl_rif_analizzata.setText(
            "-" if a is None else "%d%% (il silenzio non conta)" % round(a * 100))
        self.grafico.imposta(p["frequenze"], p["mid_db"], p["side_db"])

        bande = p.get("bande_stereo", [])
        self.tab_stereo.setRowCount(len(bande))
        for i, b in enumerate(bande):
            self.tab_stereo.setItem(i, 0, QTableWidgetItem(_etichetta_banda(b)))
            self.tab_stereo.setItem(i, 1, QTableWidgetItem("%d%%" % round(b["larghezza"] * 100)))
        self.tab_stereo.resizeRowsToContents()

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
        self._libero("Profilo aperto: %s" % percorso)

    # --- File ---
    def apri(self):
        percorso, _ = QFileDialog.getOpenFileName(
            self, "Apri file audio", "", self._filtro_audio()
        )
        if not percorso:
            return
        self._occupato("Lettura in corso…")
        self._avvia(Lavoro(audio_io.leggi, percorso), self._aperto)

    def _aperto(self, risultato):
        self.audio, self.frequenza, self.info = risultato
        i = self.info
        formato = i["codec"]
        if i.get("bit"):
            formato += " - %d bit%s" % (i["bit"], " float" if i.get("float") else "")
        if i.get("contenitore"):
            formato += " (%s)" % i["contenitore"]
        self.lbl_file.setText(i["percorso"])
        self.lbl_formato.setText(formato)
        self.lbl_durata.setText(_durata(len(self.audio) / self.frequenza))
        self.lbl_frequenza.setText("%d Hz" % self.frequenza)
        self.lbl_canali.setText("%d (%s)" % (i["canali"], i["nome_canali"]))

        k = audio_io.formato_simile(i)
        idx = self.combo_formato.findData(k)
        if idx >= 0:
            self.combo_formato.setCurrentIndex(idx)
        self._libero("File aperto.")

    def salva(self):
        if self.audio is None:
            return
        k = self.combo_formato.currentData()
        descr, est = audio_io.FORMATI[k][0], audio_io.FORMATI[k][1]
        base = os.path.splitext(self.info["percorso"])[0]
        proposto = base + "_copia" + est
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
        self._occupato("Salvataggio in corso…")
        self._avvia(
            Lavoro(self._scrivi, percorso, self.audio, self.frequenza, k, self.info["percorso"]),
            self._salvato,
        )

    @staticmethod
    def _scrivi(percorso, audio, frequenza, formato, originale):
        audio_io.scrivi(percorso, audio, frequenza, formato, originale)
        return percorso

    def _salvato(self, percorso):
        self._libero("Salvato: %s" % percorso)


def verifica(file_risultato):
    """Prova senza finestra (per la compilazione automatica): scrive e rilegge
    un tono in tutti i formati disponibili con il FFmpeg incluso."""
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
        p = analisi.analizza(np.tile(a, (5, 1)), sr, "prova")
        righe.append("analisi: %s LUFS" % p["lufs"])
        righe.append("ok")
    except Exception as e:
        righe.append("errore: %s" % e)
    with open(file_risultato, "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--verifica":
        verifica(sys.argv[2])
        return
    app = QApplication(sys.argv)
    app.setApplicationName(NOME_APP)
    f = Finestra()
    f.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
