"""Calore: saturazione leggera (armoniche) ed enfasi sui medio-bassi.

- "Nastro": saturazione simmetrica (armoniche dispari), morbida, con un filo
  di arrotondamento sugli altissimi.
- "Valvola": saturazione asimmetrica (armoniche pari), più "piena".

La saturazione lavora sovracampionata 4x per non creare distorsioni sgradevoli
(aliasing) e viene miscelata con il segnale originale. Il volume viene poi
sistemato dalla fase loudness.
"""

import numpy as np

CARATTERI = {
    "nastro": "Nastro",
    "valvola": "Valvola",
}
SPINTA_MAX_DB = 9.0     # spinta nella saturazione al 100%
MISCELA_MAX = 0.6       # quanto segnale saturato al 100%
ENFASI_MAX_DB = 2.0     # medio-bassi (intorno a 200 Hz) al 100%


def _satura(x, spinta, carattere):
    if carattere == "valvola":
        b = 0.25  # asimmetria: armoniche pari
        y = np.tanh(spinta * (x + b)) - np.tanh(spinta * b)
        return y / (spinta * (1 - np.tanh(spinta * b) ** 2))
    return np.tanh(spinta * x) / spinta


def _enfasi(audio, sr, db):
    """Leggero rialzo a campana intorno a 200 Hz (filtro peaking, Q basso)."""
    from scipy.signal import sosfiltfilt
    f0, q = 200.0, 0.7
    w0 = 2 * np.pi * f0 / sr
    al = np.sin(w0) / (2 * q)
    # filtfilt: fase zero, ma il filtro passa due volte, quindi metà guadagno per passata
    A2 = 10 ** (db / 80)
    b = np.array([1 + al * A2, -2 * np.cos(w0), 1 - al * A2])
    a = np.array([1 + al / A2, -2 * np.cos(w0), 1 - al / A2])
    sos = np.concatenate([b / a[0], a / a[0]])[None, :]
    return sosfiltfilt(sos, audio, axis=0)


def applica(audio, sr, quantita=0.0, carattere="nastro"):
    from scipy.signal import resample_poly
    audio = np.asarray(audio, dtype=np.float32)
    if quantita <= 0:
        return audio.copy()
    x = audio.astype(np.float64)
    if ENFASI_MAX_DB * quantita > 0.01:
        x = _enfasi(x, sr, ENFASI_MAX_DB * quantita)

    # livello di lavoro: la spinta si riferisce ai passaggi più forti del brano
    rif = np.percentile(np.abs(x), 99.5) + 1e-9
    spinta = 10 ** (SPINTA_MAX_DB * quantita / 20)
    miscela = MISCELA_MAX * quantita
    out = np.empty_like(x)
    passo, bordo = 1 << 17, 64
    n = len(x)
    for a in range(0, n, passo):
        pa, pb = max(0, a - bordo), min(n, a + passo + bordo)
        seg = x[pa:pb] / rif
        up = resample_poly(seg, 4, 1, axis=0)
        sat = _satura(up, spinta, carattere)
        if carattere == "nastro":
            sat = 0.85 * sat + 0.15 * np.roll(sat, 1, axis=0)  # filo di morbidezza sugli altissimi
        giu = resample_poly(sat, 1, 4, axis=0)[: pb - pa] * rif
        i0 = a - pa
        q = min(passo, n - a)
        out[a:a + q] = (1 - miscela) * x[a:a + q] + miscela * giu[i0:i0 + q]
    return out.astype(np.float32)


def armoniche(audio, sr, f0=1000.0):
    """Per le prove: livello (dB rispetto alla fondamentale) di 2a e 3a armonica."""
    x = np.asarray(audio, dtype=np.float64)
    if x.ndim > 1:
        x = x[:, 0]
    w = np.hanning(len(x))
    X = np.abs(np.fft.rfft(x * w))
    f = np.fft.rfftfreq(len(x), 1 / sr)

    def liv(fr):
        i = np.argmin(np.abs(f - fr))
        return X[max(0, i - 3):i + 4].max()
    fond = liv(f0)
    return 20 * np.log10(liv(2 * f0) / fond + 1e-12), 20 * np.log10(liv(3 * f0) / fond + 1e-12)
