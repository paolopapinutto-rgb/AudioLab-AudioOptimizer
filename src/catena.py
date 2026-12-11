"""Catena di elaborazione: EQ match, poi volume (LUFS) e limiter.

Usata sia per il singolo file sia (più avanti) per l'elaborazione in serie.
"""

import eq_match
import loudness

PREDEFINITE = {
    "eq_quantita": 0.7,        # 0..1
    "eq_dettaglio": "medio",   # morbido / medio / preciso
    "volume": "riferimento",   # riferimento / scelto / invariato
    "lufs_scelto": -14.0,
    "tetto_db": -1.0,
}

TETTI = [-0.1, -0.3, -0.5, -1.0, -1.5, -2.0]


def impostazioni(**modifiche):
    d = dict(PREDEFINITE)
    d.update(modifiche)
    return d


def lufs_obiettivo(imp, profilo_rif):
    if imp["volume"] == "scelto":
        return float(imp["lufs_scelto"])
    if imp["volume"] == "riferimento" and profilo_rif and profilo_rif.get("lufs") is not None:
        return float(profilo_rif["lufs"])
    return None


def elabora(audio, sr, profilo_rif, profilo_file, imp):
    """Restituisce (audio elaborato, info)."""
    info = {"eq": False}
    if profilo_rif is not None and imp["eq_quantita"] > 0:
        f, d, _, _ = eq_match.correzione(profilo_rif, profilo_file,
                                         imp["eq_dettaglio"], imp["eq_quantita"])
        audio, _ = eq_match.applica(audio, sr, f, d, profilo_file.get("lufs"),
                                    proteggi_picchi=False)
        info["eq"] = True
    audio, vol = loudness.applica(audio, sr, lufs_obiettivo(imp, profilo_rif), imp["tetto_db"])
    info.update(vol)
    return audio, info


DURATA_ANTEPRIMA = 30.0  # secondi


def estratto(audio, sr, inizio_s, durata_s=DURATA_ANTEPRIMA):
    n = len(audio)
    lun = min(n, int(durata_s * sr))
    a = int(max(0.0, inizio_s) * sr)
    a = max(0, min(a, n - lun))
    return audio[a:a + lun], a / sr


def elabora_anteprima(pezzo, sr, profilo_rif, profilo_file, imp):
    """Come `elabora`, ma su un estratto: il guadagno del volume è quello che
    avrebbe il brano intero, così l'ascolto corrisponde al file salvato."""
    import numpy as np
    if len(pezzo) < int(0.5 * sr):
        return np.asarray(pezzo, dtype=np.float32).copy(), {}
    lufs_pezzo = loudness.misura_lufs(pezzo, sr)
    if profilo_rif is not None and imp["eq_quantita"] > 0:
        f, d, _, _ = eq_match.correzione(profilo_rif, profilo_file,
                                         imp["eq_dettaglio"], imp["eq_quantita"])
        pezzo, _ = eq_match.applica(pezzo, sr, f, d, lufs_pezzo, proteggi_picchi=False)
    return loudness.applica(pezzo, sr, lufs_obiettivo(imp, profilo_rif), imp["tetto_db"],
                            lufs_attuale=profilo_file.get("lufs"), correggi=False)
