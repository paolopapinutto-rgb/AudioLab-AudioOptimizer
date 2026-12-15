"""Crea le immagini della guida: le finestre vere del programma, con brani finti.

Uso (dalla cartella del progetto):
    QT_QPA_PLATFORM=offscreen python strumenti/guida/immagini.py CARTELLA_IMMAGINI
"""

import os
import sys
import tempfile

import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(QUI, "..", "..", "src")
sys.path.insert(0, SRC)

from PySide6.QtCore import QSettings, QStandardPaths, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QTabWidget  # noqa: E402

QStandardPaths.setTestModeEnabled(True)
QSettings.setDefaultFormat(QSettings.IniFormat)
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tempfile.mkdtemp())

import audio_io  # noqa: E402
import finestra_info  # noqa: E402
import main  # noqa: E402
import tema  # noqa: E402

SR = 44100
rng = np.random.default_rng(7)
USCITA = sys.argv[1] if len(sys.argv) > 1 else "immagini"
os.makedirs(USCITA, exist_ok=True)


def rosa(n):
    w = rng.standard_normal((n, 2))
    X = np.fft.rfft(w, axis=0)
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = 1
    return np.fft.irfft(X / np.sqrt(f)[:, None], n, axis=0)


def brano(secondi, larghezza, bassi, brillantezza, livello):
    """Un 'brano' finto: rumore rosa con intro tranquilla e parte centrale forte."""
    from scipy.signal import butter, sosfilt
    n = SR * secondi
    p = rosa(n)
    m, s = p[:, 0], larghezza * sosfilt(butter(2, 900, "high", fs=SR, output="sos"), p[:, 1])
    a = np.stack([m + s, m - s], axis=1)
    a += bassi * sosfilt(butter(2, 110, "low", fs=SR, output="sos"), a, axis=0)
    a += brillantezza * sosfilt(butter(2, 6000, "high", fs=SR, output="sos"), a, axis=0)
    inviluppo = np.ones(n)
    inviluppo[: n // 4] = 0.3
    t = np.arange(int(0.06 * SR)) / SR
    colpo = np.sin(2 * np.pi * 55 * t) * np.exp(-t * 30)
    for i in range(n // 4, n - len(t), SR // 2):
        a[i:i + len(t)] += 2.5 * np.max(np.abs(a)) * 0.2 * colpo[:, None]
    a *= inviluppo[:, None]
    return (a / np.max(np.abs(a)) * livello).astype(np.float32)


cartella = os.path.join(tempfile.gettempdir(), "Musica")
import shutil  # noqa: E402
shutil.rmtree(cartella, ignore_errors=True)
os.makedirs(cartella)
rif = os.path.join(cartella, "Riferimento - Brano che suona bene.wav")
piatto = os.path.join(cartella, "Brano piatto.flac")
audio_io.scrivi(rif, brano(90, 0.7, 1.6, 0.6, 0.95), SR, "wav24")
piatto_audio = brano(90, 0.25, 0.3, -0.4, 0.5)
for i in rng.integers(SR, len(piatto_audio) - SR, 160):   # qualche clic da vinile
    piatto_audio[i:i + 3, int(rng.integers(0, 2))] += rng.choice([-1, 1]) * 0.3
audio_io.scrivi(piatto, piatto_audio, SR, "flac24")
serie = os.path.join(cartella, "Set del sabato")
os.makedirs(serie)
for i, nome in enumerate(["01 Apertura.mp3", "02 Groove.flac", "03 Picco.wav", "04 Chiusura.m4a"]):
    fmt = {"mp3": "mp3", "flac": "flac16", "wav": "wav16", "m4a": "m4a"}[nome.rsplit(".", 1)[1]]
    audio_io.scrivi(os.path.join(serie, nome), brano(20, 0.3, 0.4, 0.0, 0.4 + 0.1 * i), SR, fmt)

tema.scuro_di_sistema = lambda: False
app = QApplication([])
tema.applica(app, "chiaro")
f = main.Finestra()
f.resize(1120, 800)
f.show()


def salva(widget, nome):
    app.processEvents()
    widget.grab().save(os.path.join(USCITA, nome))


def passo1():
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (rif, ""))
    f.analizza_riferimento()
    QTimer.singleShot(8000, passo2)


def passo2():
    salva(f, "riferimento.png")
    f.schede.setCurrentIndex(1)
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (piatto, ""))
    f.apri()
    QTimer.singleShot(9000, passo3)


