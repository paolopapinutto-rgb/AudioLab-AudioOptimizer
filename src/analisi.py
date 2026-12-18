"""Analisi di un brano di riferimento e profilo salvabile.

Misura:
- curva di frequenza media (Mid e Side), ammorbidita a 1/3 di ottava,
  su punti a 1/12 di ottava tra 20 Hz e 20 kHz; le parti di silenzio
  non vengono contate;
- la stessa curva e l'ampiezza stereo misurate solo sulle parti forti del
  brano (drop, ritornelli: zone di qualche secondo sopra la media), come fa
  Matchering: intro, break e finali non spostano la correzione;
- ampiezza stereo per bande (rapporto Side/Mid) e correlazione L/R;
- loudness integrato (LUFS, ITU-R BS.1770), true peak, picco, RMS e
  crest factor.
"""

import datetime
import json
import os

import numpy as np

TIPO_PROFILO = "AudioOptimizer profilo"
VERSIONE_FORMATO = 1

# punti della curva: 1/12 di ottava da 20 Hz a 20 kHz
FREQUENZE = 20.0 * 2.0 ** (np.arange(0, 120) / 12.0)
FREQUENZE = FREQUENZE[FREQUENZE <= 20000.0]

# bande per l'ampiezza stereo
BANDE_STEREO = [20, 120, 250, 500, 1000, 2000, 4000, 8000, 20000]

_N_FFT = 8192
_HOP = 4096
_BLOCCO_FRAME = 256          # frame elaborati insieme (limita la memoria)
_SILENZIO_ASSOLUTO_DB = -60  # frame più bassi di così: silenzio
_SILENZIO_RELATIVO_DB = 40   # o più bassi di così rispetto alle parti forti
_FORTI_SECONDI = 3.0         # finestra che decide se una zona è forte
_FORTI_MINIMO = 0.10         # parti forti sotto il 10% del brano analizzato:
_FORTI_MINIMO_S = 3.0        # o sotto 3 secondi: si usa tutto il brano


def _db(x, minimo=1e-20):
    return 10.0 * np.log10(np.maximum(x, minimo))


def _stereo(audio):
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1:
        audio = audio[:, None]
    if audio.shape[1] == 1:
        return audio[:, 0], audio[:, 0]
    return audio[:, 0], audio[:, 1]


def _frame(x, inizio, quanti):
    """Matrice (quanti, N_FFT) di frame a partire dal frame `inizio`."""
    from numpy.lib.stride_tricks import sliding_window_view
    a = inizio * _HOP
    b = min(len(x), a + (quanti - 1) * _HOP + _N_FFT)
    seg = x[a:b]
    if len(seg) < _N_FFT:
        seg = np.pad(seg, (0, _N_FFT - len(seg)))
    return sliding_window_view(seg, _N_FFT)[::_HOP][:quanti]


def _parti_forti(energie, validi, sr):
    """Frame delle zone forti: energia media su qualche secondo sopra la media
    (in potenza) delle parti non silenziose. Se sono troppo poche, tutte."""
    from scipy.ndimage import uniform_filter1d
    k = max(1, int(round(_FORTI_SECONDI * sr / _HOP)))
    media_mobile = uniform_filter1d(energie, size=k, mode="nearest")
    soglia = float(np.mean(media_mobile[validi]))
    forti = validi & (media_mobile >= soglia)
    quanti = int(np.sum(forti))
    if quanti < _FORTI_MINIMO * np.sum(validi) or quanti * _HOP < _FORTI_MINIMO_S * sr:
        return validi.copy()
    return forti


