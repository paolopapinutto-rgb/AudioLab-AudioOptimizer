"""Declick: toglie i clic della puntina dalle registrazioni di vinile.

1. Rilevazione: per ogni tratto si stima un modello autoregressivo (AR), cioè
   come la musica "dovrebbe" proseguire dai campioni precedenti. Un clic è un
   salto brevissimo che il modello non sa prevedere: dove l'errore di previsione
   supera la soglia (alcune volte il suo livello tipico) c'è un candidato.
2. Protezione dei transienti: un colpo di batteria vero alza l'energia anche
   dopo (la coda del suono); un clic no. I candidati seguiti da un aumento di
   energia vengono lasciati stare.
3. Riparazione: i campioni rovinati vengono ricostruiti con l'interpolazione
   AR ai minimi quadrati (Janssen 1986), che "continua" la forma d'onda vera a
   partire da quella prima e dopo il clic.
"""

import numpy as np

SENSIBILITA = {
    "bassa": ("Bassa", 9.0),   # soglia: volte il livello tipico dell'errore
    "media": ("Media", 6.5),
    "alta": ("Alta", 4.8),
}
ORDINE = 32            # ordine del modello AR
BLOCCO = 2048          # campioni per stima del modello in rilevazione
MAX_CLIC_MS = 3.0      # oltre questa durata non è un clic (graffio, musica)
CONTESTO = 384         # campioni prima e dopo usati per la riparazione
UNISCI = 12            # clic più vicini di così diventano uno solo
MARGINE_PRIMA = 2      # campioni aggiunti prima del clic
MARGINE_DOPO = 6       # e dopo (l'errore AR si sente qualche campione in ritardo)
SALITA_ONSET = 2.5     # energia dopo / prima oltre cui è un transiente vero


def _ar(x, ordine):
    """Coefficienti AR (metodo dell'autocorrelazione / Levinson)."""
    from scipy.linalg import solve_toeplitz
    x = x - np.mean(x)
    n = len(x)
    if n <= ordine * 2:
        return None
    w = x * np.hanning(n)
    # autocorrelazione solo fino al ritardo `ordine` (basta e costa poco)
    r = np.array([np.dot(w[:n - k], w[k:]) for k in range(ordine + 1)])
    if r[0] <= 1e-12:
        return None
    r[0] *= 1.0 + 1e-6  # stabilità numerica
    try:
        return solve_toeplitz(r[:ordine], r[1:ordine + 1])
    except Exception:
        return None


