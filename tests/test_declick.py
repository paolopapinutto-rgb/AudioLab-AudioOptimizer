"""Prove del declick: clic finti in punti noti di un brano di prova."""

import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import declick  # noqa: E402

SR = 44100


def _brano(secondi=20, seme=1):
    """Musica finta: accordi, basso, rumore rosa leggero e colpi di batteria (senza clic)."""
    rng = np.random.default_rng(seme)
    n = SR * secondi
    t = np.arange(n) / SR
    x = np.zeros(n)
    for f, a in ((110, 0.25), (220, 0.12), (277, 0.08), (330, 0.08), (440, 0.05), (1320, 0.02)):
        x += a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6))
    w = rng.standard_normal(n)
    X = np.fft.rfft(w)
    fr = np.fft.rfftfreq(n, 1 / SR)
    fr[0] = 1
    x += 0.02 * np.fft.irfft(X / np.sqrt(fr), n) / 0.05
    colpi = list(range(int(0.25 * SR), n - SR // 2, SR // 2))
    d = np.arange(int(0.4 * SR)) / SR  # abbastanza lunga da spegnersi senza scalini
    for i in colpi:  # cassa + rullante con coda di rumore
        x[i:i + len(d)] += 0.5 * np.sin(2 * np.pi * 60 * d) * np.exp(-d * 30)
        x[i:i + len(d)] += 0.25 * rng.standard_normal(len(d)) * np.exp(-d * 60)
    x /= np.max(np.abs(x)) / 0.7
    a = np.stack([x, np.roll(x, 17) * 0.95], axis=1).astype(np.float32)
    return a, colpi


def _con_clic(a, quanti=150, seme=2, evita=()):
    rng = np.random.default_rng(seme)
    b = a.copy()
    posizioni = []
    while len(posizioni) < quanti:
        p = int(rng.integers(SR // 10, len(a) - SR // 10))
        if any(abs(p - e) < int(0.12 * SR) for e in evita):
            continue  # i clic sopra i colpi di batteria non contano nella prova
        lun = int(rng.integers(1, 30))
        amp = rng.uniform(0.15, 0.6) * rng.choice([-1, 1])
        forma = amp * np.exp(-np.arange(lun) / max(1, lun / 3)) * (1 + 0.3 * rng.standard_normal(lun))
        canali = [0, 1] if rng.random() < 0.5 else [int(rng.integers(0, 2))]
        for c in canali:
            b[p:p + lun, c] += forma
        posizioni.append((p, p + lun, canali))
    return b, posizioni


def test_trova_e_ripara_i_clic():
    pulito, colpi = _brano()
    sporco, clic = _con_clic(pulito, evita=colpi)
    t0 = time.time()
    riparato, n = declick.applica(sporco, SR, "media")
    print("20 s in %.1f s, clic riparati %d (inseriti %d)" % (time.time() - t0, n, len(clic)))
    trovati = 0
    err_prima = err_dopo = 0.0
    for a, b, canali in clic:
        for c in canali:
            d_prima = sporco[a:b, c] - pulito[a:b, c]
            d_dopo = riparato[a - 5:b + 10, c] - pulito[a - 5:b + 10, c]
            err_prima += float(np.sum(d_prima.astype(np.float64) ** 2))
            err_dopo += float(np.sum(d_dopo.astype(np.float64) ** 2))
            if np.max(np.abs(riparato[a:b, c] - pulito[a:b, c])) < 0.5 * np.max(np.abs(d_prima)):
                trovati += 1
    tot = sum(len(c) for *_, c in clic)
    print("trovati %d su %d; errore ridotto di %.1f dB" % (trovati, tot,
                                                          10 * np.log10(err_prima / err_dopo)))
    assert trovati >= 0.9 * tot
    assert 10 * np.log10(err_prima / err_dopo) > 15


def test_brano_pulito_quasi_intatto():
    pulito, colpi = _brano(seme=3)
    out, n = declick.applica(pulito, SR, "media")
    print("falsi clic su 20 s puliti: %d" % n)
    assert n <= 10
    # i colpi di batteria non vengono toccati
    for i in colpi:
        assert np.max(np.abs(out[i:i + 400] - pulito[i:i + 400])) < 0.02


def test_sensibilita_e_bordi():
    pulito, colpi = _brano(8, seme=4)
    sporco, _ = _con_clic(pulito, 40, seme=5, evita=colpi)
    _, n_bassa = declick.applica(sporco, SR, "bassa")
    _, n_alta = declick.applica(sporco, SR, "alta")
    assert n_alta >= n_bassa
    corto = sporco[:1000]
    out, n = declick.applica(corto, SR)
    assert n == 0 and np.array_equal(out, corto)
    mono, _ = declick.applica(sporco[:, 0], SR)
    assert mono.shape == sporco[:, 0].shape and np.all(np.isfinite(mono))


def test_catena_con_restauro():
    import analisi
    import ascolto
    import catena
    pulito, colpi = _brano(10, seme=6)
    sporco, _ = _con_clic(pulito, 50, seme=7, evita=colpi)
    p = analisi.analizza(sporco, SR, "vinile")
    out, info = catena.elabora(sporco, SR, None, p, catena.impostazioni(restauro_attivo=True))
    assert info["restauro"] and 40 <= info["clic"] <= 60
    out, info = catena.elabora(sporco, SR, None, p, catena.impostazioni())
    assert not info["restauro"] and "clic" not in info
    # anteprima: il rumore tolto arriva per l'ascolto C
    pezzo = sporco[:SR * 5]
    out, info = catena.elabora_anteprima(pezzo, SR, None, p, catena.impostazioni(restauro_attivo=True))
    assert info["rumore"].shape == pezzo.shape and info["clic"] > 0
    let = ascolto.Lettore()
    let.carica(SR, a=pezzo, b=out, c=info["rumore"])
    assert let.pronto("C")
    let.scegli("C")
    let.in_riproduzione = True
    buf = np.zeros((1024, 2), np.float32)
    let.riempi(buf, 1024)
    let.svuota()
    assert not let.pronto("C")
