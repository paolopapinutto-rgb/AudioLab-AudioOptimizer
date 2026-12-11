"""Prove di loudness e limiter."""

import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import loudness  # noqa: E402

SR = 44100
rng = np.random.default_rng(3)


def _musica(secondi=20, livello=0.1):
    """Rumore con colpi forti (come una cassa): picchi molto sopra la media."""
    n = int(SR * secondi)
    a = livello * rng.standard_normal((n, 2))
    t = np.arange(int(0.05 * SR)) / SR
    colpo = np.sin(2 * np.pi * 60 * t) * np.exp(-t * 40)
    for i in range(0, n - len(t), SR // 2):
        a[i:i + len(t)] += 0.8 * colpo[:, None]
    return a.astype(np.float32)


def test_porta_al_lufs_voluto_senza_superare_il_tetto():
    a = _musica()
    out, info = loudness.applica(a, SR, lufs_voluto=-9.0, tetto_db=-1.0)
    print(info)
    assert abs(info["lufs"] - (-9.0)) < 0.5
    assert info["true_peak_db"] <= -1.0 + 0.05
    assert info["riduzione_max_db"] > 1.0  # il limiter ha lavorato


def test_volume_invariato_con_solo_tetto():
    a = _musica(10, 0.05)
    lufs = loudness.misura_lufs(a, SR)
    out, info = loudness.applica(a, SR, lufs_voluto=None, tetto_db=-1.0)
    assert info["true_peak_db"] <= -1.0 + 0.05
    assert abs(info["guadagno_db"]) < 1e-9
    assert info["lufs"] <= lufs + 0.01


def test_niente_da_fare_resta_identico():
    a = (0.01 * rng.standard_normal((SR * 3, 2))).astype(np.float32)
    out, info = loudness.applica(a, SR, lufs_voluto=None, tetto_db=-1.0)
    assert np.array_equal(out, a)
    assert info["riduzione_max_db"] == 0.0


def test_abbassare_il_volume():
    a = _musica(10, 0.2)
    out, info = loudness.applica(a, SR, lufs_voluto=-20.0, tetto_db=-1.0)
    assert abs(info["lufs"] - (-20.0)) < 0.3


def test_picchi_veri_tra_i_campioni():
    # sinusoide a fs/4 sfasata: i campioni valgono 0.707, il picco vero è 1
    n = np.arange(SR)
    x = np.sin(2 * np.pi * (SR / 4) * n / SR + np.pi / 4).astype(np.float32)
    a = np.stack([x, x], axis=1)
    assert np.max(np.abs(a)) < 0.71
    assert loudness.true_peak_db(a) > -0.5


def test_mono_e_corto():
    a = _musica(0.3)[:, :1]
    out, info = loudness.applica(a, SR, lufs_voluto=-10.0, tetto_db=-1.0)
    assert out.shape == a.shape
    assert info["true_peak_db"] <= -1.0 + 0.05


def test_brano_lungo_veloce():
    a = _musica(600, 0.05)  # 10 minuti
    t0 = time.time()
    out, info = loudness.applica(a, SR, lufs_voluto=-9.0, tetto_db=-1.0)
    dt = time.time() - t0
    print("10 minuti: %.1f s" % dt, info)
    assert info["true_peak_db"] <= -1.0 + 0.05
    assert dt < 120
