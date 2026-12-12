"""Prove della catena completa: EQ match + volume + limiter."""

import os
import sys

import numpy as np
from scipy.signal import butter, sosfilt

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import analisi  # noqa: E402
import catena  # noqa: E402
import eq_match  # noqa: E402

SR = 44100
rng = np.random.default_rng(11)


def _coppia():
    rif = (0.08 * rng.standard_normal((SR * 15, 2))).astype(np.float32)
    sos = butter(2, 200, "lowpass", fs=SR, output="sos")
    piatto = (0.05 * (rif - 0.6 * sosfilt(sos, rif, axis=0))).astype(np.float32)
    return rif, piatto


def test_come_il_riferimento():
    rif, piatto = _coppia()
    p_rif = analisi.analizza(rif, SR)
    p_fil = analisi.analizza(piatto, SR)
    out, info = catena.elabora(piatto, SR, p_rif, p_fil, catena.impostazioni(eq_quantita=1.0))
    p_out = analisi.analizza(out, SR)
    assert info["eq"]
    assert abs(p_out["lufs"] - p_rif["lufs"]) < 0.5
    assert p_out["true_peak_db"] <= -1.0 + 0.05
    f = np.array(p_rif["frequenze"])
    sel = (f > 50) & (f < 10000)
    d = eq_match.normalizza(f, p_rif["mid_db"]) - eq_match.normalizza(f, p_out["mid_db"])
    assert np.max(np.abs(d[sel])) < 1.5


def test_lufs_scelto_e_tetto():
    rif, piatto = _coppia()
    p_rif = analisi.analizza(rif, SR)
    p_fil = analisi.analizza(piatto, SR)
    imp = catena.impostazioni(volume="scelto", lufs_scelto=-12.0, tetto_db=-0.5)
    out, info = catena.elabora(piatto, SR, p_rif, p_fil, imp)
    assert abs(info["lufs"] - (-12.0)) < 0.5
    assert info["true_peak_db"] <= -0.5 + 0.05


def test_senza_riferimento_solo_protezione():
    _, piatto = _coppia()
    p_fil = analisi.analizza(piatto, SR)
    out, info = catena.elabora(piatto, SR, None, p_fil, catena.impostazioni())
    assert not info["eq"]
    assert abs(info["guadagno_db"]) < 1e-9


def test_catena_completa_con_stereo_e_calore():
    rif, piatto = _coppia()
    p_rif = analisi.analizza(rif, SR)
    p_fil = analisi.analizza(piatto, SR)
    imp = catena.impostazioni(eq_quantita=0.7, stereo_quantita=1.0, bassi_mono=True,
                              calore_attivo=True, calore_quantita=0.3, calore_carattere="valvola")
    out, info = catena.elabora(piatto, SR, p_rif, p_fil, imp)
    assert info["eq"] and info["stereo"] and info["calore"]
    assert abs(info["lufs"] - p_rif["lufs"]) < 0.5
    assert info["true_peak_db"] <= -1.0 + 0.05
    # l'anteprima di un estratto ha lo stesso livello del file salvato
    pezzo, inizio = catena.estratto(piatto, SR, 5.0, 8.0)
    ant, _ = catena.elabora_anteprima(pezzo, SR, p_rif, p_fil, imp)
    a = int(inizio * SR)
    rms = lambda x: 20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)))
    assert abs(rms(ant) - rms(out[a:a + len(ant)])) < 0.7


def test_interruttori_spenti():
    rif, piatto = _coppia()
    p_rif = analisi.analizza(rif, SR)
    p_fil = analisi.analizza(piatto, SR)
    imp = catena.impostazioni(eq_attivo=False, stereo_attivo=False, bassi_mono=True,
                              calore_attivo=False, calore_quantita=1.0, volume="invariato")
    out, info = catena.elabora(piatto, SR, p_rif, p_fil, imp)
    assert not (info["eq"] or info["stereo"] or info["calore"])
    # resta solo il limiter, che qui non ha niente da fare
    assert np.array_equal(out, piatto)


def test_catena_senza_limiter():
    rif, piatto = _coppia()
    p_rif = analisi.analizza(rif, SR)
    p_fil = analisi.analizza(piatto, SR)
    imp = catena.impostazioni(limiter=False, volume="scelto", lufs_scelto=-6.0)
    out, info = catena.elabora(piatto, SR, p_rif, p_fil, imp)
    assert info["limiter"] is False and info["true_peak_db"] <= -1.0 + 0.02
    imp_f = catena.impostazioni(limiter=False, volume="scelto", lufs_scelto=-6.0, uscita_float=True)
    out_f, info_f = catena.elabora(piatto, SR, p_rif, p_fil, imp_f)
    assert abs(info_f["lufs"] - (-6.0)) < 0.2


def test_avanzamento_salvataggio():
    import os
    import tempfile
    import numpy as np
    import analisi
    import audio_io
    sr = 44100
    rng = np.random.default_rng(3)
    a = (0.2 * rng.standard_normal((sr * 8, 2))).astype(np.float32)
    p = analisi.analizza(a, sr, "prova")
    imp = catena.impostazioni(restauro_attivo=True, calore_attivo=True)
    eventi = []
    av = catena.Avanzamento(catena.fasi_attive(imp, p, p, "wav16"),
                            lambda f, pc: eventi.append((f, pc)), "wav16")
    out, _ = catena.elabora(a, sr, p, p, imp, av)
    percorso = os.path.join(tempfile.mkdtemp(), "x.wav")
    audio_io.scrivi(percorso, out, sr, "wav16", None, av.fase("scrittura"))
    pc = [e[1] for e in eventi]
    assert pc == sorted(pc) and pc[-1] == 100
    assert eventi[0][0] == "Restauro vinile" and eventi[-1][0] == "Scrittura del file"
    b, _, _ = audio_io.leggi(percorso)
    assert len(b) == len(out)
