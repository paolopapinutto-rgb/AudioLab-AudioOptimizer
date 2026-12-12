"""Loudness e limiter.

Porta il file al LUFS voluto tenendo i picchi veri (true peak, misurati con
sovracampionamento 4x) sotto il tetto scelto, in due stadi:

1. un limiter con anticipo (lookahead) breve e release adattivo (veloce dopo
   un picco isolato, così il volume non "si siede"; lento sulle parti forti
   continue, così non pompa) porta i picchi fino a CLIP_DB sopra il tetto;
2. un clipper morbido sovracampionato toglie questi ultimi CLIP_DB solo alle
   punte (quelle brevissime che l'orecchio non nota), così il limiter lavora
   meno e i transienti restano aperti;
3. un limiter di sicurezza ferma i piccoli sforamenti rimasti.

Con "non schiacciare" il volume finale viene abbassato quanto basta perché il
limiter non lavori più di MAX_SCHIACCIO dB nei punti forti.
"""

import numpy as np

SOVRACAMPIONAMENTO = 4
LOOKAHEAD_MS = 3.0
RELEASE_VELOCE_MS = 40.0    # dopo un picco isolato
RELEASE_LENTO_MS = 350.0    # sulle parti forti continue
MEDIA_LENTA_MS = 60.0       # finestra che distingue picchi isolati da parti continue
BLOCCO = 64                 # campioni per passo del release
CLIP_DB = 2.0               # dB che il clipper può togliere alle punte
GINOCCHIO_DB = 1.0          # il clipper comincia ad agire 1 dB sotto il tetto
MAX_SCHIACCIO = 3.0         # "non schiacciare": limiter al massimo 3 dB nei punti forti


def misura_lufs(audio, sr):
    import pyloudnorm
    audio = np.asarray(audio, dtype=np.float32)
    if len(audio) < int(0.4 * sr):
        return None
    v = pyloudnorm.Meter(sr).integrated_loudness(audio)
    return float(v) if np.isfinite(v) else None


def picchi_veri(audio, soglia=None):
    """Per ogni campione, il picco (tra i canali) con sovracampionamento 4x.

    Con `soglia`, i tratti con campioni sotto metà soglia (-6 dB) usano il
    picco del campione: lì i picchi tra i campioni non possono arrivare alla
    soglia, e si risparmia tempo."""
    from scipy.signal import resample_poly
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1:
        audio = audio[:, None]
    n = len(audio)
    out = np.zeros(n, dtype=np.float32)
    passo, bordo = 1 << 15, 64
    for c in range(audio.shape[1]):
        x = audio[:, c]
        for a in range(0, n, passo):
            if soglia is not None:
                tratto = np.abs(x[a:a + passo])
                if float(tratto.max(initial=0.0)) < 0.5 * soglia:
                    np.maximum(out[a:a + len(tratto)], tratto, out=out[a:a + len(tratto)])
                    continue
            pa = max(0, a - bordo)
            pb = min(n, a + passo + bordo)
            up = resample_poly(x[pa:pb].astype(np.float64), SOVRACAMPIONAMENTO, 1)
            quanti = min(passo, n - a)
            i0 = (a - pa) * SOVRACAMPIONAMENTO
            blocco = np.abs(up[i0:i0 + quanti * SOVRACAMPIONAMENTO])
            blocco = blocco.reshape(quanti, SOVRACAMPIONAMENTO).max(axis=1)
            # il campione stesso conta sempre
            blocco = np.maximum(blocco, np.abs(x[a:a + quanti]))
            np.maximum(out[a:a + quanti], blocco.astype(np.float32), out=out[a:a + quanti])
    return out


def true_peak_db(audio, soglia=None):
    p = float(np.max(picchi_veri(audio, soglia))) if len(audio) else 0.0
    return 20 * np.log10(max(p, 1e-12))


def _clipper(audio, tetto_lin):
    """Clipper morbido sovracampionato: sotto il ginocchio non tocca niente, sopra
    piega le punte con una curva morbida verso il tetto."""
    from scipy.signal import resample_poly
    a = tetto_lin * 10 ** (-GINOCCHIO_DB / 20.0)
    c = tetto_lin
    out = np.empty_like(audio)
    n = len(audio)
    passo, bordo = 1 << 17, 64
    for i in range(0, n, passo):
        pa, pb = max(0, i - bordo), min(n, i + passo + bordo)
        up = resample_poly(audio[pa:pb].astype(np.float64), SOVRACAMPIONAMENTO, 1, axis=0)
        ax = np.abs(up)
        sopra = ax > a
        if np.any(sopra):
            up[sopra] = np.sign(up[sopra]) * (a + (c - a) * np.tanh((ax[sopra] - a) / (c - a)))
        giu = resample_poly(up, 1, SOVRACAMPIONAMENTO, axis=0)[: pb - pa]
        q = min(passo, n - i)
        out[i:i + q] = giu[i - pa:i - pa + q]
    return out


