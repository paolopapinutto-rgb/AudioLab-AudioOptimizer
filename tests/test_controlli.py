"""Prove dei controlli sul file in entrata."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import analisi  # noqa: E402
import controlli  # noqa: E402
import loudness  # noqa: E402

SR = 44100
rng = np.random.default_rng(31)


def _rumore(secondi=10, livello=0.1):
    return (livello * rng.standard_normal((int(SR * secondi), 2))).astype(np.float32)


def test_file_pulito_nessun_avviso():
    p = analisi.analizza(_rumore(), SR)
    assert p["tratti_tosati"] == 0
    assert controlli.avvisi(p) == []


def test_file_tosato():
    a = np.clip(_rumore(livello=0.4), -0.7, 0.7) / 0.7
    p = analisi.analizza(a.astype(np.float32), SR)
    av = controlli.avvisi(p)
    assert p["tratti_tosati"] > controlli.TOSATI_MINIMO
    assert [c for c, _ in av][0] == "tosato"


def test_file_schiacciato():
    a = _rumore(livello=0.05)
    forte, _ = loudness.applica(a, SR, lufs_voluto=-6.0, tetto_db=-0.3)
    p = analisi.analizza(forte, SR)
    assert "schiacciato" in [c for c, _ in controlli.avvisi(p)]
    # un file normale non viene segnalato
    assert "schiacciato" not in [c for c, _ in controlli.avvisi(analisi.analizza(a, SR))]


def test_uguale_al_riferimento():
    a = _rumore()
    p = analisi.analizza(a, SR)
    q = analisi.analizza(a.copy(), SR)
    assert "uguale" in [c for c, _ in controlli.avvisi(p, q)]
    altro = analisi.analizza(_rumore(12, 0.05), SR)
    assert "uguale" not in [c for c, _ in controlli.avvisi(p, altro)]
    assert controlli.testo_breve(controlli.avvisi(p, q)) == "uguale al riferimento"


def test_pochi_piani_sparsi_non_sono_clipping():
    """Un file limitato con qualche "piano" sparso (53 in due minuti) non è "già distorto"."""
    assert controlli.avvisi({"tratti_tosati": 53, "durata": 127.0}) == []
    assert [c for c, _ in controlli.avvisi({"tratti_tosati": 900, "durata": 127.0})] == ["tosato"]
    # profili vecchi senza durata: si conta come un minuto
    assert [c for c, _ in controlli.avvisi({"tratti_tosati": 40})] == ["tosato"]
