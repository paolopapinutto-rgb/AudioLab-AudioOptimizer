"""Prove del decrackle: crepitio finto su un passaggio quieto e su musica con colpi."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
import catena  # noqa: E402
import decrackle  # noqa: E402
from test_declick import _brano  # noqa: E402

SR = 44100


def _crepitio(n, seme, scala=0.012, al_secondo=1500):
    rng = np.random.default_rng(seme)
    cr = np.zeros((n, 2))
    for c in range(2):
        pos = rng.integers(0, n - 4, int(n / SR * al_secondo))
        amp = rng.laplace(0, scala, len(pos))
        for k in range(3):
            np.add.at(cr[:, c], pos + k, amp * 0.6 ** k)
    return cr.astype(np.float32)


def _db(e):
    return 10 * np.log10(np.sum(np.asarray(e, np.float64) ** 2) + 1e-20)


def _quieto(secondi=8):
    t = np.arange(SR * secondi) / SR
    m = 0.05 * (np.sin(2 * np.pi * 220 * t) + 0.5 * np.sin(2 * np.pi * 330 * t + 1)
                + 0.3 * np.sin(2 * np.pi * 880 * t))
    return np.stack([m, 0.9 * m], axis=1).astype(np.float32)


def test_toglie_il_crepitio_nei_passaggi_quieti():
    m = _quieto()
    cr = _crepitio(len(m), 1)
    out, n = decrackle.applica(m + cr, SR, 0.5)
    tolto = _db(cr) - _db(out - m)
    print("crepitio tolto %.1f dB, campioni limati %d" % (tolto, n))
    assert tolto > 10


def test_non_tocca_musica_e_colpi():
    m, colpi = _brano(12, seme=4)
    for q in (0.5, 1.0):
        out, _ = decrackle.applica(m, SR, q)
        assert _db(m) - _db(out - m) > 40
        for i in colpi:
            assert np.max(np.abs(out[i:i + 1800] - m[i:i + 1800])) < 0.01


def test_spento_e_bordi():
    m = _quieto(2)
    out, n = decrackle.applica(m, SR, 0.0)
    assert n == 0 and np.array_equal(out, m)
    corto = m[:500]
    assert np.array_equal(decrackle.applica(corto, SR, 1.0)[0], corto)
    mono, _ = decrackle.applica(m[:, 0] + _crepitio(len(m), 2)[:, 0], SR, 0.7)
    assert mono.shape == (len(m),) and np.all(np.isfinite(mono))


def test_nella_catena_e_nel_rumore_tolto():
    import analisi
    m = _quieto(6)
    cr = _crepitio(len(m), 3)
    a = m + cr
    p = analisi.analizza(a, SR, "crepitio")
    imp = catena.impostazioni(restauro_attivo=True, decrackle_quantita=0.6)
    out, info = catena.elabora_anteprima(a, SR, None, p, imp)
    # il "Rumore tolto" somiglia al crepitio vero
    r = info["rumore"]
    assert _db(cr) - _db(r - cr) > 8
    spento = catena.impostazioni(restauro_attivo=True)
    _, info2 = catena.elabora_anteprima(a, SR, None, p, spento)
    # col decrackle resta meno crepitio che col solo declick
    resto_con = _db(a - r - m)
    resto_senza = _db(a - info2["rumore"] - m)
    print("resto: solo declick %.1f dB, con decrackle %.1f dB" % (resto_senza, resto_con))
    assert resto_con < resto_senza - 3