def _release(gb, sr, ms):
    coef = 1.0 - np.exp(-BLOCCO / (sr * ms / 1000.0))
    rel = np.empty(len(gb))
    attuale = 1.0
    for i in range(len(gb)):
        attuale = attuale + (1.0 - attuale) * coef
        v = gb[i]
        if v < attuale:
            attuale = v
        rel[i] = attuale
    return rel


def _guadagno_limiter(picchi, tetto_lin, sr):
    """Guadagno per campione (<= 1) che tiene picchi * guadagno <= tetto."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    n = len(picchi)
    voluto = np.minimum(1.0, tetto_lin / np.maximum(picchi, 1e-12)).astype(np.float64)
    if np.all(voluto >= 1.0):
        return np.ones(n)
    L = max(1, int(sr * LOOKAHEAD_MS / 1000.0))
    # minimo sui prossimi L campioni [n, n+L-1]
    h = minimum_filter1d(voluto, size=L, origin=-(L // 2), mode="nearest")
    # media sui L campioni precedenti [n-L+1, n]: ogni termine "vede" n, quindi g <= voluto
    g = uniform_filter1d(h, size=L, origin=(L - 1) // 2, mode="nearest")
    g = np.minimum(g, h)  # sicurezza numerica

    # release adattivo, a blocchi
    nb = (n + BLOCCO - 1) // BLOCCO
    pad = nb * BLOCCO - n
    gb = np.pad(g, (0, pad), constant_values=1.0).reshape(nb, BLOCCO).min(axis=1)
    veloce = _release(gb, sr, RELEASE_VELOCE_MS)
    # i picchi isolati spariscono nella media: la parte lenta segue solo le zone forti continue
    k = max(1, int(sr * MEDIA_LENTA_MS / 1000.0 / BLOCCO))
    media = uniform_filter1d(gb, size=k, mode="nearest")
    lento = _release(media, sr, RELEASE_LENTO_MS)
    rel = np.minimum(veloce, lento)
    centri = np.arange(nb) * BLOCCO + BLOCCO / 2.0
    rel_campioni = np.interp(np.arange(n), centri, rel)
    return np.minimum(g, rel_campioni)


def applica(audio, sr, lufs_voluto=None, tetto_db=-1.0, lufs_attuale=None, correggi=True,
            non_schiacciare=False, clipper=True, avanzamento=None):
    """Porta l'audio a `lufs_voluto` (None = volume invariato) con clipper e limiter.

    Con `correggi` il guadagno viene ritoccato finché il LUFS misurato sull'audio
    elaborato è quello voluto (per un estratto si usa False: il guadagno è quello
    calcolato sul brano intero tramite `lufs_attuale`).

    Restituisce (audio, info) con info = dict(lufs, true_peak_db, guadagno_db,
    riduzione_max_db, riduzione_tipica_db, abbassato_db).
    avanzamento(frazione 0..1), se indicato, riceve a che punto è il lavoro.
    """
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1:
        audio = audio[:, None]
    tetto = 10 ** (tetto_db / 20.0)
    if lufs_attuale is None:
        lufs_attuale = misura_lufs(audio, sr)

    guadagno_db = 0.0
    if lufs_voluto is not None and lufs_attuale is not None:
        guadagno_db = lufs_voluto - lufs_attuale

    def _a(f):
        if avanzamento:
            avanzamento(f)

    picchi_orig = picchi_veri(audio)
    _a(0.25)
    usa_clipper = False
    g1 = np.ones(len(audio))
    riduzione = tipica = abbassato = 0.0
    # 1) si decide il guadagno: limiter principale (fino a CLIP_DB sopra il tetto
    #    se c'è il clipper), senza ricampionare a ogni giro
    for giro in range(6):
        _a(0.25 + 0.4 * (1 - 0.5 ** giro))
        g_lin = 10 ** (guadagno_db / 20.0)
        picchi = picchi_orig * g_lin
        usa_clipper = clipper and float(np.max(picchi)) > tetto
        soglia1 = tetto * 10 ** (CLIP_DB / 20.0) if usa_clipper else tetto
        g1 = _guadagno_limiter(picchi, soglia1, sr)
        rid = -20 * np.log10(np.maximum(g1, 1e-12))
        if usa_clipper:
            # il clipper toglie fino a CLIP_DB in più alle punte
            rid = rid + np.clip(20 * np.log10(np.maximum(picchi * g1, 1e-12) / tetto), 0.0, CLIP_DB)
        riduzione = float(np.max(rid))
        tipica = float(np.percentile(rid, 99))
        if lufs_voluto is None:
            break
        if non_schiacciare and tipica > MAX_SCHIACCIO + 0.1:
            meno = min(tipica - MAX_SCHIACCIO, 6.0)
            guadagno_db -= meno
            abbassato += meno
            continue
        if not correggi:
            break
        ottenuto = misura_lufs(audio * (g1 * g_lin)[:, None], sr)
        # con molta limitazione il LUFS esce più basso: si corregge (max +3 dB)
        if ottenuto is None or abs(ottenuto - lufs_voluto) < 0.2:
            break
        correzione = float(np.clip(lufs_voluto - ottenuto, -3.0, 3.0))
        if abbassato > 0 and correzione > 0:
            break  # già abbassato per non schiacciare: non si rialza
        guadagno_db += correzione

    # 2) si applica: guadagno, clipper morbido e limiter di sicurezza
    def _applica(guadagno_db, g1):
        g_lin = 10 ** (guadagno_db / 20.0)
        if not usa_clipper:
            if g_lin == 1.0 and np.all(g1 >= 1.0):
                return audio, g1
            return (audio * (g1 * g_lin)[:, None]).astype(np.float32), g1
        x = _clipper(audio * (g1 * g_lin)[:, None], tetto).astype(np.float32)
        g3 = _guadagno_limiter(picchi_veri(x, tetto), tetto, sr)
        return (x * g3[:, None]).astype(np.float32), g1 * g3

    _a(0.65)
    out, g_tot = _applica(guadagno_db, g1)
    _a(0.8)
    if usa_clipper and lufs_voluto is not None and correggi and abbassato == 0:
        # il clipper abbassa un poco il volume: un ultimo ritocco se serve
        ottenuto = misura_lufs(out, sr)
        if ottenuto is not None and abs(ottenuto - lufs_voluto) > 0.2:
            guadagno_db += float(np.clip(lufs_voluto - ottenuto, -2.0, 2.0))
            g1 = _guadagno_limiter(picchi_orig * 10 ** (guadagno_db / 20.0),
                                   tetto * 10 ** (CLIP_DB / 20.0), sr)
            out, g_tot = _applica(guadagno_db, g1)
    riduzione = max(riduzione, float(-20 * np.log10(max(float(np.min(g_tot)), 1e-12))))

    _a(0.9)
    # controllo finale: il guadagno variabile può spostare di poco i picchi veri
    tp = true_peak_db(out, tetto)
    if tp > tetto_db + 0.02:
        out = (out * np.float32(10 ** ((tetto_db - tp - 0.02) / 20.0))).astype(np.float32)
        tp = true_peak_db(out)
    return out, {
        "lufs": misura_lufs(out, sr),
        "true_peak_db": tp,
        "guadagno_db": guadagno_db,
        "riduzione_max_db": riduzione,
        "riduzione_tipica_db": tipica,
        "abbassato_db": abbassato,
    }


def applica_senza_limiter(audio, sr, lufs_voluto=None, tetto_db=-1.0, lufs_attuale=None,
                          uscita_float=False):
    """Solo guadagno, senza clipper né limiter: i picchi non vengono toccati.

    Con `uscita_float` (WAV 32 bit float) il volume è esatto anche se i picchi
    superano 0 dB; altrimenti il guadagno viene ridotto quanto basta perché i
    picchi veri restino sotto il tetto (abbassato_db > 0).
    """
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 1:
        audio = audio[:, None]
    if lufs_attuale is None and lufs_voluto is not None:
        lufs_attuale = misura_lufs(audio, sr)
    guadagno_db = 0.0
    if lufs_voluto is not None and lufs_attuale is not None:
        guadagno_db = lufs_voluto - lufs_attuale
    abbassato = 0.0
    tp = true_peak_db(audio) + guadagno_db
    if not uscita_float and tp > tetto_db:
        abbassato = tp - tetto_db
        guadagno_db -= abbassato
        tp = tetto_db
    out = audio if guadagno_db == 0 else (audio * np.float32(10 ** (guadagno_db / 20.0))).astype(np.float32)
    return out, {
        "lufs": misura_lufs(out, sr),
        "true_peak_db": tp,
        "guadagno_db": guadagno_db,
        "riduzione_max_db": 0.0,
        "riduzione_tipica_db": 0.0,
        "abbassato_db": abbassato,
        "limiter": False,
    }
