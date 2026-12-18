"""Prove del bilanciamento sinistra/destra."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
import analisi  # noqa: E402
import bilancia  # noqa: E402
import catena  # noqa: E402
from test_declick import _brano  # noqa: E402

SR = 44100


def _sbilanciato(db_destra, secondi=12):
    a, _ = _brano(secondi, seme=8)
    a = a.copy()
    a[:, 1] *= 10 ** (db_destra / 20)
    return a


def test_misura_e_corregge():
    a = _sbilanciato(1.5)
    base = bilancia.misura(_brano(12, seme=8)[0], SR)      # il brano di prova non è perfettamente pari
    d = bilancia.misura(a, SR)
    assert abs((d - base) - 1.5) < 0.05
    out = bilancia.applica(a, d)
    assert abs(bilancia.misura(out, SR)) < 0.05
    # il volume generale resta quello
    from loudness import misura_lufs
    assert abs(misura_lufs(out, SR) - misura_lufs(a, SR)) < 0.15


def test_limiti():
    a = _sbilanciato(0.0)
    assert np.array_equal(bilancia.applica(a, 0.1), a)          # troppo poco
    assert np.array_equal(bilancia.applica(a, 8.0), a)          # troppo: mix voluto
    assert bilancia.misura(a[:, 0], SR) is None                 # mono
    assert bilancia.misura(np.zeros((SR, 2), np.float32), SR) is None
    assert "Destra più forte di 1,5 dB" in bilancia.descrizione(1.5)
    assert "Sinistra" in bilancia.descrizione(-2.0)
    assert "stesso livello" in bilancia.descrizione(0.05)
    assert "non si corregge" in bilancia.descrizione(9.0)


def test_nel_profilo_e_nella_catena():
    a = _sbilanciato(-2.0)
    p = analisi.analizza(a, SR, "sbilanciato")
    assert p["sbilanciamento_db"] < -1.5
    imp = catena.impostazioni(bilancia_lr=True, eq_attivo=False, stereo_attivo=False,
                              volume="invariato", limiter=False)
    out, info = catena.elabora(a, SR, None, p, imp)
    assert info["bilancia"] and abs(info["bilanciato_db"] - p["sbilanciamento_db"]) < 1e-9
    assert abs(bilancia.misura(out, SR)) < 0.05
    _, info2 = catena.elabora(a, SR, None, p, dict(imp, bilancia_lr=False))
    assert not info2["bilancia"]
