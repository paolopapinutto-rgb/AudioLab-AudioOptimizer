"""Prove del de-hiss: fruscio bianco finto su musica con un'intro quieta."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
import catena  # noqa: E402
import dehiss  # noqa: E402
from test_declick import _brano  # noqa: E402

SR = 44100


def _db(e):
    return 10 * np.log10(np.sum(np.asarray(e, np.float64) ** 2) + 1e-20)


def _alti(x):
    """Solo sopra i 3 kHz, dove il fruscio si sente."""
    from scipy.signal import butter, sosfiltfilt
    return sosfiltfilt(butter(4, 3000, "highpass", fs=SR, output="sos"), x, axis=0)


def _scena(seme=2):
    m, colpi = _brano(20, seme=seme)
    m[:SR * 3] *= 0.05            # intro quieta
    hiss = (np.random.default_rng(seme).standard_normal(m.shape) * 10 ** (-48 / 20)).astype(np.float32)
    return m, hiss, colpi


def test_riduce_il_fruscio_nei_passaggi_quieti():
    m, hiss, _ = _scena()
    out = dehiss.applica(m + hiss, SR, 0.6)
    q = slice(SR // 2, SR * 3)
    tolto = _db(_alti(hiss)[q]) - _db(_alti(out - m)[q])
    print("fruscio sopra 3 kHz tolto nell'intro: %.1f dB" % tolto)
    assert tolto > 10


def test_musica_pulita_quasi_intatta_e_bassi_intatti():
    m, _, colpi = _scena(3)
    out = dehiss.applica(m, SR, 1.0)
    assert _db(m) - _db(out - m) > 35
    from scipy.signal import butter, sosfiltfilt
    bassi = lambda x: sosfiltfilt(butter(4, 300, "lowpass", fs=SR, output="sos"), x, axis=0)
    assert _db(bassi(m)) - _db(bassi(out - m)) > 60


def test_spento_bordi_e_mono():
    m, hiss, _ = _scena(4)
    a = m + hiss
    assert np.array_equal(dehiss.applica(a, SR, 0.0), a)
    corto = a[:3000]
    assert np.array_equal(dehiss.applica(corto, SR, 1.0), corto)
    mono = dehiss.applica(a[:, 0], SR, 0.5)
    assert mono.shape == (len(a),) and np.all(np.isfinite(mono))
    zeri = np.zeros((SR * 2, 2), np.float32)
    assert np.array_equal(dehiss.applica(zeri, SR, 1.0), zeri)


def test_nella_catena():
    import analisi
    m, hiss, _ = _scena(5)
    a = m + hiss
    p = analisi.analizza(a, SR, "fruscio")
    imp = catena.impostazioni(restauro_attivo=True, dehiss_quantita=0.6)
    _, info = catena.elabora_anteprima(a[:SR * 8], SR, None, p, imp)
    _, info0 = catena.elabora_anteprima(a[:SR * 8], SR, None, p, catena.impostazioni(restauro_attivo=True))
    assert _db(_alti(info["rumore"])) > _db(_alti(info0["rumore"])) + 6
