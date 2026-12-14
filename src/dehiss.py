"""De-hiss: riduce il fruscio di fondo costante (dischi, cassette, nastri).

Il fruscio è un rumore sempre uguale, che si sente soprattutto negli alti e
nei passaggi quieti. Il programma lo misura da solo: per ogni frequenza
prende il livello più basso che il brano raggiunge (lì c'è solo fruscio).
Poi, frequenza per frequenza e istante per istante, abbassa quello che non
supera quel livello, come un noise gate molto fine. La musica, che sta sopra
il fruscio, passa; la riduzione ha un limite, così il suono non diventa
"sott'acqua", e lavora soprattutto sopra i 2 kHz, dove il fruscio si sente.
"""

import numpy as np

N = 2048            # campioni per finestra
PASSO = 512         # 75% di sovrapposizione
FRAME_BLOCCO = 512  # finestre elaborate insieme (memoria contenuta)
F_INIZIO = 500.0    # sotto questa frequenza non si tocca niente
F_PIENO = 2000.0    # da qui la riduzione è piena


def parametri(quantita):
    """quantità 0..1 -> (quanto sovrastimare il fruscio, riduzione massima in dB)."""
    q = float(np.clip(quantita, 0.0, 1.0))
    return 1.0 + 2.0 * q, 4.0 + 14.0 * q


def _finestre(x, inizio, quante):
    """Matrice (quante, N) delle finestre a partire dalla finestra `inizio`."""
    from numpy.lib.stride_tricks import sliding_window_view
    a = inizio * PASSO
    pezzo = x[a:a + (quante - 1) * PASSO + N]
    return sliding_window_view(pezzo, N)[::PASSO]


def _stima_fruscio(potenza_media_fn, n_frame, nb, nc):
    """Livello medio del fruscio per frequenza dal 10° percentile delle finestre,
    ignorando i silenzi digitali. Il percentile di un rumore sta sotto la sua
    media: lo si corregge con la distribuzione della potenza del rumore
    (gamma con un grado per canale)."""
    from scipy.stats import gamma
    passo = max(1, n_frame // 4000)   # basta un campione delle finestre
    righe = []
    for i in range(0, n_frame, passo * FRAME_BLOCCO):
        idx = np.arange(i, min(n_frame, i + passo * FRAME_BLOCCO), passo)
        righe.append(potenza_media_fn(idx))
    P = np.concatenate(righe, axis=0)
    attive = P.sum(axis=1) > 1e-10 * nb
    if attive.sum() < 10:
        return None
    correzione = gamma.ppf(0.10, a=nc) / nc
    return np.percentile(P[attive], 10, axis=0) / correzione + 1e-20


def applica(audio, sr, quantita=0.5, avanzamento=None):
    """Riduce il fruscio. Lo stesso guadagno vale per tutti i canali, così
    l'immagine stereo non si sposta. Restituisce l'audio."""
    from scipy.ndimage import uniform_filter1d
    audio = np.asarray(audio, dtype=np.float32)
    mono = audio.ndim == 1
    if mono:
        audio = audio[:, None]
    n, nc = audio.shape
    if quantita <= 0 or n < N * 4:
        return (audio[:, 0] if mono else audio).copy()
    sovra, rid_db = parametri(quantita)
    pavimento = 10 ** (-rid_db / 20)

    # margini per avere finestre intere all'inizio e alla fine
    pad = N
    x = np.pad(audio, ((pad, pad + N), (0, 0)))
    n_frame = (len(x) - N) // PASSO + 1
    win = np.hanning(N + 1)[:N].astype(np.float32)   # Hann periodica
    nb = N // 2 + 1

    def spettri(idx_inizio, quante):
        return [np.fft.rfft(_finestre(x[:, c], idx_inizio, quante) * win, axis=1) for c in range(nc)]

    def potenza_media(idx):
        P = 0.0
        for c in range(nc):
            fr = np.stack([x[i * PASSO:i * PASSO + N, c] for i in idx]) * win
            P = P + np.abs(np.fft.rfft(fr, axis=1)) ** 2
        return P / nc

    fruscio = _stima_fruscio(potenza_media, n_frame, nb, nc)
    if fruscio is None:
        return (audio[:, 0] if mono else audio).copy()

    f = np.fft.rfftfreq(N, 1 / sr)
    peso = np.clip((np.log(np.maximum(f, 1)) - np.log(F_INIZIO)) / (np.log(F_PIENO) - np.log(F_INIZIO)), 0, 1)

    # tempi del guadagno: si apre in fretta (attacchi), si chiude piano (code)
    sec_frame = PASSO / sr
    k_apri = 1 - np.exp(-sec_frame / 0.005)
    k_chiudi = 1 - np.exp(-sec_frame / 0.080)
    g_prec = np.ones(nb, dtype=np.float32)
    lisc = np.ones(5, dtype=np.float32) / 5        # liscia anche in frequenza

    out = np.zeros((len(x), nc), dtype=np.float32)
    norma = np.zeros(len(x), dtype=np.float32)
    for i0 in range(0, n_frame, FRAME_BLOCCO):
        quante = min(FRAME_BLOCCO, n_frame - i0)
        S = spettri(i0, quante)
        P = sum(np.abs(s) ** 2 for s in S) / nc
        # la potenza di un rumore oscilla molto da una finestra all'altra: la si
        # media su qualche frequenza vicina prima di decidere, così il fruscio non
        # "apre" il filtro a caso (e non lascia i classici rumorini metallici)
        Pm = uniform_filter1d(P, 7, axis=1, mode="nearest")
        g = np.maximum(1 - sovra * fruscio / np.maximum(Pm, 1e-20), 0.0)
        g = np.sqrt(g)                             # guadagno in ampiezza
        g = np.maximum(g, pavimento).astype(np.float32)
        G = np.empty_like(g)
        for j in range(quante):
            gj = np.convolve(g[j], lisc, mode="same")
            k = np.where(gj > g_prec, k_apri, k_chiudi)
            g_prec = g_prec + k * (gj - g_prec)
            G[j] = g_prec
        G = 1 - peso * (1 - G)
        for c in range(nc):
            y = np.fft.irfft(S[c] * G, n=N, axis=1).astype(np.float32) * win
            for j in range(quante):
                a = (i0 + j) * PASSO
                out[a:a + N, c] += y[j]
        for j in range(quante):
            a = (i0 + j) * PASSO
            norma[a:a + N] += win * win
        if avanzamento:
            avanzamento(min(1.0, (i0 + quante) / n_frame))
    out /= np.maximum(norma, 1e-6)[:, None]
    out = out[pad:pad + n]
    return out[:, 0] if mono else out
