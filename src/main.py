"""AudioLab - AudioOptimizer

Passo 1: apre un file audio e lo risalva (stesso formato o un altro),
per verificare lettura e scrittura.
"""

import os
import sys

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QMainWindow, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio_io  # noqa: E402

NOME_APP = "AudioLab - AudioOptimizer"
VERSIONE = "0.1.1"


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


class Finestra(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("%s %s" % (NOME_APP, VERSIONE))
        self.resize(560, 300)

        self.audio = None
        self.frequenza = None
        self.info = None
        self.pool = QThreadPool.globalInstance()
        self.lavoro = None  # lavoro in corso: tenuto finché non è finito

        self.btn_apri = QPushButton("Apri file audio…")
        self.btn_salva = QPushButton("Salva…")
        self.btn_salva.setEnabled(False)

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
        self.lbl_stato = QLabel("")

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
        layout.addWidget(self.lbl_stato)

        centro = QWidget()
        centro.setLayout(layout)
        self.setCentralWidget(centro)

        self.btn_apri.clicked.connect(self.apri)
        self.btn_salva.clicked.connect(self.salva)

    def _occupato(self, testo):
        self.lbl_stato.setText(testo)
        self.btn_apri.setEnabled(False)
        self.btn_salva.setEnabled(False)

    def _avvia(self, lavoro, quando_finito):
        lavoro.setAutoDelete(False)
        lavoro.segnali.finito.connect(quando_finito)
        lavoro.segnali.errore.connect(self._errore)
        self.lavoro = lavoro
        self.pool.start(lavoro)

    def _libero(self, testo=""):
        self.lavoro = None
        self.lbl_stato.setText(testo)
        self.btn_apri.setEnabled(True)
        self.btn_salva.setEnabled(self.audio is not None)

    def _errore(self, messaggio):
        self._libero("")
        QMessageBox.critical(self, NOME_APP, messaggio)

    # --- Apri ---
    def apri(self):
        filtro = "File audio (%s);;Tutti i file (*)" % " ".join(
            "*" + e for e in audio_io.ESTENSIONI_INGRESSO
        )
        percorso, _ = QFileDialog.getOpenFileName(self, "Apri file audio", "", filtro)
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

    # --- Salva ---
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
