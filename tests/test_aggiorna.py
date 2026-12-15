"""Prove del pulsante Aggiorna (senza rete: note e installazione da uno zip locale)."""

import os
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import aggiorna  # noqa: E402

NOTE = ("Ultima versione compilata dal ramo main: **App 0.10**, richiede **base 2** "
        "(commit abc, 11/12/2026 22:00).")


def test_note_e_versioni():
    assert aggiorna.leggi_note(NOTE) == ("0.10", 2)
    assert aggiorna.versione_tupla("0.10") > aggiorna.versione_tupla("0.9")
    assert aggiorna.versione_tupla("0.4.2") > aggiorna.versione_tupla("0.4")
    with pytest.raises(aggiorna.ErroreAggiornamento):
        aggiorna.leggi_note("niente")


def _zip(percorso, versione, extra=None):
    with zipfile.ZipFile(percorso, "w") as z:
        z.writestr("app/main.py", 'VERSIONE = "%s"\n' % versione)
        z.writestr("app/altro.py", "x = 1\n")
        if extra:
            z.writestr(extra, "cattivo")


def test_installa_e_tiene_la_precedente(tmp_path):
    prog = tmp_path / "AudioOptimizer"
    (prog / "app").mkdir(parents=True)
    (prog / "app" / "main.py").write_text('VERSIONE = "0.9"\n')
    z = tmp_path / "a.zip"
    _zip(z, "0.10")
    assert aggiorna.installa_zip(str(z), str(prog)) == "0.10"
    assert 'VERSIONE = "0.10"' in (prog / "app" / "main.py").read_text()
    assert 'VERSIONE = "0.9"' in (prog / "app_precedente" / "main.py").read_text()
    assert sorted(os.listdir(prog)) == ["app", "app_precedente"]
    # un secondo aggiornamento sostituisce la "precedente"
    _zip(z, "0.11")
    aggiorna.installa_zip(str(z), str(prog))
    assert 'VERSIONE = "0.10"' in (prog / "app_precedente" / "main.py").read_text()


def test_senza_cartella_app_e_zip_cattivo(tmp_path):
    prog = tmp_path / "P"
    prog.mkdir()
    z = tmp_path / "a.zip"
    _zip(z, "1.0")
    assert aggiorna.installa_zip(str(z), str(prog)) == "1.0"
    cattivo = tmp_path / "c.zip"
    _zip(cattivo, "1.1", extra="../fuori.txt")
    with pytest.raises(aggiorna.ErroreAggiornamento):
        aggiorna.installa_zip(str(cattivo), str(prog))
    assert 'VERSIONE = "1.0"' in (prog / "app" / "main.py").read_text()
    vuoto = tmp_path / "v.zip"
    with zipfile.ZipFile(vuoto, "w") as zz:
        zz.writestr("app/leggimi.txt", "x")
    with pytest.raises(aggiorna.ErroreAggiornamento):
        aggiorna.installa_zip(str(vuoto), str(prog))


def test_problema_cartella(tmp_path):
    assert aggiorna.problema_cartella(str(tmp_path)) is None
    assert "non trovata" in aggiorna.problema_cartella(str(tmp_path / "manca"))
    tras = tmp_path / "private" / "var" / "AppTranslocation" / "ABC" / "d"
    tras.mkdir(parents=True)
    testo = aggiorna.problema_cartella(str(tras))
    assert "App Translocation" in testo and "xattr -dr com.apple.quarantine" in testo
    assert aggiorna.traslocata("/private/var/folders/x/T/AppTranslocation/5003/d")
    assert not aggiorna.traslocata("/Applications/AudioOptimizer")
