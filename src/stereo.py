"""Ampiezza stereo per bande: avvicina la larghezza (Side/Mid) a quella del riferimento.

Il centro (Mid) non viene toccato; i lati (Side) vengono alzati o abbassati
banda per banda con un filtro a fase lineare, così l'immagine si allarga o si
stringe senza cambiare il suono al centro e senza problemi in mono.
"""

import numpy as np

import eq_match

LIMITE_SU_DB = 8.0     # lati alzati al massimo di 8 dB
LIMITE_GIU_DB = -24.0  # e abbassati al massimo di 24 dB
QUASI_MONO = 0.02      # sotto questa larghezza non c'è niente da allargare
F_BASSI_MONO = 120.0


def _centri(bande):
    return np.array([np.sqrt(max(b["da"], 20) * b["a"]) for b in bande])


def guadagni_bande(bande_rif, bande_file, quantita=1.0, bassi_mono=False):
    """Guadagno dei lati (dB) per ogni banda del file."""
    rif = {(b["da"], b["a"]): b["larghezza"] for b in bande_rif}
    out = []
    for b in bande_file:
        w_f = b["larghezza"]
        w_r = rif.get((b["da"], b["a"]))
        if bassi_mono and b["a"] <= F_BASSI_MONO:
            out.append(LIMITE_GIU_DB)          # bassi in mono: lati tolti del tutto
        elif w_r is None or w_f < QUASI_MONO:
            out.append(0.0)                    # niente lati da regolare
        else:
            g = 20 * np.log10(max(w_r, 1e-4) / w_f)
            out.append(float(np.clip(g, LIMITE_GIU_DB, LIMITE_SU_DB)) * quantita)
    return np.array(out)


def curva_lati(bande_file, guadagni_db):
    """Curva di guadagno dei lati sui punti a 1/12 di ottava (transizioni morbide)."""
    import analisi
    f = analisi.FREQUENZE
    c = _centri(bande_file)
    curva = np.interp(np.log(f), np.log(c), guadagni_db)
    return f, eq_match._liscia(curva, 0.5)


def risultato_bande(bande_file, guadagni_db):
    """Larghezza prevista dopo la correzione."""
    return [dict(b, larghezza=round(b["larghezza"] * 10 ** (g / 20), 4))
            for b, g in zip(bande_file, guadagni_db)]


def applica(audio, sr, bande_file, guadagni_db):
    from scipy.signal import oaconvolve
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1 or audio.shape[1] < 2 or not np.any(np.abs(guadagni_db) > 0.05):
        return audio.copy()
    f, curva = curva_lati(bande_file, guadagni_db)
    h = eq_match.filtro(f, curva, sr)
    rit = len(h) // 2
    sx = audio[:, 0].astype(np.float64)
    dx = audio[:, 1].astype(np.float64)
    m = 0.5 * (sx + dx)
    s = 0.5 * (sx - dx)
    s2 = oaconvolve(s, h, mode="full")[rit:rit + len(s)]
    out = audio.copy()
    out[:, 0] = (m + s2).astype(np.float32)
    out[:, 1] = (m - s2).astype(np.float32)
    return out
