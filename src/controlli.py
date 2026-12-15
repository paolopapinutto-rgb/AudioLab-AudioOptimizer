"""Controlli sul file da trattare: già distorto, già schiacciato, uguale al riferimento."""

import numpy as np

import analisi
import eq_match

LUFS_FORTE = -9.0       # file già molto forte...
PLR_BASSO = 8.0         # ...e con poca dinamica (true peak - LUFS, in dB): già schiacciato
TOSATI_MINIMO = 10      # tratti fermi al massimo oltre i quali si avvisa...
TOSATI_AL_MINUTO = 30   # ...purché siano frequenti: qualche "piano" sparso è il segno di un
                        # limiter (anche quello di AudioOptimizer a -1 dBTP), non di un file rovinato


def avvisi(profilo_file, profilo_rif=None):
    """Lista di (codice, testo) da mostrare all'utente."""
    out = []
    t = profilo_file.get("tratti_tosati") or 0
    minuti = max(float(profilo_file.get("durata") or 60.0), 1.0) / 60.0
    if t >= TOSATI_MINIMO and t / minuti >= TOSATI_AL_MINUTO:
        out.append(("tosato", "Già distorto: %d punti tosati (clipping), l'elaborazione "
                              "non può ripararli." % t))
    lufs, tp = profilo_file.get("lufs"), profilo_file.get("true_peak_db")
    if lufs is not None and tp is not None and lufs >= LUFS_FORTE and tp - lufs <= PLR_BASSO:
        out.append(("schiacciato", "Già forte e schiacciato (%.1f LUFS, %.1f dB di dinamica): "
                                   "alzarlo peggiora il suono, tieni «Non schiacciare» acceso."
                                   % (lufs, tp - lufs)))
    if profilo_rif is not None and uguale(profilo_file, profilo_rif):
        out.append(("uguale", "Sembra lo stesso brano del riferimento."))
    return out


def uguale(p1, p2):
    """Stessa durata, stesso volume e curve quasi identiche."""
    d1, d2 = p1.get("durata"), p2.get("durata")
    if d1 is None or d2 is None or abs(d1 - d2) > 1.0:
        return False
    l1, l2 = p1.get("lufs"), p2.get("lufs")
    if l1 is None or l2 is None or abs(l1 - l2) > 0.5:
        return False
    n = min(len(p1["frequenze"]), len(p2["frequenze"]))
    f = np.asarray(p1["frequenze"][:n], dtype=float)
    a = eq_match.normalizza(f, p1["mid_db"][:n])
    b = eq_match.normalizza(f, p2["mid_db"][:n])
    sel = (f >= 40) & (f <= 16000)
    return float(np.median(np.abs(a[sel] - b[sel]))) < 0.3


def testo_breve(lista):
    nomi = {"tosato": "già distorto", "schiacciato": "già schiacciato", "uguale": "uguale al riferimento"}
    return ", ".join(nomi.get(c, c) for c, _ in lista)
