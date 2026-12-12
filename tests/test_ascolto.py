"""Prove dell'ascolto A/B (senza scheda audio: si prova il riempimento dei buffer)."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import analisi  # noqa: E402
import ascolto  # noqa: E402
import catena  # noqa: E402

SR = 44100


def test_riempimento_loop_e_scambio():
    a = np.full((1000, 2), 0.1, np.float32)
    b = np.full((1000, 1), 0.5, np.float32)   # mono: diventa stereo
    l = ascolto.Lettore()
    l.carica(SR, a, b)
    l.in_riproduzione = True
    out = np.zeros((600, 2), np.float32)
    l.scegli("A")
    l.riempi(out, 600)
    assert l.pos == 600
    l.riempi(out, 600)                      # ricomincia dall'inizio (loop)
    assert l.pos == 200
    l.scegli("B")
    out2 = np.zeros((2048, 2), np.float32)
    l.riempi(out2, 2048)
    # dissolvenza: parte vicino ad A, finisce su B
    assert abs(out2[0, 0] - 0.1) < 0.01
    assert np.allclose(out2[-1], 0.5)
    assert np.all(np.diff(out2[:ascolto.DISSOLVENZA, 0]) >= -1e-7)


def test_silenzio_se_fermo_o_vuoto():
    l = ascolto.Lettore()
    out = np.ones((100, 2), np.float32)
    l.riempi(out, 100)
    assert not out.any()
    l.in_riproduzione = True
    l.riempi(out, 100)
    assert not out.any()
    l.carica(SR, np.ones((50, 2), np.float32), None)
    l.riempi(out, 100)  # la scelta è B ma B non è pronto: si sente A
    assert np.allclose(out, 1.0)


def test_guadagni():
    l = ascolto.Lettore()
    l.carica(SR, np.ones((100, 2), np.float32), np.ones((100, 2), np.float32))
    l.imposta_guadagni(0.5, 1.0)
    l.scegli("A")
    l._sfuma = 0
    l.in_riproduzione = True
    out = np.zeros((10, 2), np.float32)
    l.riempi(out, 10)
    assert np.allclose(out, 0.5)


def test_anteprima_come_il_file_intero():
    rng = np.random.default_rng(5)
    rif = (0.1 * rng.standard_normal((SR * 20, 2))).astype(np.float32)
    piatto = (0.03 * rng.standard_normal((SR * 60, 2))).astype(np.float32)
    p_rif = analisi.analizza(rif, SR)
    p_fil = analisi.analizza(piatto, SR)
    imp = catena.impostazioni(eq_quantita=0.0)
    intero, _ = catena.elabora(piatto, SR, p_rif, p_fil, imp)
    pezzo, inizio = catena.estratto(piatto, SR, 20.0)
    anteprima, _ = catena.elabora_anteprima(pezzo, SR, p_rif, p_fil, imp)
    a = int(inizio * SR)
    stesso = intero[a:a + len(anteprima)]
    # stesso livello del file salvato (entro 0.5 dB)
    rms = lambda x: 20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)))
    assert abs(rms(anteprima) - rms(stesso)) < 0.5


def test_estratto_ai_bordi():
    a = np.zeros((SR * 10, 2), np.float32)
    p, inizio = catena.estratto(a, SR, 9.0, 30.0)
    assert len(p) == len(a) and inizio == 0
    a = np.zeros((SR * 100, 2), np.float32)
    p, inizio = catena.estratto(a, SR, 90.0, 30.0)
    assert len(p) == SR * 30 and abs(inizio - 70.0) < 1e-6


def test_estratto_sul_punto_piu_forte():
    rng = np.random.default_rng(8)
    piano = 0.02 * rng.standard_normal((SR * 60, 2))
    forte = 0.2 * rng.standard_normal((SR * 30, 2))
    finale = 0.03 * rng.standard_normal((SR * 40, 2))
    brano = np.concatenate([piano, forte, finale]).astype(np.float32)
    inizio = catena.inizio_piu_forte(brano, SR)
    assert abs(inizio - 60.0) < 1.0
    assert catena.inizio_piu_forte(brano[:SR * 20], SR) == 0.0  # più corto di 30 s
