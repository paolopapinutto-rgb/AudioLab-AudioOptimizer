"""Ambienza: un riverbero leggero per i file troppo secchi.

Aggiunge un po' di "stanza" attorno al suono. Il riverbero è una risposta
all'impulso sintetica (rumore che si spegne, con gli alti che si spengono
prima, come in un ambiente vero) applicata per convoluzione. Resta discreto:
non tocca i bassi (sotto ~250 Hz niente coda, così restano puliti) e sta più
sui lati che al centro, così voce e cassa restano definite.
"""

import numpy as np

# tipo: (nome, tempo di riverbero RT60 in s, predelay in ms, smorzamento degli alti 0..1)
TIPI = {
    "stanza": ("Stanza", 0.55, 8.0, 0.55),
    "sala": ("Sala", 1.6, 22.0, 0.45),
    "piatto": ("Piatto", 1.2, 0.0, 0.25),
}
F_BASSI = 250.0        # sotto: niente coda
F_ALTI = 9000.0        # sopra: la coda si attenua (meno "sibilo")
QUOTA_CENTRO = 0.5     # il riverbero del centro è la metà di quello dei lati


def risposta(sr, tipo="stanza", seme=7):
    """Risposta all'impulso stereo (n, 2), normalizzata a energia 1 per canale."""
    from scipy.signal import butter, sosfilt
    _, rt60, pre_ms, smorza = TIPI.get(tipo, TIPI["stanza"])
    n = int(sr * min(3.0, rt60 * 1.3)) + 1
    pre = int(sr * pre_ms / 1000)
    t = np.arange(n) / sr
    rng = np.random.default_rng(seme)
    ir = np.zeros((pre + n, 2))
    for c in range(2):
        rumore = rng.standard_normal(n)
        # tre bande, ognuna con il suo tempo di decadimento (gli alti finiscono prima)
        bande = (
            sosfilt(butter(2, 1500, "lowpass", fs=sr, output="sos"), rumore),
            sosfilt(butter(2, [1500, 5000], "bandpass", fs=sr, output="sos"), rumore),
            sosfilt(butter(2, 5000, "highpass", fs=sr, output="sos"), rumore),
        )
        coda = np.zeros(n)
        for banda, fattore in zip(bande, (1.0, 1.0 - 0.5 * smorza, 1.0 - smorza)):
            rt = max(0.08, rt60 * fattore)
            coda += banda * np.exp(-6.91 * t / rt)          # -60 dB in rt secondi
        coda *= 1 - np.exp(-t / 0.004)                        # attacco morbido
        ir[pre:, c] = coda
    # qualche prima riflessione, diversa a sinistra e a destra
    for ms, g, c in ((11, 0.5, 0), (13, 0.45, 1), (19, 0.35, 1), (23, 0.3, 0), (29, 0.25, 0), (31, 0.22, 1)):
        i = pre + int(sr * ms * (0.6 if tipo == "stanza" else 1.0) / 1000)
        if i < len(ir):
            ir[i, c] += g * np.sqrt(np.mean(ir[pre:pre + int(0.05 * sr), c] ** 2) + 1e-12) * 20
    ir /= np.sqrt(np.sum(ir ** 2, axis=0, keepdims=True)) + 1e-12
    return ir.astype(np.float32)


def livello_db(quantita):
    """quantità 0..1 -> livello del riverbero in dB rispetto al suono (da -30 a -10 dB)."""
    return -30.0 + 20.0 * float(np.clip(quantita, 0.0, 1.0))


def applica(audio, sr, quantita=0.25, tipo="stanza"):
    """Aggiunge l'ambienza. Restituisce l'audio (stessa lunghezza)."""
    from scipy.signal import butter, oaconvolve, sosfiltfilt
    audio = np.asarray(audio, dtype=np.float32)
    mono = audio.ndim == 1
    x = np.stack([audio, audio], axis=1) if mono else audio
    if quantita <= 0 or len(x) < sr // 10 or x.shape[1] != 2:
        return audio.copy()
    # cosa entra nel riverbero: niente bassi, alti un po' attenuati, più lati che centro
    sos = butter(2, [F_BASSI, F_ALTI], "bandpass", fs=sr, output="sos")
    m = 0.5 * (x[:, 0] + x[:, 1]) * QUOTA_CENTRO
    s = 0.5 * (x[:, 0] - x[:, 1])
    ingresso = sosfiltfilt(sos, np.stack([m + s, m - s], axis=1), axis=0)
    ir = risposta(sr, tipo)
    n = len(x)
    bagnato = np.stack([oaconvolve(ingresso[:, c], ir[:, c])[:n] for c in range(2)], axis=1)
    # livello: rispetto all'energia del suono in ingresso
    e_x = np.sqrt(np.mean(np.asarray(x, np.float64) ** 2)) + 1e-12
    e_b = np.sqrt(np.mean(bagnato ** 2)) + 1e-12
    g = 10 ** (livello_db(quantita) / 20) * e_x / e_b
    out = (x + g * bagnato).astype(np.float32)
    return out[:, 0] if mono else out