def _spettri(sx, dx, sr):
    """Potenza media per bin di Mid e Side, sui frame non silenziosi e sulle
    sole parti forti. Restituisce (freq, pm, ps, pm_forti, ps_forti, validi, forti)."""
    n = len(sx)
    n_frame = max(1, 1 + (n - _N_FFT) // _HOP) if n >= _N_FFT else 1
    finestra = np.hanning(_N_FFT).astype(np.float32)
    norm = 1.0 / (np.sum(finestra ** 2) * _N_FFT)

    # 1) energia di ogni frame (per escludere il silenzio e trovare le parti forti)
    energie = np.empty(n_frame)
    for i in range(0, n_frame, _BLOCCO_FRAME):
        q = min(_BLOCCO_FRAME, n_frame - i)
        fs = _frame(sx, i, q)
        fd = _frame(dx, i, q)
        energie[i:i + q] = 0.5 * (np.mean(fs.astype(np.float64) ** 2, axis=1)
                                  + np.mean(fd.astype(np.float64) ** 2, axis=1))
    edb = _db(energie)
    forte = np.percentile(edb, 90)
    validi = (edb > _SILENZIO_ASSOLUTO_DB) & (edb > forte - _SILENZIO_RELATIVO_DB)
    if not np.any(validi):
        validi[:] = True
    forti = _parti_forti(energie, validi, sr)

    # 2) spettri medi (tutto il brano e parti forti nello stesso passaggio)
    pm = np.zeros(_N_FFT // 2 + 1)
    ps = np.zeros(_N_FFT // 2 + 1)
    pm_f = np.zeros(_N_FFT // 2 + 1)
    ps_f = np.zeros(_N_FFT // 2 + 1)
    conta = conta_f = 0
    for i in range(0, n_frame, _BLOCCO_FRAME):
        q = min(_BLOCCO_FRAME, n_frame - i)
        sel = validi[i:i + q]
        if not np.any(sel):
            continue
        sel_f = forti[i:i + q][sel]
        fs = _frame(sx, i, q)[sel]
        fd = _frame(dx, i, q)[sel]
        m2 = np.abs(np.fft.rfft((fs + fd) * 0.5 * finestra, axis=1)) ** 2
        s2 = np.abs(np.fft.rfft((fs - fd) * 0.5 * finestra, axis=1)) ** 2
        pm += np.sum(m2, axis=0)
        ps += np.sum(s2, axis=0)
        if np.any(sel_f):
            pm_f += np.sum(m2[sel_f], axis=0)
            ps_f += np.sum(s2[sel_f], axis=0)
        conta += int(np.sum(sel))
        conta_f += int(np.sum(sel_f))
    pm *= norm / conta
    ps *= norm / conta
    pm_f *= norm / max(conta_f, 1)
    ps_f *= norm / max(conta_f, 1)
    freq = np.fft.rfftfreq(_N_FFT, 1.0 / sr)
    return freq, pm, ps, pm_f, ps_f, validi, forti


def _curva(freq, potenza, centri):
    """Media a 1/3 di ottava attorno a ogni centro (in dB)."""
    fattore = 2.0 ** (1.0 / 6.0)
    out = np.empty(len(centri))
    for k, fc in enumerate(centri):
        sel = (freq >= fc / fattore) & (freq <= fc * fattore)
        if np.any(sel):
            out[k] = np.mean(potenza[sel])
        else:
            out[k] = np.interp(fc, freq, potenza)
    return _db(out)


def _larghezze(freq, pm, ps, sr):
    bande = []
    limite = sr / 2.0
    for da, a in zip(BANDE_STEREO[:-1], BANDE_STEREO[1:]):
        if da >= limite:
            break
        sel = (freq >= da) & (freq < min(a, limite))
        em, es = np.sum(pm[sel]), np.sum(ps[sel])
        larghezza = float(np.sqrt(es / em)) if em > 0 else 0.0
        bande.append({"da": da, "a": a, "larghezza": round(larghezza, 4)})
    return bande


def _correlazione(sx, dx, validi):
    num = den_s = den_d = 0.0
    for i in np.flatnonzero(validi):
        a = i * _HOP
        b = min(len(sx), a + _HOP)
        s = sx[a:b].astype(np.float64)
        d = dx[a:b].astype(np.float64)
        num += float(np.dot(s, d))
        den_s += float(np.dot(s, s))
        den_d += float(np.dot(d, d))
    if den_s <= 0 or den_d <= 0:
        return 1.0
    return num / np.sqrt(den_s * den_d)


def _true_peak(audio):
    """Picco con sovracampionamento 4x (approssima il true peak)."""
    from scipy.signal import resample_poly
    picco = 0.0
    passo = 1 << 18
    bordo = 64
    for c in range(audio.shape[1]):
        x = audio[:, c]
        for a in range(0, len(x), passo):
            pa = max(0, a - bordo)
            seg = x[pa:min(len(x), a + passo + bordo)].astype(np.float64)
            up = resample_poly(seg, 4, 1)
            inizio = (a - pa) * 4
            fine = inizio + min(passo, len(x) - a) * 4
            picco = max(picco, float(np.max(np.abs(up[inizio:fine]))))
    return picco


def tratti_tosati(audio, minimo=3):
    """Quanti tratti di almeno `minimo` campioni consecutivi sono fermi al massimo
    (clipping digitale). Conta solo se il massimo è vicino al fondo scala."""
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1:
        audio = audio[:, None]
    if not len(audio):
        return 0
    massimo = float(np.max(np.abs(audio)))
    if massimo < 0.89:  # sotto -1 dBFS non è clipping digitale
        return 0
    soglia = massimo * 0.9995
    totale = 0
    for c in range(audio.shape[1]):
        m = np.abs(audio[:, c]) >= soglia
        if not m.any():
            continue
        d = np.diff(np.concatenate(([0], m.view(np.int8), [0])))
        inizi = np.flatnonzero(d == 1)
        fini = np.flatnonzero(d == -1)
        totale += int(np.sum((fini - inizi) >= minimo))
    return totale


def _lufs(audio, sr):
    import pyloudnorm
    meter = pyloudnorm.Meter(sr)
    if len(audio) < int(0.4 * sr):
        return None
    v = meter.integrated_loudness(np.asarray(audio, dtype=np.float32))
    return None if not np.isfinite(v) else float(v)


def _sbilanciamento(audio, sr):
    import bilancia
    d = bilancia.misura(audio, sr)
    return None if d is None else round(d, 2)


def analizza(audio, sr, nome_brano=""):
    """Analizza l'audio (float32 [campioni, canali]) e restituisce il profilo."""
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1:
        audio = audio[:, None]
    sx, dx = _stereo(audio)

    freq, pm, ps, pm_f, ps_f, validi, forti = _spettri(sx, dx, sr)
    centri = FREQUENZE[FREQUENZE < sr / 2.0]

    picco = float(np.max(np.abs(audio))) if len(audio) else 0.0
    ms = 0.0
    n = 0
    for i in np.flatnonzero(validi):
        blocco = audio[i * _HOP:(i + 1) * _HOP].astype(np.float64)
        ms += float(np.sum(blocco ** 2))
        n += blocco.size
    rms = np.sqrt(ms / n) if n else 0.0

    def r(x, cifre=2):
        return None if x is None else round(float(x), cifre)

    return {
        "tipo": TIPO_PROFILO,
        "versione_formato": VERSIONE_FORMATO,
        "creato": datetime.datetime.now().isoformat(timespec="seconds"),
        "brano": nome_brano,
        "frequenza_campionamento": int(sr),
        "canali": int(audio.shape[1]),
        "durata": r(len(audio) / sr),
        "parte_analizzata": r(float(np.mean(validi)), 3),
        "parte_forte": r(float(np.mean(forti)), 3),
        "lufs": r(_lufs(audio, sr)),
        "true_peak_db": r(_db(_true_peak(audio) ** 2)),
        "picco_db": r(_db(picco ** 2)),
        "rms_db": r(_db(rms ** 2)),
        "crest_db": r(_db(picco ** 2) - _db(rms ** 2)),
        "correlazione": r(_correlazione(sx, dx, validi), 3),
        "sbilanciamento_db": _sbilanciamento(audio, sr),
        "tratti_tosati": tratti_tosati(audio),
        "bande_stereo": _larghezze(freq, pm, ps, sr),
        "frequenze": [round(float(f), 2) for f in centri],
        "mid_db": [round(float(v), 2) for v in _curva(freq, pm, centri)],
        "side_db": [round(float(v), 2) for v in _curva(freq, ps, centri)],
        "bande_stereo_forti": _larghezze(freq, pm_f, ps_f, sr),
        "mid_db_forti": [round(float(v), 2) for v in _curva(freq, pm_f, centri)],
        "side_db_forti": [round(float(v), 2) for v in _curva(freq, ps_f, centri)],
    }


def usa_forti(*profili):
    """True se tutti i profili hanno le misure sulle parti forti (profili
    creati dalla 0.13 in poi): solo allora si confrontano quelle."""
    return all(p is not None and "mid_db_forti" in p for p in profili)


def dato(profilo, chiave, forti=True):
    """mid_db, side_db o bande_stereo: la versione delle parti forti se c'è
    (e `forti` è vero), altrimenti quella di tutto il brano."""
    if forti and (chiave + "_forti") in profilo:
        return profilo[chiave + "_forti"]
    return profilo[chiave]


def salva_profilo(profilo, percorso, versione_app=""):
    p = dict(profilo)
    if versione_app:
        p["versione_app"] = versione_app
    with open(percorso, "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=1)


def apri_profilo(percorso):
    with open(percorso, "r", encoding="utf-8") as f:
        p = json.load(f)
    if not isinstance(p, dict) or p.get("tipo") != TIPO_PROFILO:
        raise ValueError("Il file non è un profilo di AudioOptimizer:\n%s" % percorso)
    if p.get("versione_formato", 0) > VERSIONE_FORMATO:
        raise ValueError("Il profilo è stato creato da una versione più recente del programma.")
    return p


def nome_profilo_proposto(percorso_brano):
    return os.path.splitext(percorso_brano)[0] + ".profilo.json"