def passo3():
    g = f.grafico_el
    g.mouse_x = g.width() * 0.3
    g.update()
    QTimer.singleShot(3000, passo4)


def passo4():
    salva(f, "elabora.png")
    pannello = f.schede_reg.parentWidget()
    f.schede_reg.setCurrentIndex(5)
    app.processEvents()
    salva(pannello, "volume.png")
    f.schede_reg.setCurrentIndex(2)
    app.processEvents()
    salva(pannello, "stereo.png")
    # ambienza accesa
    f.int_ambienza.setChecked(True)
    f.int_ambienza.cambiato.emit(True)
    f.cursore_ambienza.setValue(25)
    f.schede_reg.setCurrentIndex(4)
    app.processEvents()
    salva(pannello, "ambienza.png")
    f.int_ambienza.setChecked(False)
    f.int_ambienza.cambiato.emit(False)
    # restauro vinile acceso, con il conteggio dei clic sull'estratto
    f.int_restauro.setChecked(True)
    f.int_restauro.cambiato.emit(True)
    f.cursore_crepitio.setValue(30)
    f.cursore_fruscio.setValue(25)
    f.chk_antirumble.setChecked(True)
    f.schede_reg.setCurrentIndex(0)
    QTimer.singleShot(9000, passo4b)


def passo4b():
    pannello = f.schede_reg.parentWidget()
    f.schede_reg.setCurrentIndex(0)
    app.processEvents()
    salva(pannello, "restauro.png")
    for b in f.gruppo_ab.buttons():
        if b.property("chiave") == "C":
            b.setChecked(True)
    f.lettore.scegli("C")
    salva(f, "elabora_restauro.png")
    f.int_restauro.setChecked(False)
    f.int_restauro.cambiato.emit(False)
    f.schede.setCurrentIndex(2)
    QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: serie)
    f.scegli_cartella_serie()
    f.avvia_serie()
    QTimer.singleShot(30000, passo5)


def lato_finto():
    """Un lato di disco finto: cinque brani separati da pause, con un po' di fruscio."""
    parti = [np.zeros((SR * 3, 2), np.float32)]
    for k, (d, liv) in enumerate(((50, 0.5), (35, 0.6), (65, 0.45), (25, 0.55), (45, 0.5))):
        b = brano(d, 0.3, 0.3, 0.0, liv)
        b[:SR] *= np.linspace(0, 1, SR)[:, None]
        b[-SR * 3:] *= (np.linspace(1, 0, SR * 3) ** 2)[:, None]
        parti += [b, np.zeros((int(SR * (2.2 + 0.4 * k)), 2), np.float32)]
    parti[-1] = np.zeros((SR * 8, 2), np.float32)
    x = np.concatenate(parti)
    x += (rng.standard_normal(x.shape) * 10 ** (-60 / 20)).astype(np.float32)
    p = os.path.join(tempfile.mkdtemp(), "Lato A.flac")
    audio_io.scrivi(p, x, SR, "flac16")
    return p


def passo5():
    salva(f, "serie.png")
    # scheda Dividi
    f.schede.setCurrentIndex(3)
    f._lato_aperto(main.Finestra._leggi_e_dividi(lato_finto(), 1.5, 0))
    for r, t in enumerate(["Apertura", "Notte d'estate", "Strumentale", "Intermezzo", "Finale"]):
        if r < f.tab_brani.rowCount():
            f.tab_brani.item(r, 1).setText(t)
    f.edit_artista.setText("Artista")
    f.edit_album.setText("Album")
    f.onda.scelto = 1
    f.onda.update()
    f._abilita_dividi()
    salva(f, "dividi.png")
    d = finestra_info.FinestraInfo(f, main.VERSIONE, "2", f.imp,
                                   os.path.join(SRC, "icona_256.png"))
    d.resize(600, 640)
    d.show()
    salva(d, "informazioni.png")
    d.findChild(QTabWidget).setCurrentIndex(1)
    salva(d, "impostazioni.png")
    d.close()
    f.imp.q.setValue("chiedi_salvare", False)   # niente domanda di salvataggio all'uscita
    f.close()
    app.quit()


QTimer.singleShot(500, passo1)
app.exec()
print("immagini create in", USCITA)
