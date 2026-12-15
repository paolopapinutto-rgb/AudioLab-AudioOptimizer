"""Prove del de-esser: una voce finta con sibilanti e un charleston."""

import os
import sys

import numpy as np
from scipy.signal import butter, sosfilt

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import catena  # noqa: E402
import deesser  # noqa: E402

SR = 44100


def _db(e):
    return 10 * np.log10(np.sum(np.asarray(e, np.float64) ** 2) + 1e-20)


def _scena(secondi=12, seme=3):
    from scipy.ndimage import uniform_filter1d
    rng = np.random.default_rng(seme)
    n = SR * secondi
    t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(180 * (1 + 0.03 * np.sin(2 * np.pi * 5 * t))) / SR
    v = sum(np.sin(k * ph) / k for k in range(1, 30))
    v = sosfilt(butter(2, [300, 3500], "bandpass", fs=SR, output="sos"), v)
    env = np.zeros(n)
    sib = np.zeros(n)
    pos = []
    i = int(0.3 * SR)
    while i < n - SR // 2:
        d = int(rng.uniform(0.2, 0.5) * SR)
        env[i:i + d] = 1
        i += d
        ds = int(rng.uniform(0.08, 0.15) * SR)
        if rng.random() < 0.5 and i + ds < n:
            s = sosfilt(butter(4, [5500, 9000], "bandpass", fs=SR, output="sos"), rng.standard_normal(ds))
            sib[i:i + ds] = s * np.hanning(ds)
            pos.append((i, i + ds))
            i += ds
        i += int(rng.uniform(0.05, 0.15) * SR)
    v = v * uniform_filter1d(env, int(0.02 * SR)) / np.max(np.abs(v)) * 0.3
    sib = sib / np.max(np.abs(sib)) * 0.35
    hat = np.zeros((n, 2))
    th = np.arange(int(0.04 * SR)) / SR
    colpi = list(range(0, n - SR, int(SR * 0.24)))
    for k, i in enumerate(colpi):
        h = sosfilt(butter(4, 7000, "highpass", fs=SR, output="sos"), rng.standard_normal(len(th)))
        h *= np.exp(-th * 90) * 0.12
        hat[i:i + len(th), k % 2] += h
        hat[i:i + len(th), 1 - k % 2] += 0.4 * h
    x = (np.stack([v + sib, v + sib], axis=1) + hat).astype(np.float32)
    return x, pos, colpi


def test_abbassa_le_sibilanti_e_lascia_il_resto():
    x, pos, colpi = _scena()
    out, n = deesser.applica(x, SR, 8.0, "auto")
    dentro_in = np.concatenate([x[a:b] for a, b in pos])
    dentro_out = np.concatenate([out[a:b] for a, b in pos])
    tolto = _db(dentro_in) - _db(dentro_out)
    lontano = np.ones(len(x), bool)
    for a, b in pos:
        lontano[max(0, a - SR // 10):b + SR // 10] = False
    print("sibilanti -%.1f dB, eventi %d su %d" % (tolto, n, len(pos)))
    assert tolto > 3.5
    assert abs(n - len(pos)) <= max(2, len(pos) // 5)
    assert _db(x[lontano]) - _db((out - x)[lontano]) > 40      # voce e charleston intatti


def test_frequenza_auto_e_fisse():
    x, _, _ = _scena(6, seme=4)
    c = deesser.centro_auto(0.5 * (x[:, 0] + x[:, 1]), SR)
    assert 4500 <= c <= 10000
    for f in ("5k", "7k", "9k"):
        out, _ = deesser.applica(x, SR, 6.0, f)
        assert out.shape == x.shape and np.all(np.isfinite(out))


def test_spento_corto_mono():
    x, _, _ = _scena(4, seme=5)
    out, n = deesser.applica(x, SR, 0.0)
    assert n == 0 and np.array_equal(out, x)
    corto = x[:1000]
    assert np.array_equal(deesser.applica(corto, SR, 6.0)[0], corto)
    m, _ = deesser.applica(x[:, 0], SR, 6.0)
    assert m.shape == (len(x),) and np.all(np.isfinite(m))
    # senza sibilanti (solo silenzio) non tocca niente
    z = np.zeros((SR * 2, 2), np.float32)
    assert np.array_equal(deesser.applica(z, SR, 8.0)[0], z)


def test_nella_catena_e_nel_tolto():
    import analisi
    x, pos, _ = _scena(8, seme=6)
    p = analisi.analizza(x, SR, "voce")
    imp = catena.impostazioni(deesser_attivo=True, deesser_db=8.0, volume="invariato", limiter=False)
    _, info = catena.elabora(x, SR, None, p, imp)
    assert info["deesser"] and info["sibilanti"] > 0
    assert "deesser" in catena.fasi_attive(imp, None, p)
    _, ant = catena.elabora_anteprima(x, SR, None, p, imp)
    assert "rumore" in ant and ant["sibilanti"] > 0
    a, b = pos[0]
    assert _db(ant["rumore"][a:b]) > _db(ant["rumore"][:SR // 4]) + 20   # il "Tolto" sta nelle sibilanti


def test_musica_senza_voce_quasi_intatta():
    sys.path.insert(0, os.path.dirname(__file__))
    from test_declick import _brano
    m, _ = _brano(20, seme=2)
    out, n = deesser.applica(m, SR, 8.0)
    assert n <= 2 and _db(m) - _db(out - m) > 40
