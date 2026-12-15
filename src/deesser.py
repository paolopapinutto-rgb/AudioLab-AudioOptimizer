"""De-esser: abbassa le sibilanti della voce («s», «z», «c» dolci).

Le sibilanti sono brevi fiammate di energia tra circa 4 e 11 kHz. Si guarda
il centro (Mid, dove sta la voce): quando la banda delle sibilanti supera di
molto il suo livello abituale rispetto al resto del suono, solo quella banda
viene abbassata, solo per quell'istante. Il resto del suono non cambia.
I colpi brevissimi (charleston, piatti) durano meno di una sibilante e
vengono lasciati stare il più possibile.
"""

import numpy as np

FREQUENZE = {"auto": "Auto", "5k": "5 kHz", "7k": "7 kHz", "9k": "9 kHz"}
CENTRI = {"5k": 5000.0, "7k": 7000.0, "9k": 9000.0}
LARGHEZZA = 1.6          # la banda va da centro/1.6 a centro*1.6
PASSO_S = 0.0025         # analisi ogni 2,5 ms
FINESTRA_S = 0.010
DURATA_MIN_S = 0.055     # più corto di così è un colpo (charleston, piatti), non una sibilante
ATTACCO_S = 0.002
RILASCIO_S = 0.040
QUOTA_LATI = 0.5         # sui lati si toglie metà (lì ci sono soprattutto piatti)
SOPRA_DB = 10.0          # di quanto la banda deve superare il suo livello abituale


def _livelli(x, sr):
    """Livello in dB per finestre di FINESTRA_S, ogni PASSO_S."""
    h = max(1, int(PASSO_S * sr))
    w = max(h, int(FINESTRA_S * sr))
    n = max(1, (len(x) - w) // h + 1)
    c = np.concatenate(([0.0], np.cumsum(np.asarray(x, np.float64) ** 2)))
    inizi = np.arange(n) * h
    return 10 * np.log10((c[np.minimum(inizi + w, len(x))] - c[inizi]) / w + 1e-12), h


def centro_auto(mid, sr):
    """Dove sibila questa voce: il picco tra 4,5 e 10 kHz nei momenti più sibilanti."""
    from scipy.signal import butter, sosfiltfilt, welch
    alto = sosfiltfilt(butter(2, [4500, min(11000, 0.45 * sr)], "bandpass", fs=sr, output="sos"), mid)
    la, h = _livelli(alto, sr)
    lt, _ = _livelli(mid, sr)
    rel = la - lt
    if len(rel) < 20:
        return 7000.0
    soglia = np.percentile(rel, 95)
    scelti = np.flatnonzero(rel >= soglia)
    pezzi = [mid[i * h:i * h + int(FINESTRA_S * sr)] for i in scelti[:400]]
    pezzi = [p for p in pezzi if len(p) >= 256]
    if not pezzi:
        return 7000.0
    f, P = welch(np.concatenate(pezzi), sr, nperseg=256)
    sel = (f >= 4500) & (f <= 10000)
    if not sel.any():
        return 7000.0
    return float(f[sel][np.argmax(P[sel])])


def applica(audio, sr, riduzione_db=6.0, frequenza="auto"):
    """Restituisce (audio, numero di sibilanti abbassate)."""
    from scipy.ndimage import binary_opening
    from scipy.signal import butter, sosfiltfilt
    audio = np.asarray(audio, dtype=np.float32)
    mono = audio.ndim == 1
    x = audio[:, None] if mono else audio
    if riduzione_db <= 0 or len(x) < sr // 4 or sr < 22050:
        return audio.copy(), 0
    if x.shape[1] >= 2:
        mid = 0.5 * (x[:, 0] + x[:, 1]).astype(np.float64)
        side = 0.5 * (x[:, 0] - x[:, 1]).astype(np.float64)
    else:
        mid, side = x[:, 0].astype(np.float64), None
    centro = centro_auto(mid, sr) if frequenza == "auto" else CENTRI.get(frequenza, 7000.0)
    lo, hi = centro / LARGHEZZA, min(centro * LARGHEZZA, 0.45 * sr)
    sos = butter(3, [lo, hi], "bandpass", fs=sr, output="sos")
    banda_mid = sosfiltfilt(sos, mid)

    # quanto la banda supera il suo rapporto abituale con il resto del suono
    lb, h = _livelli(banda_mid, sr)
    lt, _ = _livelli(mid, sr)
    rel = lb - lt
    attivi = lt > np.max(lt) - 50                       # ignora i silenzi
    if attivi.sum() < 10:
        return audio.copy(), 0
    # soglia: il rapporto abituale (mediana) più un buon margine; la mediana non si sposta
    # anche se le sibilanti sono tante
    soglia = np.percentile(rel[attivi], 50) + SOPRA_DB
    eccesso = np.where(attivi, rel - soglia, 0.0)
    sibila = eccesso > 0
    # le fiammate troppo brevi sono colpi, non sibilanti
    k = max(1, int(round(DURATA_MIN_S / PASSO_S)))
    sibila = binary_opening(sibila, structure=np.ones(k, bool))
    rid = np.where(sibila, np.minimum(eccesso * 1.5 + 1.0, riduzione_db), 0.0)
    # attacco veloce, rilascio morbido
    a = 1 - np.exp(-PASSO_S / ATTACCO_S)
    r = 1 - np.exp(-PASSO_S / RILASCIO_S)
    liscia = np.empty_like(rid)
    v = 0.0
    for i, t in enumerate(rid):
        v += (a if t > v else r) * (t - v)
        liscia[i] = v
    # guadagno della banda campione per campione
    tempi = np.arange(len(liscia)) * h + int(FINESTRA_S * sr) // 2
    g_db = np.interp(np.arange(len(mid)), tempi, liscia)
    g = 10 ** (-g_db / 20)
    mid_out = mid - banda_mid * (1 - g)
    if side is not None:
        banda_side = sosfiltfilt(sos, side)
        side_out = side - banda_side * (1 - g) * QUOTA_LATI
        out = np.stack([mid_out + side_out, mid_out - side_out], axis=1)
        if x.shape[1] > 2:
            out = np.concatenate([out, x[:, 2:]], axis=1)
    else:
        out = mid_out[:, None]
    # numero di sibilanti: tratti distinti
    d = np.diff(np.concatenate(([0], sibila.astype(np.int8), [0])))
    eventi = int(np.sum(d == 1))
    out = out.astype(np.float32)
    return (out[:, 0] if mono else out), eventi
