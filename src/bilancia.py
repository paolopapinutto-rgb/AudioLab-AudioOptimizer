"""Bilancia sinistra e destra: porta i due canali allo stesso volume.

Nei vinili capita spesso che un canale suoni un po' più forte (testina,
preamplificatore). Si misura il volume di ciascun canale come i LUFS (con
la stessa pesatura e senza i silenzi) e si corregge con un guadagno fisso:
metà differenza su un canale e metà sull'altro, così il volume generale non
cambia. Differenze minime si lasciano stare; differenze troppo grandi di
solito sono un mix fatto apposta (strumenti tutti da una parte) e non si
toccano.
"""

import numpy as np

MINIMO_DB = 0.2     # sotto: niente da correggere
MASSIMO_DB = 6.0    # sopra: probabilmente voluto, non si corregge


def misura(audio, sr):
    """Differenza destra - sinistra in dB (positiva: destra più forte), o None."""
    import pyloudnorm
    a = np.asarray(audio, dtype=np.float32)
    if a.ndim != 2 or a.shape[1] < 2 or len(a) < int(0.4 * sr):
        return None
    m = pyloudnorm.Meter(sr)
    try:
        sx = m.integrated_loudness(a[:, 0])
        dx = m.integrated_loudness(a[:, 1])
    except ValueError:
        return None
    if not (np.isfinite(sx) and np.isfinite(dx)):
        return None
    return float(dx - sx)


def da_correggere(diff):
    return diff is not None and MINIMO_DB <= abs(diff) <= MASSIMO_DB


def applica(audio, diff):
    """Corregge la differenza `diff` (destra - sinistra, dB). Restituisce l'audio."""
    a = np.asarray(audio, dtype=np.float32)
    if not da_correggere(diff) or a.ndim != 2 or a.shape[1] < 2:
        return a.copy()
    out = a.copy()
    out[:, 0] *= 10 ** (diff / 40)       # sinistra su di metà
    out[:, 1] *= 10 ** (-diff / 40)      # destra giù di metà
    return out


def descrizione(diff):
    """Testo per l'interfaccia."""
    if diff is None:
        return "Canali: misura non disponibile"
    if abs(diff) < MINIMO_DB:
        return "Sinistra e destra sono già allo stesso livello"
    lato = "Destra" if diff > 0 else "Sinistra"
    testo = "%s più forte di %s dB" % (lato, ("%.1f" % abs(diff)).replace(".", ","))
    if abs(diff) > MASSIMO_DB:
        testo += ": troppo per uno squilibrio, sembra un mix fatto così (non si corregge)"
    return testo
