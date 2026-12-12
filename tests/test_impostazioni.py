"""Prove di Impostazioni e Informazioni (finestra vera, impostazioni in una cartella temporanea)."""

import os
import sys

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PySide6.QtCore import QSettings, QStandardPaths  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def impostazioni_temp(tmp_path, app):
    QStandardPaths.setTestModeEnabled(True)
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path))
    QSettings("AudioLab", "AudioOptimizer").clear()
    import impostazioni
    p = impostazioni.Impostazioni.file_ultimo_profilo()
    if os.path.exists(p):
        os.remove(p)
    yield tmp_path
    QSettings("AudioLab", "AudioOptimizer").clear()


def test_valori_predefiniti_e_cartelle(impostazioni_temp):
    import impostazioni
    imp = impostazioni.Impostazioni()
    assert imp.get("tema") == "auto" and imp.get("ricorda_regolazioni") is True
    assert imp.get("controlla_aggiornamenti") is False
    imp.set("controlla_aggiornamenti", True)
    assert impostazioni.Impostazioni().get("controlla_aggiornamenti") is True
    f = impostazioni_temp / "brano.wav"
    f.write_bytes(b"x")
    imp.ricorda_cartella("file", str(f))
    assert imp.cartella("file") == str(impostazioni_temp)
    imp.set("ricorda_cartelle", False)
    assert imp.cartella("file") == ""


def test_regolazioni_ricordate_e_ripristino(impostazioni_temp):
    import main
    f = main.Finestra()
    f.cursore.setValue(35)
    f.int_calore.setChecked(True)
    f.cursore_calore.setValue(55)
    f.spin_lufs.setValue(-11.5)
    f.close()
    g = main.Finestra()
    assert g.cursore.value() == 35
    assert g.int_calore.isChecked() and g.cursore_calore.value() == 55
    assert g.spin_lufs.value() == -11.5
    g.ripristina_predefinite()
    assert g.cursore.value() == 70 and not g.int_calore.isChecked()
    g.imp.set("ricorda_regolazioni", False)
    g.cursore.setValue(10)
    g.close()
    assert main.Finestra().cursore.value() == 70


def test_riapre_ultimo_riferimento(impostazioni_temp):
    import analisi
    import main
    rng = np.random.default_rng(4)
    f = main.Finestra()
    f.profilo = analisi.analizza((0.1 * rng.standard_normal((44100 * 3, 2))).astype(np.float32),
                                 44100, "Brano buono.wav")
    f._ricorda_profilo()
    f.close()
    g = main.Finestra()
    assert g.profilo is not None and g.profilo["brano"] == "Brano buono.wav"
    g.imp.set("riapri_profilo", False)
    assert main.Finestra().profilo is None


def test_finestra_informazioni(impostazioni_temp):
    import finestra_info
    import main
    f = main.Finestra()
    d = finestra_info.FinestraInfo(f, "1.1", "2", f.imp)
    for b in d.gruppo_tema.buttons():
        if b.property("chiave") == "scuro":
            b.click()
    assert f.imp.get("tema") == "scuro"
    d.chk_aggiorna.setChecked(True)
    assert f.imp.get("controlla_aggiornamenti") is True
    d.close()


def test_guida_presente_e_apribile(impostazioni_temp):
    import finestra_info
    import main
    p = finestra_info.percorso_guida()
    assert p and p.endswith("Guida_AudioOptimizer.pdf") and os.path.getsize(p) > 100_000
    with open(p, "rb") as f:
        assert f.read(5) == b"%PDF-"
    d = finestra_info.FinestraInfo(main.Finestra(), "1.2", "2", main.impostazioni.Impostazioni())
    assert d.btn_guida.isEnabled()
