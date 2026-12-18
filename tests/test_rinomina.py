"""Prove del suffisso facoltativo e della rinomina."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import rinomina  # noqa: E402
import serie  # noqa: E402


def _tocca(p, testo="x"):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(testo)


def test_proposte_esegui_annulla(tmp_path):
    c = str(tmp_path)
    _tocca(os.path.join(c, "A_ottimizzato.flac"), "a")
    _tocca(os.path.join(c, "B_ottimizzato.wav"), "b")
    _tocca(os.path.join(c, "B.wav"), "originale")            # il nome nuovo è già preso
    _tocca(os.path.join(c, "C.mp3"))                          # niente da fare
    _tocca(os.path.join(c, "sotto", "D_ottimizzato.flac"))
    p = rinomina.proposte(c)
    assert [(os.path.basename(v), os.path.basename(n), s) for v, n, s in p] == [
        ("A_ottimizzato.flac", "A.flac", "ok"), ("B_ottimizzato.wav", "B.wav", "esiste")]
    assert len(rinomina.proposte(c, sottocartelle=True)) == 3
    fatti, errori = rinomina.esegui(p)
    assert len(fatti) == 1 and not errori
    assert open(os.path.join(c, "A.flac")).read() == "a"                   # contenuto intatto
    assert open(os.path.join(c, "B.wav")).read() == "originale"            # niente sovrascritto
    assert os.path.exists(os.path.join(c, "B_ottimizzato.wav"))
    assert rinomina.annulla(fatti) == 1
    assert os.path.exists(os.path.join(c, "A_ottimizzato.flac")) and not os.path.exists(os.path.join(c, "A.flac"))


def test_due_file_verso_lo_stesso_nome_e_testo_vuoto(tmp_path):
    c = str(tmp_path)
    _tocca(os.path.join(c, "X_ottimizzato.flac"))
    _tocca(os.path.join(c, "X_ottimizzato_ottimizzato.flac"))
    stati = sorted(s for _, _, s in rinomina.proposte(c))
    assert stati == ["esiste", "ok"]
    assert rinomina.proposte(c, "") == []
    _tocca(os.path.join(c, "_ottimizzato.flac"))                # resterebbe senza nome: saltato
    assert all(os.path.basename(v) != "_ottimizzato.flac" for v, _, _ in rinomina.proposte(c))


def test_nome_uscita_senza_suffisso(tmp_path):
    c = str(tmp_path)
    orig = os.path.join(c, "brano.flac")
    _tocca(orig)
    # nella stessa cartella e stesso formato: mai sopra l'originale
    assert os.path.basename(serie.nome_uscita(orig, c, "flac24", "")) == "brano_ottimizzato.flac"
    # in un'altra cartella: il nome resta quello dell'originale
    altra = os.path.join(c, "out")
    os.makedirs(altra)
    assert os.path.basename(serie.nome_uscita(orig, altra, "flac24", "")) == "brano.flac"
    assert os.path.basename(serie.nome_uscita(orig, c, "mp3", "")) == "brano.mp3"
    assert os.path.basename(serie.nome_uscita(orig, altra, "flac24")) == "brano_ottimizzato.flac"
