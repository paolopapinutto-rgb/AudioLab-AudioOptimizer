"""EQ match: equalizzazione che avvicina la curva di un file a quella del riferimento.

La correzione è la differenza tra le curve Mid misurate sulle parti forti
(se entrambi i profili le hanno, altrimenti su tutto il brano), entrambe
riportate a 0 dB sulla media tra 100 Hz e 10 kHz, così conta solo il timbro
e non il volume; la differenza viene
ammorbidita, limitata e applicata con un filtro FIR a fase lineare, uguale su
tutti i canali. Dopo il filtro il volume (LUFS) torna quello dell'originale.
"""

import numpy as np

DETTAGLI = {
    "morbido": ("Morbido", 1.0),     # larghezza dell'ammorbidimento in ottave
    "medio": ("Medio", 0.5),
    "preciso": ("Preciso", 1.0 / 3.0),
}
LIMITE_DB = 12.0           # correzione massima, in su e in giù
MANCANTE_DB = 18.0         # file più basso del riferimento di così: lì non c'è niente
F_BASSA = (20.0, 40.0)     # sotto: correzione che sfuma a zero
PICCO_MAX = 10 ** (-0.3 / 20)  # -0.3 dBFS

_N_FIR = 16384


def normalizza(frequenze, valori_db):
    f = np.asarray(frequenze, dtype=float)
    v = np.asarray(valori_db, dtype=float)
    sel = (f >= 100) & (f <= 10000)
    return v - (np.mean(v[sel]) if np.any(sel) else 0.0)


def _liscia(valori, ottave):
    """Media gaussiana sulla scala in ottave (i punti sono a 1/12 di ottava)."""
    sigma = ottave * 12.0 / 2.355
    if sigma < 0.5:
        return valori.copy()
    r = int(np.ceil(3 * sigma))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    est = np.pad(valori, r, mode="edge")
    return np.convolve(est, k, mode="valid")


def correzione(profilo_rif, profilo_file, dettaglio="medio", quantita=1.0):
    """Restituisce (frequenze, correzione_db, rif_norm, file_norm)."""
    import analisi
    forti = analisi.usa_forti(profilo_rif, profilo_file)
    n = min(len(profilo_rif["frequenze"]), len(profilo_file["frequenze"]))
    f = np.asarray(profilo_rif["frequenze"][:n], dtype=float)
    rif = normalizza(f, analisi.dato(profilo_rif, "mid_db", forti)[:n])
    fil = normalizza(f, analisi.dato(profilo_file, "mid_db", forti)[:n])

    d = rif - fil
    # dove nel file non c'è contenuto (es. MP3 tagliato in alto) non si alza
    d = np.where(d > MANCANTE_DB, 0.0, d)
    d = _liscia(d, DETTAGLI.get(dettaglio, DETTAGLI["medio"])[1])
    # sfuma a zero sui sub-bassi
    a, b = np.log(F_BASSA[0]), np.log(F_BASSA[1])
    rampa = np.clip((np.log(f) - a) / (b - a), 0.0, 1.0)
    d = d * rampa
    d = np.clip(d, -LIMITE_DB, LIMITE_DB)
    return f, d * float(quantita), rif, fil


def filtro(frequenze, correzione_db, sr):
    """FIR a fase lineare (risposta centrata) dalla curva di correzione."""
    lf = np.log(np.asarray(frequenze, dtype=float))
    bins = np.fft.rfftfreq(_N_FIR, 1.0 / sr)
    g = np.interp(np.log(np.maximum(bins, 1.0)), lf, correzione_db,
                  left=correzione_db[0], right=correzione_db[-1])
    h = np.fft.irfft(10 ** (g / 20.0), _N_FIR)
    h = np.roll(h, _N_FIR // 2)
    h *= np.blackman(_N_FIR)
    return h


def applica(audio, sr, frequenze, correzione_db, lufs_originale=None, proteggi_picchi=True):
    """Applica la correzione. Restituisce (audio, abbassamento_db).

    Il volume torna quello dell'originale (LUFS); se dei picchi superano
    -0.3 dBFS il livello viene abbassato quanto basta (abbassamento_db > 0),
    a meno che `proteggi_picchi` sia False (ci pensa il limiter dopo).
    """
    from scipy.signal import oaconvolve
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1:
        audio = audio[:, None]
    if not np.any(np.abs(correzione_db) > 1e-6):
        return audio.copy(), 0.0

    h = filtro(frequenze, correzione_db, sr)
    rit = _N_FIR // 2
    out = np.empty_like(audio)
    for c in range(audio.shape[1]):
        y = oaconvolve(audio[:, c].astype(np.float64), h, mode="full")
        out[:, c] = y[rit:rit + len(audio)]

    guadagno = 0.0
    if lufs_originale is not None:
        import pyloudnorm
        try:
            nuovo = pyloudnorm.Meter(sr).integrated_loudness(out)
            if np.isfinite(nuovo):
                guadagno = lufs_originale - nuovo
        except ValueError:
            pass
    picco = float(np.max(np.abs(out))) * 10 ** (guadagno / 20)
    abbassamento = 0.0
    if proteggi_picchi and picco > PICCO_MAX:
        abbassamento = 20 * np.log10(picco / PICCO_MAX)
        guadagno -= abbassamento
    if guadagno:
        out *= np.float32(10 ** (guadagno / 20))
    return out, float(abbassamento)
