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
    assert dt < 240  # le macchine di GitHub (soprattutto Mac) sono più lente di un PC normale


def _batteria(secondi=12):
    """Colpi secchi (attacco di 2 ms) su un tappeto: come cassa e rullante."""
    n = int(SR * secondi)
    a = 0.05 * rng.standard_normal((n, 2))
    t = np.arange(int(0.08 * SR)) / SR
    colpo = (np.sin(2 * np.pi * 80 * t) * np.exp(-t * 35) +
             0.6 * rng.standard_normal(len(t)) * np.exp(-t * 300))
    inizi = list(range(SR // 4, n - len(t), SR // 2))
    for i in inizi:
        a[i:i + len(t)] += 0.7 * colpo[:, None]
    return a.astype(np.float32), inizi


def _attacchi_db(x, inizi):
    """Livello medio (dB) dei primi 8 ms di ogni colpo."""
    w = int(0.008 * SR)
    v = [np.sqrt(np.mean(x[i:i + w].astype(np.float64) ** 2)) for i in inizi]
    return 20 * np.log10(np.mean(v))


def test_nuovo_limiter_conserva_gli_attacchi():
    a, inizi = _batteria()
    nuovo, i1 = loudness.applica(a, SR, lufs_voluto=-9.0, tetto_db=-1.0, clipper=True)
    vecchio, i2 = loudness.applica(a, SR, lufs_voluto=-9.0, tetto_db=-1.0, clipper=False)
    print("attacchi nuovo %.2f dB, senza clipper %.2f dB; riduzione %.1f / %.1f dB" % (
        _attacchi_db(nuovo, inizi), _attacchi_db(vecchio, inizi),
        i1["riduzione_max_db"], i2["riduzione_max_db"]))
    assert abs(i1["lufs"] - i2["lufs"]) < 0.3            # stesso volume finale
    assert i1["true_peak_db"] <= -1.0 + 0.05 and i2["true_peak_db"] <= -1.0 + 0.05
    assert _attacchi_db(nuovo, inizi) > _attacchi_db(vecchio, inizi) + 0.5
    assert i1["riduzione_max_db"] < i2["riduzione_max_db"] - 1.0


def test_clipper_non_tocca_sotto_il_tetto():
    t = np.arange(SR) / SR
    x = (0.8 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)   # picco -1.9 dBFS
    a = np.stack([x, x], axis=1)
    out, info = loudness.applica(a, SR, lufs_voluto=None, tetto_db=-1.0)
    assert np.array_equal(out, a) and info["riduzione_max_db"] == 0.0


def test_non_schiacciare():
    a, _ = _batteria()
    pieno, ip = loudness.applica(a, SR, lufs_voluto=-6.0, tetto_db=-1.0, non_schiacciare=False)
    sicuro, isic = loudness.applica(a, SR, lufs_voluto=-6.0, tetto_db=-1.0, non_schiacciare=True)
    print("pieno", ip, "sicuro", isic)
    assert isic["riduzione_tipica_db"] <= loudness.MAX_SCHIACCIO + 0.2
    assert isic["abbassato_db"] > 0
    assert isic["lufs"] < ip["lufs"]
    assert isic["true_peak_db"] <= -1.0 + 0.05


def test_senza_limiter():
    a, _ = _batteria(8)
    # file float: volume esatto anche oltre 0 dB, forma d'onda solo scalata
    out, info = loudness.applica_senza_limiter(a, SR, lufs_voluto=-8.0, tetto_db=-1.0,
                                               uscita_float=True)
    assert abs(info["lufs"] - (-8.0)) < 0.1
    assert info["true_peak_db"] > 0.0 and info["abbassato_db"] == 0.0
    k = out[:, 0] / np.where(a[:, 0] == 0, 1, a[:, 0])
    assert np.allclose(k[a[:, 0] != 0], k[a[:, 0] != 0][0], rtol=1e-4)
    # altri formati: volume abbassato, picchi sotto il tetto, nessuna distorsione
    out2, info2 = loudness.applica_senza_limiter(a, SR, lufs_voluto=-8.0, tetto_db=-1.0)
    assert info2["abbassato_db"] > 0
    assert loudness.true_peak_db(out2) <= -1.0 + 0.02
    assert info2["lufs"] < -8.0
