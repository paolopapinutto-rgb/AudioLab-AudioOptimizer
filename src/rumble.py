"""Anti-rumble: toglie il rombo del giradischi.

Il motore e i dischi ondulati producono un rumore sotto i 20 Hz (rombo e
"pompaggio" del cono del woofer) che non si sente come musica ma ruba
margine al limiter. Un passa-alto a fase zero lo toglie senza spostare i
bassi veri: a 40 Hz la perdita è sotto 0,1 dB.
"""

import numpy as np

FREQUENZA = 22.0   # Hz: taglio del filtro
ORDINE = 4         # applicato avanti e indietro: pendenza doppia, fase zero


def applica(audio, sr, frequenza=FREQUENZA):
    """Passa-alto a fase zero su tutti i canali."""
    from scipy.signal import butter, sosfiltfilt
    audio = np.asarray(audio, dtype=np.float32)
    if len(audio) < sr // 10:
        return audio.copy()
    sos = butter(ORDINE, frequenza, btype="highpass", fs=sr, output="sos")
    return sosfiltfilt(sos, audio, axis=0).astype(np.float32)
