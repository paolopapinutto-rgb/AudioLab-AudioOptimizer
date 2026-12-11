"""Prove dell'analisi del riferimento su segnali costruiti apposta."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import analisi  # noqa: E402

SR = 44100
rng = np.random.default_rng(1234)


def _rumore(secondi, canali=2, livello=0.1):
    return (livello * rng.standard_normal((int(SR * secondi), canali))).astype(np.float32)


def test_mono_larghezza_zero():
    x = _rumore(10, canali=1)
    a = np.repeat(x, 2, axis=1)
    p = analisi.analizza(a, SR)
    assert p["correlazione"] > 0.999
    for b in p["bande_stereo"]:
        assert b["larghezza"] < 0.01


def test_file_mono():
    p = analisi.analizza(_rumore(5, canali=1), SR)
    assert p["canali"] == 1
    assert all(b["larghezza"] < 0.01 for b in p["bande_stereo"])


def test_rumore_indipendente_molto_largo():
    p = analisi.analizza(_rumore(10), SR)
    assert abs(p["correlazione"]) < 0.05
    for b in p["bande_stereo"]:
        assert 0.85 < b["larghezza"] < 1.15, b


def test_rumore_bianco_curva_piatta():
    p = analisi.analizza(_rumore(20), SR)
    f = np.array(p["frequenze"])
    m = np.array(p["mid_db"])
    sel = (f > 100) & (f < 10000)
    assert np.ptp(m[sel]) < 1.5


def test_lufs_tono_noto():
    # tono a 997 Hz su due canali, picco 0.1 (-20 dBFS): circa -20 LUFS
    t = np.arange(SR * 10) / SR
    x = (0.1 * np.sin(2 * np.pi * 997 * t)).astype(np.float32)
    p = analisi.analizza(np.stack([x, x], axis=1), SR)
    assert abs(p["lufs"] - (-20.0)) < 0.3
    assert abs(p["picco_db"] - (-20.0)) < 0.05
    assert abs(p["crest_db"] - 3.01) < 0.1
    assert p["true_peak_db"] >= p["picco_db"] - 0.01


def test_stesso_risultato_due_volte():
    a = _rumore(8)
    p1 = analisi.analizza(a, SR)
    p2 = analisi.analizza(a.copy(), SR)
    for k in ("mid_db", "side_db", "bande_stereo", "lufs", "true_peak_db", "correlazione"):
        assert p1[k] == p2[k]


def test_silenzio_non_conta():
    a = _rumore(10)
    con_silenzio = np.concatenate([np.zeros((SR * 10, 2), np.float32), a,
                                   np.zeros((SR * 5, 2), np.float32)])
    p1 = analisi.analizza(a, SR)
    p2 = analisi.analizza(con_silenzio, SR)
    d = np.abs(np.array(p1["mid_db"]) - np.array(p2["mid_db"]))
    # piccole differenze: frame allineati diversamente e bordi del silenzio
    assert np.median(d) < 0.3 and np.max(d) < 1.0
    assert p2["parte_analizzata"] < 0.5


def test_bassi_piu_forti_si_vedono():
    from scipy.signal import butter, sosfilt
    a = _rumore(10)
    sos = butter(2, 200, "lowpass", fs=SR, output="sos")
    b = a + 3 * sosfilt(sos, a, axis=0).astype(np.float32)
    p = analisi.analizza(b, SR)
    f = np.array(p["frequenze"])
    m = np.array(p["mid_db"])
    assert m[np.argmin(abs(f - 60))] - m[np.argmin(abs(f - 5000))] > 8


def test_salva_e_apri_profilo(tmp_path):
    p = analisi.analizza(_rumore(3), SR, "prova.wav")
    percorso = str(tmp_path / "prova.profilo.json")
    analisi.salva_profilo(p, percorso, "0.2")
    q = analisi.apri_profilo(percorso)
    assert q["brano"] == "prova.wav" and q["versione_app"] == "0.2"
    assert q["mid_db"] == p["mid_db"]


def test_profilo_non_valido(tmp_path):
    percorso = str(tmp_path / "x.json")
    with open(percorso, "w") as f:
        f.write('{"ciao": 1}')
    try:
        analisi.apri_profilo(percorso)
    except ValueError:
        pass
    else:
        raise AssertionError("doveva dare errore")


def test_brano_lungo_memoria_e_tempo():
    import time
    a = _rumore(600, livello=0.05)  # 10 minuti
    t0 = time.time()
    p = analisi.analizza(a, SR)
    dt = time.time() - t0
    print("10 minuti analizzati in %.1f s" % dt)
    assert p["lufs"] is not None
    assert dt < 120
