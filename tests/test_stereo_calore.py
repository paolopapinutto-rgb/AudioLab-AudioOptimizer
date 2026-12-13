"""Prove di ampiezza stereo e calore."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import analisi  # noqa: E402
import calore  # noqa: E402
import stereo  # noqa: E402

SR = 44100
rng = np.random.default_rng(21)


def _con_larghezza(w, secondi=10):
    m = rng.standard_normal(SR * secondi)
    s = w * rng.standard_normal(SR * secondi)
    return (0.1 * np.stack([m + s, m - s], axis=1)).astype(np.float32)


def test_allarga_verso_il_riferimento():
    rif = _con_larghezza(0.5)
    stretto = _con_larghezza(0.25)  # +6 dB di lati: entro il limite di +8 dB
    p_rif = analisi.analizza(rif, SR)
    p_fil = analisi.analizza(stretto, SR)
    g = stereo.guadagni_bande(p_rif["bande_stereo"], p_fil["bande_stereo"], 1.0)
    out = stereo.applica(stretto, SR, p_fil["bande_stereo"], g)
    p_out = analisi.analizza(out, SR)
    for b_out, b_rif in zip(p_out["bande_stereo"][1:-1], p_rif["bande_stereo"][1:-1]):
        assert abs(b_out["larghezza"] - b_rif["larghezza"]) < 0.08, (b_out, b_rif)
    # il centro non cambia
    m_in = 0.5 * (stretto[:, 0] + stretto[:, 1])
    m_out = 0.5 * (out[:, 0] + out[:, 1])
    assert np.max(np.abs(m_in - m_out)) < 1e-5


def test_limite_massimo():
    p_rif = analisi.analizza(_con_larghezza(0.9), SR)
    p_fil = analisi.analizza(_con_larghezza(0.1), SR)
    g = stereo.guadagni_bande(p_rif["bande_stereo"], p_fil["bande_stereo"], 1.0)
    assert np.all(g <= stereo.LIMITE_SU_DB + 1e-9)


def test_quantita_zero_e_mono():
    p = analisi.analizza(_con_larghezza(0.5), SR)
    a = _con_larghezza(0.2)
    pa = analisi.analizza(a, SR)
    g0 = stereo.guadagni_bande(p["bande_stereo"], pa["bande_stereo"], 0.0)
    assert np.array_equal(stereo.applica(a, SR, pa["bande_stereo"], g0), a)
    mono = np.repeat(a[:, :1], 2, axis=1)
    pm = analisi.analizza(mono, SR)
    g = stereo.guadagni_bande(p["bande_stereo"], pm["bande_stereo"], 1.0)
    assert np.all(g == 0)  # un file mono non si può allargare


def test_bassi_in_mono():
    a = _con_larghezza(0.5)
    pa = analisi.analizza(a, SR)
    g = stereo.guadagni_bande(pa["bande_stereo"], pa["bande_stereo"], 1.0, bassi_mono=True)
    out = stereo.applica(a, SR, pa["bande_stereo"], g)
    po = analisi.analizza(out, SR)
    assert po["bande_stereo"][0]["larghezza"] < 0.15
    assert abs(po["bande_stereo"][-1]["larghezza"] - pa["bande_stereo"][-1]["larghezza"]) < 0.05


def test_calore_aggiunge_armoniche():
    t = np.arange(SR * 2) / SR
    x = (0.5 * np.sin(2 * np.pi * 1000 * t)).astype(np.float32)
    a = np.stack([x, x], axis=1)
    h2_0, h3_0 = calore.armoniche(a, SR)
    n = calore.applica(a, SR, 1.0, "nastro")
    v = calore.applica(a, SR, 1.0, "valvola")
    h2_n, h3_n = calore.armoniche(n, SR)
    h2_v, h3_v = calore.armoniche(v, SR)
    print("orig", h2_0, h3_0, "nastro", h2_n, h3_n, "valvola", h2_v, h3_v)
    assert h3_n > h3_0 + 30          # nastro: armoniche dispari
    assert h2_v > h2_0 + 30          # valvola: armoniche pari
    assert h2_v > h2_n + 10
    assert np.all(np.isfinite(n)) and np.all(np.isfinite(v))


def test_calore_zero_identico_e_leggero():
    a = _con_larghezza(0.3, 3)
    assert np.array_equal(calore.applica(a, SR, 0.0), a)
    poco = calore.applica(a, SR, 0.2)
    diff = np.sqrt(np.mean((poco - a) ** 2)) / np.sqrt(np.mean(a ** 2))
    assert diff < 0.3


def test_precisione_fine_apre_solo_gli_alti():
    """Il file ha i lati giusti tranne una zona stretta (4-6 kHz) molto più stretta:
    la precisione fine la corregge meglio delle bande larghe."""
    import catena
    rif = _con_larghezza(0.5, 15)
    m = 0.5 * (rif[:, 0] + rif[:, 1]).astype(np.float64)
    s = 0.5 * (rif[:, 0] - rif[:, 1]).astype(np.float64)
    S = np.fft.rfft(s)
    fr = np.fft.rfftfreq(len(s), 1 / SR)
    S[(fr > 4000) & (fr < 6000)] *= 0.25  # -12 dB di lati solo in 4-6 kHz
    s2 = np.fft.irfft(S, len(s))
    fil = np.stack([m + s2, m - s2], axis=1).astype(np.float32)
    p_rif = analisi.analizza(rif, SR)
    p_fil = analisi.analizza(fil, SR)

    def errore(prec):
        imp = catena.impostazioni(stereo_quantita=1.0, stereo_precisione=prec, eq_attivo=False,
                                  volume="invariato")
        out, _ = catena.elabora(fil, SR, p_rif, p_fil, imp)
        po = analisi.analizza(out, SR)
        f = np.array(po["frequenze"])
        sel = (f > 2500) & (f < 12000)
        rel = lambda p: np.array(p["side_db_forti"]) - np.array(p["mid_db_forti"])
        return float(np.mean(np.abs(rel(po)[sel] - rel(p_rif)[sel])))
    fine, bande = errore("fine"), errore("bande")
    print("errore lati 2.5-12 kHz: fine %.2f dB, bande %.2f dB" % (fine, bande))
    assert fine < bande - 1.0


def test_eq_separato_sui_lati():
    """EQ lati: lo spettro dei lati del file va verso quello del riferimento."""
    import analisi
    import catena
    from scipy.signal import butter, sosfilt
    sr = 44100
    rng = np.random.default_rng(7)
    n = sr * 12
    mid = rng.standard_normal(n) * 0.1
    lati_rif = rng.standard_normal(n) * 0.05
    # file: stesso centro, lati con troppi alti (2-8 kHz +9 dB) e pochi medi-bassi
    alti = sosfilt(butter(2, [2000, 8000], "bandpass", fs=sr, output="sos"), lati_rif)
    bassi = sosfilt(butter(2, [150, 600], "bandpass", fs=sr, output="sos"), lati_rif)
    lati_fil = lati_rif + 1.8 * alti - 0.6 * bassi
    rif = np.stack([mid + lati_rif, mid - lati_rif], 1).astype(np.float32)
    fil = np.stack([mid + lati_fil, mid - lati_fil], 1).astype(np.float32)
    p_r = analisi.analizza(rif, sr, "rif")
    p_f = analisi.analizza(fil, sr, "file")

    def errore_lati(audio):
        p = analisi.analizza(audio, sr, "x")
        f = np.asarray(p["frequenze"])
        sel = (f > 100) & (f < 12000)
        return float(np.sqrt(np.mean((np.asarray(p["side_db"])[sel] - np.asarray(p_r["side_db"])[sel]) ** 2)))

    base = dict(eq_attivo=False, calore_attivo=False, volume="invariato", limiter=False,
                stereo_quantita=1.0)
    prima = errore_lati(fil)
    out_eq, _ = catena.elabora(fil, sr, p_r, p_f, catena.impostazioni(stereo_precisione="eq", **base))
    out_bande, _ = catena.elabora(fil, sr, p_r, p_f, catena.impostazioni(stereo_precisione="bande", **base))
    e_eq, e_bande = errore_lati(out_eq), errore_lati(out_bande)
    print("errore lati: prima %.2f dB, bande %.2f dB, EQ lati %.2f dB" % (prima, e_bande, e_eq))
    assert e_eq < prima / 2 and e_eq < e_bande
    # il centro non cambia
    m_out = 0.5 * (out_eq[:, 0] + out_eq[:, 1])
    assert np.max(np.abs(m_out - mid)) < 1e-3
