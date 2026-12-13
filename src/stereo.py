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


def curva_fine(frequenze, mid_rif, side_rif, mid_file, side_file, quantita=1.0, bassi_mono=False):
    """Correzione fine dei lati (1/2 ottava): rapporto lati/centro del riferimento
    meno quello del file, frequenza per frequenza. Stessi limiti delle bande."""
    f = np.asarray(frequenze, dtype=float)
    rel_rif = np.asarray(side_rif, dtype=float) - np.asarray(mid_rif, dtype=float)
    rel_fil = np.asarray(side_file, dtype=float) - np.asarray(mid_file, dtype=float)
    d = rel_rif - rel_fil
    # dove il file non ha lati non si alza (si amplificherebbe solo rumore)
    d = np.where((rel_fil < 20 * np.log10(QUASI_MONO)) & (d > 0), 0.0, d)
    d = eq_match._liscia(d, 0.5)
    d = np.clip(d, LIMITE_GIU_DB, LIMITE_SU_DB) * quantita
    if bassi_mono:
        d = np.where(f <= F_BASSI_MONO, LIMITE_GIU_DB, d)
    return f, d


def curva_eq_lati(frequenze, mid_rif, side_rif, mid_file, side_file, curva_eq,
                  ottave=0.5, quantita=1.0, bassi_mono=False):
    """EQ separato sui lati (Side): porta lo spettro dei lati del file su quello del
    riferimento, tenendo conto della correzione che l'EQ ha già dato a tutto il
    suono (curva_eq, 0 se l'EQ è spento). I livelli sono presi rispetto al centro
    di ciascun brano, come fa l'EQ, così il volume generale non conta."""
    f = np.asarray(frequenze, dtype=float)
    sel = (f >= 100) & (f <= 10000)

    def _rif(v, m):  # lati rispetto al livello medio del centro dello stesso brano
        v = np.asarray(v, dtype=float)
        m = np.asarray(m, dtype=float)
        return v - (np.mean(m[sel]) if np.any(sel) else 0.0)

    s_r = _rif(side_rif, mid_rif)
    s_f = _rif(side_file, mid_file)
    rel_fil = np.asarray(side_file, dtype=float) - np.asarray(mid_file, dtype=float)
    d = s_r - (s_f + np.asarray(curva_eq, dtype=float))
    # dove il file non ha lati non si alza (si amplificherebbe solo rumore)
    d = np.where((rel_fil < 20 * np.log10(QUASI_MONO)) & (d > 0), 0.0, d)
    d = eq_match._liscia(d, ottave)
    # sui sub-bassi sfuma a zero come l'EQ
    a, b = np.log(eq_match.F_BASSA[0]), np.log(eq_match.F_BASSA[1])
    d = d * np.clip((np.log(f) - a) / (b - a), 0.0, 1.0)
    d = np.clip(d, LIMITE_GIU_DB, LIMITE_SU_DB) * quantita
    if bassi_mono:
        d = np.where(f <= F_BASSI_MONO, LIMITE_GIU_DB, d)
    return f, d


def bande_da_curva(bande, frequenze, curva):
    """Guadagno medio della curva in ogni banda (per mostrare le barre)."""
    f = np.asarray(frequenze, dtype=float)
    out = []
    for b in bande:
        sel = (f >= max(b["da"], 20)) & (f < b["a"])
        out.append(float(np.mean(curva[sel])) if np.any(sel) else 0.0)
    return np.array(out)


def applica(audio, sr, bande_file, guadagni_db):
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1 or audio.shape[1] < 2 or not np.any(np.abs(guadagni_db) > 0.05):
        return audio.copy()
    f, curva = curva_lati(bande_file, guadagni_db)
    return applica_curva(audio, sr, f, curva)


def applica_curva(audio, sr, f, curva):
    """Applica ai lati (Side) la curva di guadagno; il centro non cambia."""
    from scipy.signal import oaconvolve
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1 or audio.shape[1] < 2 or not np.any(np.abs(curva) > 0.05):
        return audio.copy()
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