def _errore_previsione(x, sr, avanzamento=None):
    """Errore di previsione AR (stimato a blocchi) e suo livello tipico locale.

    Il livello è una mediana mobile su circa 10 ms: segue la musica (dentro la
    coda di un rullante l'errore è naturalmente alto) ma non si fa alzare dai
    clic, che durano molto meno."""
    from scipy.signal import lfilter
    n = len(x)
    err = np.zeros(n)
    for a in range(0, n, BLOCCO):
        pa = max(0, a - ORDINE)
        b = min(n, a + BLOCCO)
        coeff = _ar(x[max(0, a - BLOCCO // 2):min(n, b + BLOCCO // 2)], ORDINE)
        if coeff is None:
            continue
        err[a:b] = lfilter(np.concatenate(([1.0], -coeff)), [1.0], x[pa:b])[a - pa:]
        if avanzamento and a % (BLOCCO * 64) == 0:
            avanzamento(a / n)
    return err, livello_tipico(err, sr)


def livello_tipico(err, sr):
    """Livello tipico locale dell'errore di previsione (mediana mobile su ~10 ms)."""
    from scipy.ndimage import median_filter
    n = len(err)
    # mediana di |errore| a pezzetti di 32 campioni, poi mediana mobile su ~10 ms
    pezzo = 32
    m = n // pezzo
    if m < 3:
        return np.full(n, max(np.median(np.abs(err)) / 0.6745, 1e-7))
    med = np.median(np.abs(err[:m * pezzo]).reshape(m, pezzo), axis=1)
    k = max(3, int(0.010 * sr / pezzo) | 1)
    med = median_filter(med, size=k, mode="nearest")
    livello = np.repeat(med, pezzo)
    livello = np.concatenate((livello, np.full(n - len(livello), livello[-1])))
    pavimento = max(np.median(np.abs(err)) * 0.05, 1e-7)
    return np.maximum(livello / 0.6745, pavimento)


def trova(x, sr, sensibilita="media", avanzamento=None):
    """Clic di un canale: lista di (inizio, fine) in campioni, fine esclusa."""
    soglia = SENSIBILITA.get(sensibilita, SENSIBILITA["media"])[1]
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    if n < BLOCCO:
        return []
    err, livello = _errore_previsione(x, sr, avanzamento)
    sopra = np.abs(err) > soglia * livello
    if not sopra.any():
        return []
    idx = np.flatnonzero(sopra)
    # raggruppa i campioni sopra soglia vicini tra loro
    gruppi = []
    inizio = fine = idx[0]
    for i in idx[1:]:
        if i - fine <= UNISCI:
            fine = i
        else:
            gruppi.append((inizio, fine))
            inizio = fine = i
    gruppi.append((inizio, fine))

    max_len = int(MAX_CLIC_MS * sr / 1000)
    finestra = int(0.005 * sr)  # 5 ms per confrontare l'energia prima e dopo
    out = []
    for a, b in gruppi:
        a = max(0, a - MARGINE_PRIMA)
        b = min(n, b + 1 + MARGINE_DOPO)
        if b - a > max_len:
            continue
        # transiente vero? l'errore resta alto dopo il "clic"
        prima = err[max(0, a - finestra):a]
        dopo = err[b:min(n, b + finestra)]
        if len(prima) and len(dopo):
            e_prima = np.sqrt(np.mean(prima ** 2)) + 1e-9
            e_dopo = np.sqrt(np.mean(dopo ** 2)) + 1e-9
            if e_dopo / e_prima > SALITA_ONSET:
                continue
        out.append((a, b))
    return out


def ripara(x, a, b):
    """Ricostruisce x[a:b] (in place) con l'interpolazione AR ai minimi quadrati."""
    n = len(x)
    m = b - a
    p = min(ORDINE, max(4, 3 * m))
    c0 = max(0, a - CONTESTO)
    c1 = min(n, b + CONTESTO)
    seg = x[c0:c1].astype(np.float64)
    gap = np.zeros(len(seg), dtype=bool)
    gap[a - c0:b - c0] = True
    contesto = np.concatenate((seg[:a - c0], seg[b - c0:]))
    coeff = _ar(contesto, p)
    if coeff is None or len(seg) <= p:
        # ripiego: raccordo lineare
        x[a:b] = np.linspace(x[a - 1] if a else 0.0, x[b] if b < n else 0.0, m + 2)[1:-1]
        return
    filtro = np.concatenate((-coeff[::-1], [1.0]))  # e[t] = x[t] - sum a_k x[t-k]
    L = len(seg)
    righe = L - p
    A = np.zeros((righe, L))
    for i in range(righe):
        A[i, i:i + p + 1] = filtro
    Au = A[:, gap]
    Ak = A[:, ~gap]
    try:
        xu = -np.linalg.lstsq(Au, Ak @ seg[~gap], rcond=None)[0]
    except np.linalg.LinAlgError:
        return
    x[a:b] = xu.astype(x.dtype)


def applica(audio, sr, sensibilita="media", avanzamento=None):
    """Toglie i clic da tutti i canali. Restituisce (audio, numero di clic riparati).

    avanzamento(frazione 0..1), se indicato, riceve a che punto è il lavoro."""
    audio = np.asarray(audio, dtype=np.float32)
    mono = audio.ndim == 1
    if mono:
        audio = audio[:, None]
    out = audio.copy()
    tutti = []
    nc = audio.shape[1]

    def _a(c, f):  # per canale: 70% rilevazione, 30% riparazione
        if avanzamento:
            avanzamento((c + f) / nc)

    for c in range(nc):
        x = out[:, c].astype(np.float64)
        clic = trova(x, sr, sensibilita, lambda f, c=c: _a(c, 0.7 * f))
        for i, (a, b) in enumerate(clic):
            ripara(x, a, b)
            if i % 100 == 0:
                _a(c, 0.7 + 0.3 * i / len(clic))
        _a(c, 1.0)
        out[:, c] = x.astype(np.float32)
        tutti += clic
    return (out[:, 0] if mono else out), _conta(tutti)


def _conta(regioni):
    """Numero di clic: un clic presente in entrambi i canali conta una volta."""
    n = 0
    fine = -1
    for a, b in sorted(regioni):
        if a >= fine:
            n += 1
        fine = max(fine, b)
    return n
