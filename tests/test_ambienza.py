"""Prove dell'ambienza (riverbero leggero)."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import ambienza  # noqa: E402
import catena  # noqa: E402

SR = 44100


def _rt60(ir):
    e = np.cumsum(ir[::-1] ** 2)[::-1]
    return np.argmax(10 * np.log10(e / e[0]) < -60) / SR


def test_tempi_di_riverbero():
    for tipo, (_, rt, _, _) in ambienza.TIPI.items():
        ir = ambienza.risposta(SR, tipo)
        assert ir.shape[1] == 2 and np.all(np.isfinite(ir))
        for c in range(2):
            assert 0.7 * rt < _rt60(ir[:, c]) < 1.2 * rt, tipo
        # sinistra e destra diverse: il riverbero è largo
        assert abs(np.corrcoef(ir[:, 0], ir[:, 1])[0, 1]) < 0.3


def test_livello_e_bassi_puliti():
    rng = np.random.default_rng(1)
    t = np.arange(SR * 6) / SR
    a = np.stack([0.3 * np.sin(2 * np.pi * 60 * t) + 0.1 * rng.standard_normal(len(t)),
                  0.3 * np.sin(2 * np.pi * 60 * t) + 0.1 * rng.standard_normal(len(t))], 1).astype(np.float32)
    out = ambienza.applica(a, SR, 0.5, "sala")
    d = (out - a).astype(np.float64)
    livello = 10 * np.log10(np.sum(d ** 2) / np.sum(a.astype(np.float64) ** 2))
    assert abs(livello - ambienza.livello_db(0.5)) < 1.5
    # il basso a 60 Hz non prende coda
    ampiezza = lambda x: 2 * abs(np.mean(x * np.exp(-2j * np.pi * 60 * t)))
    assert ampiezza(d[:, 0]) < 0.01 * ampiezza(a[:, 0])
    assert out.shape == a.shape and out.dtype == np.float32


def test_spenta_corta_mono():
    a = np.random.default_rng(2).standard_normal((SR, 2)).astype(np.float32) * 0.1
    assert np.array_equal(ambienza.applica(a, SR, 0.0), a)
    assert np.array_equal(ambienza.applica(a[:100], SR, 0.5), a[:100])
    m = ambienza.applica(a[:, 0], SR, 0.4, "piatto")
    assert m.shape == (SR,) and np.all(np.isfinite(m))


def test_nella_catena():
    import analisi
    a = (np.random.default_rng(3).standard_normal((SR * 5, 2)) * 0.1).astype(np.float32)
    p = analisi.analizza(a, SR, "secco")
    imp = catena.impostazioni(ambienza_attivo=True, ambienza_quantita=0.6, eq_attivo=False,
                              stereo_attivo=False, volume="invariato")
    out, info = catena.elabora(a, SR, None, p, imp)
    assert info["ambienza"] and not np.allclose(out, a)
    assert "ambienza" in catena.fasi_attive(imp, None, p)
    out2, info2 = catena.elabora(a, SR, None, p, dict(imp, ambienza_attivo=False))
    spenta = dict(imp, ambienza_attivo=False)
    assert not info2["ambienza"] and "ambienza" not in catena.fasi_attive(spenta, None, p)
