"""Prove dell'anti-rumble."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import catena  # noqa: E402
import rumble  # noqa: E402

SR = 44100


def _livello(x, f):
    """Ampiezza della componente a frequenza f (sinusoidi a periodi interi)."""
    t = np.arange(len(x)) / SR
    return 2 * abs(np.mean(x * np.exp(-2j * np.pi * f * t)))


def test_toglie_il_rombo_e_lascia_i_bassi():
    t = np.arange(SR * 4) / SR
    m = (0.3 * np.sin(2 * np.pi * 8 * t) + 0.2 * np.sin(2 * np.pi * 12 * t)
         + 0.3 * np.sin(2 * np.pi * 45 * t) + 0.2 * np.sin(2 * np.pi * 100 * t))
    a = np.stack([m, m], axis=1).astype(np.float32)
    b = rumble.applica(a, SR)
    taglio = lambda f: 20 * np.log10(_livello(b[SR:-SR, 0], f) / _livello(a[SR:-SR, 0], f))
    assert taglio(8) < -40
    assert taglio(12) < -25
    assert abs(taglio(45)) < 0.1
    assert abs(taglio(100)) < 0.02
    assert b.dtype == np.float32 and b.shape == a.shape


def test_corto_e_mono():
    x = np.ones(100, np.float32)
    assert np.array_equal(rumble.applica(x, SR), x)
    y = rumble.applica(np.random.default_rng(1).standard_normal(SR).astype(np.float32), SR)
    assert y.shape == (SR,) and np.all(np.isfinite(y))


def test_nella_catena_e_nel_rumore_tolto():
    import analisi
    rng = np.random.default_rng(2)
    t = np.arange(SR * 6) / SR
    musica = 0.1 * rng.standard_normal(len(t))
    rombo = 0.2 * np.sin(2 * np.pi * 7 * t)
    a = np.stack([musica + rombo, musica - rombo], axis=1).astype(np.float32)
    p = analisi.analizza(a, SR, "rombo")
    imp = catena.impostazioni(restauro_attivo=True, antirumble=True)
    out, info = catena.elabora_anteprima(a, SR, None, p, imp)
    tolto = info["rumore"][SR:-SR, 0]
    assert _livello(tolto, 7) > 0.18   # il rombo è finito nel "Rumore tolto"
    spento = catena.impostazioni(restauro_attivo=True)
    _, info2 = catena.elabora_anteprima(a, SR, None, p, spento)
    assert _livello(info2["rumore"][SR:-SR, 0], 7) < 0.01
