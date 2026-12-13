"""Decrackle: toglie il crepitio fitto e leggero del vinile.

Il crepitio è fatto di migliaia di impulsi piccolissimi al secondo, troppo
fitti per ripararli uno per uno come fa il declick. Si lavora invece
sull'errore di previsione AR (la parte del suono che il modello non sa
prevedere): gli impulsi isolati che superano la soglia vengono "limati" fino
alla soglia, e la correzione viene riportata sul suono attraverso il filtro
inverso dello stesso modello. Gli attacchi veri (batteria, piatti) alzano
l'errore per più di un istante e vengono lasciati stare.
"""

import numpy as np

import declick

ORDINE = 24
BLOCCO = 2048
DENSITA_MAX = 0.25  # oltre questa quota di campioni sopra soglia in 2 ms: è un attacco
SALITA_ATTACCO = 3.0  # livello tipico dopo / prima oltre cui è l'inizio di un colpo
PROTEZIONE_S = 0.040  # secondi protetti dopo l'inizio di un colpo


def soglia(quantita):
    """quantità 0..1 -> soglia in volte il livello tipico (più quantità, soglia più bassa)."""
    return 6.5 - 1.2 * float(np.clip(quantita, 0.0, 1.0))


def _canale(x, sr, quantita, avanzamento=None):
    from scipy.ndimage import uniform_filter1d
    from scipy.signal import lfilter
    n = len(x)
    err = np.zeros(n)
    for a in range(0, n, BLOCCO):
        pa = max(0, a - ORDINE)
        b = min(n, a + BLOCCO)
        coeff = declick._ar(x[max(0, a - BLOCCO // 2):min(n, b + BLOCCO // 2)], ORDINE)
        A = None if coeff is None else np.concatenate(([1.0], -coeff))
        if A is not None:
            err[a:b] = lfilter(A, [1.0], x[pa:b])[a - pa:]
        if avanzamento and a % (BLOCCO * 64) == 0:
            avanzamento(0.6 * a / n)
    T = soglia(quantita) * declick.livello_tipico(err, sr)
    sopra = np.abs(err) > T
    if not sopra.any():
        return x, 0
    # attacchi veri: tanti campioni sopra soglia vicini tra loro...
    densita = uniform_filter1d(sopra.astype(np.float32), max(3, int(0.002 * sr)))
    # ...o un errore il cui livello tipico (la mediana, che il crepitio non sposta)
    # sale di colpo: è l'inizio di un colpo, e lo si protegge per 40 ms
    protetto = _attacchi(err, sr)
    da_limare = sopra & (densita < DENSITA_MAX) & ~protetto
    # ogni impulso: il campione sopra soglia...
    # e i campioni subito dopo: l'impulso della puntina dura qualche campione
    rovinati = da_limare.copy()
    for k in range(1, 2 + int(round(2 * quantita))):
        rovinati[k:] |= da_limare[:-k]
    idx = np.flatnonzero(rovinati)
    buoni = np.flatnonzero(~rovinati)
    if len(idx) == 0 or len(buoni) < 2:
        return x, 0
    y = x.copy()
    y[idx] = _interpola(buoni, x[buoni], idx)
    if avanzamento:
        avanzamento(1.0)
    return y, int(da_limare.sum())


def _interpola(xb, yb, xi):
    """Interpolazione cubica (Catmull-Rom) dai campioni buoni attorno a ogni buco."""
    j = np.searchsorted(xb, xi)                 # primo buono dopo
    j = np.clip(j, 2, len(xb) - 2)
    x0, x1, x2, x3 = xb[j - 2], xb[j - 1], xb[j], xb[j + 1]
    y0, y1, y2, y3 = yb[j - 2], yb[j - 1], yb[j], yb[j + 1]
    h = np.maximum(x2 - x1, 1)
    t = np.clip((xi - x1) / h, 0.0, 1.0)
    m1 = (y2 - y0) / np.maximum(x2 - x0, 1) * h
    m2 = (y3 - y1) / np.maximum(x3 - x1, 1) * h
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * y1 + (t3 - 2 * t2 + t) * m1
            + (-2 * t3 + 3 * t2) * y2 + (t3 - t2) * m2)


def _attacchi(err, sr):
    """Zone da non toccare: i 40 ms dopo ogni salita brusca del livello tipico dell'errore."""
    from scipy.ndimage import maximum_filter1d, median_filter
    pezzo = 32
    n = len(err)
    m = n // pezzo
    if m < 8:
        return np.zeros(n, dtype=bool)
    med = np.median(np.abs(err[:m * pezzo]).reshape(m, pezzo), axis=1)
    k = max(3, int(0.010 * sr / pezzo))                      # ~10 ms di pezzetti
    prima = median_filter(med, size=k, origin=k // 2, mode="nearest")    # finestra che finisce prima
    dopo = median_filter(med, size=k, origin=-(k // 2) + 1 - (k % 2 == 0), mode="nearest")
    prima = np.concatenate((np.full(1, prima[0]), prima[:-1]))
    salita = dopo > SALITA_ATTACCO * (prima + 1e-12)
    lung = max(2, int(PROTEZIONE_S * sr / pezzo))
    zona = maximum_filter1d(salita.astype(np.uint8), lung, origin=-(lung // 2)) > 0
    zona = np.repeat(zona, pezzo)
    return np.concatenate((zona, np.full(n - len(zona), zona[-1])))


def applica(audio, sr, quantita=0.5, avanzamento=None):
    """Toglie il crepitio da tutti i canali. Restituisce (audio, campioni limati)."""
    audio = np.asarray(audio, dtype=np.float32)
    mono = audio.ndim == 1
    if mono:
        audio = audio[:, None]
    if quantita <= 0 or len(audio) < BLOCCO:
        return (audio[:, 0] if mono else audio).copy(), 0
    out = np.empty_like(audio)
    tot = 0
    nc = audio.shape[1]
    for c in range(nc):
        av = (lambda f, c=c: avanzamento((c + f) / nc)) if avanzamento else None
        y, k = _canale(audio[:, c].astype(np.float64), sr, quantita, av)
        out[:, c] = y.astype(np.float32)
        tot += k
    if avanzamento:
        avanzamento(1.0)
    return (out[:, 0] if mono else out), tot
