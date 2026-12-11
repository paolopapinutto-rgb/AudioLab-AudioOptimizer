"""Loudness e limiter.

Porta il file al LUFS voluto e un limiter "true peak" (picchi misurati con
sovracampionamento 4x) tiene i picchi sotto il tetto scelto, senza distorcere:
il guadagno scende in anticipo (lookahead) e risale dolcemente (release).
"""

import numpy as np

SOVRACAMPIONAMENTO = 4
LOOKAHEAD_MS = 5.0
RELEASE_MS = 120.0
BLOCCO = 32  # campioni per passo del release


def misura_lufs(audio, sr):
    import pyloudnorm
    audio = np.asarray(audio, dtype=np.float32)
    if len(audio) < int(0.4 * sr):
        return None
    v = pyloudnorm.Meter(sr).integrated_loudness(audio)
    return float(v) if np.isfinite(v) else None


def picchi_veri(audio):
    """Per ogni campione, il picco (tra i canali) con sovracampionamento 4x."""
    from scipy.signal import resample_poly
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1:
        audio = audio[:, None]
    n = len(audio)
    out = np.zeros(n, dtype=np.float32)
    passo, bordo = 1 << 18, 64
    for c in range(audio.shape[1]):
        x = audio[:, c]
        for a in range(0, n, passo):
            pa = max(0, a - bordo)
            pb = min(n, a + passo + bordo)
            up = resample_poly(x[pa:pb].astype(np.float64), SOVRACAMPIONAMENTO, 1)
            quanti = min(passo, n - a)
            i0 = (a - pa) * SOVRACAMPIONAMENTO
            blocco = np.abs(up[i0:i0 + quanti * SOVRACAMPIONAMENTO])
            blocco = blocco.reshape(quanti, SOVRACAMPIONAMENTO).max(axis=1)
            # il campione stesso conta sempre
            blocco = np.maximum(blocco, np.abs(x[a:a + quanti]))
            np.maximum(out[a:a + quanti], blocco.astype(np.float32), out=out[a:a + quanti])
    return out


def true_peak_db(audio):
    p = float(np.max(picchi_veri(audio))) if len(audio) else 0.0
    return 20 * np.log10(max(p, 1e-12))


def _guadagno_limiter(picchi, tetto_lin, sr):
    """Guadagno per campione (<= 1) che tiene picchi * guadagno <= tetto."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    n = len(picchi)
    voluto = np.minimum(1.0, tetto_lin / np.maximum(picchi, 1e-12)).astype(np.float64)
    if np.all(voluto >= 1.0):
        return np.ones(n)
    L = max(1, int(sr * LOOKAHEAD_MS / 1000.0))
    # minimo sui prossimi L campioni [n, n+L-1]
    h = minimum_filter1d(voluto, size=L, origin=-(L // 2), mode="nearest")
    # media sui L campioni precedenti [n-L+1, n]: ogni termine "vede" n, quindi g <= voluto
    g = uniform_filter1d(h, size=L, origin=(L - 1) // 2, mode="nearest")
    g = np.minimum(g, h)  # sicurezza numerica

    # release: a blocchi, il guadagno risale verso 1 con costante RELEASE_MS
    nb = (n + BLOCCO - 1) // BLOCCO
    pad = nb * BLOCCO - n
    gb = np.pad(g, (0, pad), constant_values=1.0).reshape(nb, BLOCCO).min(axis=1)
    coef = 1.0 - np.exp(-BLOCCO / (sr * RELEASE_MS / 1000.0))
    rel = np.empty(nb)
    attuale = 1.0
    for i in range(nb):
        v = gb[i]
        attuale = attuale + (1.0 - attuale) * coef
        if v < attuale:
            attuale = v
        rel[i] = attuale
    centri = np.arange(nb) * BLOCCO + BLOCCO / 2.0
    rel_campioni = np.interp(np.arange(n), centri, rel)
    return np.minimum(g, rel_campioni)


def applica(audio, sr, lufs_voluto=None, tetto_db=-1.0, lufs_attuale=None, correggi=True):
    """Porta l'audio a `lufs_voluto` (None = volume invariato) con il limiter.

    Con `correggi` il guadagno viene ritoccato finché il LUFS misurato sull'audio
    elaborato è quello voluto (per un estratto si usa False: il guadagno è quello
    calcolato sul brano intero tramite `lufs_attuale`).

    Restituisce (audio, info) con info = dict(lufs, true_peak_db, guadagno_db,
    riduzione_max_db).
    """
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1:
        audio = audio[:, None]
    tetto = 10 ** (tetto_db / 20.0)
    if lufs_attuale is None:
        lufs_attuale = misura_lufs(audio, sr)

    guadagno_db = 0.0
    if lufs_voluto is not None and lufs_attuale is not None:
        guadagno_db = lufs_voluto - lufs_attuale

    picchi = picchi_veri(audio)
    out = audio
    riduzione = 0.0
    for _ in range(3):
        g_lin = 10 ** (guadagno_db / 20.0)
        g = _guadagno_limiter(picchi * g_lin, tetto, sr)
        riduzione = float(-20 * np.log10(max(float(np.min(g)), 1e-12)))
        out = (audio * (g * g_lin)[:, None]).astype(np.float32)
        if lufs_voluto is None or not correggi:
            break
        ottenuto = misura_lufs(out, sr)
        # con molta limitazione il LUFS esce più basso: si corregge (max +3 dB)
        if ottenuto is None or abs(ottenuto - lufs_voluto) < 0.2:
            break
        guadagno_db += float(np.clip(lufs_voluto - ottenuto, -3.0, 3.0))

    # controllo finale: il guadagno variabile può spostare di poco i picchi veri
    tp = true_peak_db(out)
    if tp > tetto_db + 0.02:
        out = (out * np.float32(10 ** ((tetto_db - tp - 0.02) / 20.0))).astype(np.float32)
        tp = true_peak_db(out)
    return out, {
        "lufs": misura_lufs(out, sr),
        "true_peak_db": tp,
        "guadagno_db": guadagno_db,
        "riduzione_max_db": riduzione,
    }
