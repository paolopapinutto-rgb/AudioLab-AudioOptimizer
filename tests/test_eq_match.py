"""Prove dell'EQ match."""

import os
import sys

import numpy as np
from scipy.signal import butter, sosfilt

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import analisi  # noqa: E402
import eq_match  # noqa: E402

SR = 44100
rng = np.random.default_rng(7)


def _rumore(secondi=20, canali=2, livello=0.1):
    return (livello * rng.standard_normal((int(SR * secondi), canali))).astype(np.float32)


def _meno_bassi(a, db=-6.0, fc=200):
    """Toglie `db` ai bassi (shelf ottenuto mescolando un passa-basso)."""
    sos = butter(2, fc, "lowpass", fs=SR, output="sos")
    basso = sosfilt(sos, a, axis=0)
    return (a + (10 ** (db / 20) - 1) * basso).astype(np.float32)


def _scarto(p_rif, p_out, f_min=50, f_max=10000):
    f = np.array(p_rif["frequenze"])
    r = eq_match.normalizza(f, p_rif["mid_db"])
    o = eq_match.normalizza(f, p_out["mid_db"])
    sel = (f >= f_min) & (f <= f_max)
    return np.max(np.abs(r[sel] - o[sel]))


def test_torna_come_il_riferimento():
    rif = _rumore()
    piatto = _meno_bassi(rif, -6.0)
    p_rif = analisi.analizza(rif, SR)
    p_file = analisi.analizza(piatto, SR)
    assert _scarto(p_rif, p_file) > 4.0  # prima: bassi chiaramente diversi

    f, d, _, _ = eq_match.correzione(p_rif, p_file, "preciso", 1.0)
    out, abb = eq_match.applica(piatto, SR, f, d, p_file["lufs"])
    p_out = analisi.analizza(out, SR)
    print("scarto dopo il match: %.2f dB" % _scarto(p_rif, p_out))
    assert _scarto(p_rif, p_out) < 1.0
    assert abs(p_out["lufs"] - p_file["lufs"]) < 0.2 or abb > 0


def test_zero_per_cento_identico():
    rif = _rumore(5)
    piatto = _meno_bassi(rif)
    p_rif = analisi.analizza(rif, SR)
    p_file = analisi.analizza(piatto, SR)
    f, d, _, _ = eq_match.correzione(p_rif, p_file, "medio", 0.0)
    out, abb = eq_match.applica(piatto, SR, f, d, p_file["lufs"])
    assert np.array_equal(out, piatto) and abb == 0.0


def test_quantita_scala_la_correzione():
    rif = _rumore(5)
    p_rif = analisi.analizza(rif, SR)
    p_file = analisi.analizza(_meno_bassi(rif), SR)
    _, d100, _, _ = eq_match.correzione(p_rif, p_file, "medio", 1.0)
    _, d50, _, _ = eq_match.correzione(p_rif, p_file, "medio", 0.5)
    assert np.allclose(d50, d100 * 0.5)


def test_limiti_e_sub_bassi():
    rif = _rumore(5)
    p_rif = analisi.analizza(rif, SR)
    p_file = analisi.analizza(_meno_bassi(rif, -30.0, 300), SR)
    f, d, _, _ = eq_match.correzione(p_rif, p_file, "preciso", 1.0)
    assert np.max(np.abs(d)) <= eq_match.LIMITE_DB + 1e-9
    assert abs(d[0]) < 1e-9  # a 20 Hz la correzione è sfumata a zero


def test_mp3_tagliato_non_si_alza_in_alto():
    rif = _rumore(10)
    sos = butter(12, 16000, "lowpass", fs=SR, output="sos")
    tagliato = sosfilt(sos, rif, axis=0).astype(np.float32)
    p_rif = analisi.analizza(rif, SR)
    p_file = analisi.analizza(tagliato, SR)
    f, d, _, _ = eq_match.correzione(p_rif, p_file, "medio", 1.0)
    assert np.max(d[f > 17000]) < 3.0


def test_mono_e_file_corto():
    rif = _rumore(5)
    p_rif = analisi.analizza(rif, SR)
    mono = _meno_bassi(_rumore(0.5, canali=1))
    p_file = analisi.analizza(mono, SR)
    f, d, _, _ = eq_match.correzione(p_rif, p_file, "medio", 1.0)
    out, _ = eq_match.applica(mono, SR, f, d, p_file["lufs"])
    assert out.shape == mono.shape
    assert np.all(np.isfinite(out))


def test_niente_distorsione():
    rif = _rumore(5, livello=0.1)
    forte = _meno_bassi(_rumore(5, livello=0.3), -10.0)
    forte /= np.max(np.abs(forte))  # picco a 0 dBFS
    p_rif = analisi.analizza(rif, SR)
    p_file = analisi.analizza(forte, SR)
    f, d, _, _ = eq_match.correzione(p_rif, p_file, "medio", 1.0)
    out, abb = eq_match.applica(forte, SR, f, d, p_file["lufs"])
    assert np.max(np.abs(out)) <= eq_match.PICCO_MAX + 1e-6
    assert abb > 0


def test_frequenze_di_campionamento_diverse():
    rif = _rumore(5)
    p_rif = analisi.analizza(rif, SR)
    a48 = (0.1 * rng.standard_normal((48000 * 5, 2))).astype(np.float32)
    p_file = analisi.analizza(a48, 48000)
    f, d, _, _ = eq_match.correzione(p_rif, p_file, "medio", 1.0)
    out, _ = eq_match.applica(a48, 48000, f, d, p_file["lufs"])
    assert out.shape == a48.shape
