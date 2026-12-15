"""Divisione in brani: trova le pause di una facciata registrata e la taglia.

Si guarda il volume nel tempo (finestre di 50 ms, senza il rombo sotto i
60 Hz e con una mediana che ignora clic e crepitio). La soglia del silenzio
si calcola sulla registrazione stessa, tra il fondo del disco e il livello
della musica. Una pausa è un tratto sotto soglia lungo almeno «pausa minima»;
il taglio va nel punto più silenzioso della pausa. All'inizio e alla fine si
toglie il silenzio (solco d'entrata e d'uscita), lasciandone un poco.
"""

import numpy as np

FINESTRA_S = 0.050
PASSO_S = 0.025
MARGINE_INIZIO_S = 0.3   # silenzio lasciato prima del primo brano
MARGINE_FINE_S = 1.0     # e dopo l'ultimo (le code sfumano piano)
DISSOLVENZA_S = 0.005    # ai bordi di ogni brano, contro i "tic"
BRANO_MIN_S = 20.0       # un brano più corto di così è sospetto


def inviluppo(audio, sr):
    """Livello in dB nel tempo (una riga ogni PASSO_S secondi)."""
    from scipy.ndimage import median_filter
    from scipy.signal import butter, sosfilt
    x = np.asarray(audio, dtype=np.float32)
    if x.ndim == 2:
        x = x.mean(axis=1)
    x = sosfilt(butter(2, 60, "highpass", fs=sr, output="sos"), x)
    w = max(1, int(FINESTRA_S * sr))
    h = max(1, int(PASSO_S * sr))
    n = max(0, (len(x) - w) // h + 1)
    if n == 0:
        return np.zeros(0)
    c = np.concatenate(([0.0], np.cumsum(x.astype(np.float64) ** 2)))
    inizi = np.arange(n) * h
    e = (c[inizi + w] - c[inizi]) / w
    db = 10 * np.log10(e + 1e-12)
    return median_filter(db, size=9, mode="nearest")     # ~200 ms: ignora clic e crepitio


def soglia(db):
    """Soglia del silenzio: un quarto della strada dal fondo alla musica (almeno 6 dB sopra il fondo)."""
    fondo = np.percentile(db, 3)
    musica = np.percentile(db, 80)
    return fondo + max(6.0, 0.25 * (musica - fondo))


def _pause(db, s, minimo):
    """Tratti sotto soglia lunghi almeno `minimo` finestre: [(inizio, fine)]."""
    sotto = db < s
    out = []
    i = 0
    n = len(db)
    while i < n:
        if sotto[i]:
            j = i
            while j < n and sotto[j]:
                j += 1
            if j - i >= minimo:
                out.append((i, j))
            i = j
        else:
            i += 1
    return out


def trova(audio, sr, pausa_min=1.5, brani=0):
    """Restituisce (inizio, fine, tagli) in campioni.

    inizio/fine: dove comincia il primo brano e finisce l'ultimo.
    tagli: punti di taglio tra un brano e l'altro (in ordine).
    brani: se > 0, numero di brani atteso (si scelgono le pause migliori).
    """
    n = len(audio)
    db = inviluppo(audio, sr)
    if len(db) < 10:
        return 0, n, []
    s = soglia(db)
    h = int(PASSO_S * sr)
    w = int(FINESTRA_S * sr)
    sopra = np.flatnonzero(db >= s)
    if len(sopra) == 0:
        return 0, n, []
    inizio = max(0, sopra[0] * h - int(MARGINE_INIZIO_S * sr))
    fine = min(n, sopra[-1] * h + w + int(MARGINE_FINE_S * sr))
    primo, ultimo = sopra[0], sopra[-1]

    def candidati(min_s, soglia_db):
        p = _pause(db, soglia_db, max(1, int(round(min_s / PASSO_S))))
        return [(a, b) for a, b in p if a > primo and b <= ultimo]   # solo pause fra brani

    pause = candidati(pausa_min, s)
    if brani and brani > 1 and len(pause) < brani - 1:
        # se ne servono di più: pause più corte e soglia un po' più alta
        pause = candidati(max(0.4, pausa_min / 3), s + 4)
    if brani and brani > 1 and len(pause) > brani - 1:
        # si tengono le pause più lunghe e più silenziose
        punteggio = [(b - a) * (s - db[a:b].mean() + 1) for a, b in pause]
        migliori = np.argsort(punteggio)[::-1][:brani - 1]
        pause = sorted(pause[k] for k in migliori)
    tagli = []
    for a, b in pause:
        k = a + int(np.argmin(db[a:b]))                    # il punto più silenzioso
        tagli.append(int(k * h + w // 2))
    return int(inizio), int(fine), tagli


def tratti(inizio, fine, tagli):
    """Brani come lista di (inizio, fine) in campioni."""
    punti = [inizio] + [t for t in sorted(tagli) if inizio < t < fine] + [fine]
    return [(punti[i], punti[i + 1]) for i in range(len(punti) - 1) if punti[i + 1] > punti[i]]


def taglia(audio, sr, a, b):
    """Un brano, con dissolvenze brevissime ai bordi."""
    y = np.array(audio[a:b], dtype=np.float32, copy=True)
    k = min(len(y) // 2, int(DISSOLVENZA_S * sr))
    if k > 1:
        rampa = np.linspace(0, 1, k, dtype=np.float32)
        if y.ndim == 2:
            rampa = rampa[:, None]
        y[:k] *= rampa
        y[-k:] *= rampa[::-1]
    return y


def nome_file(numero, titolo, estensione):
    """«03 - Titolo.flac», senza caratteri che i nomi dei file non accettano."""
    import re
    t = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", str(titolo or "")).strip().strip(".")
    t = t or "Brano %02d" % numero
    return "%02d - %s%s" % (numero, t[:80], estensione)
