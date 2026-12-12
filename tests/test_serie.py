"""Prove dell'elaborazione in serie."""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import analisi  # noqa: E402
import audio_io  # noqa: E402
import catena  # noqa: E402
import serie  # noqa: E402

SR = 44100


def test_cartella_intera(tmp_path):
    rng = np.random.default_rng(9)
    entrata = tmp_path / "brani"
    entrata.mkdir()
    for i, fmt in enumerate(["wav16", "flac24", "mp3"]):
        a = (0.02 * (i + 1) * rng.standard_normal((SR * 3, 2))).astype(np.float32)
        audio_io.scrivi(str(entrata / ("brano%d%s" % (i, audio_io.FORMATI[fmt][1]))), a, SR, fmt)
    (entrata / "note.txt").write_text("non è audio")
    (entrata / "rotto.wav").write_bytes(b"niente")
    rif = analisi.analizza((0.1 * rng.standard_normal((SR * 5, 2))).astype(np.float32), SR)

    file = serie.trova_file(str(entrata))
    assert [os.path.basename(p) for p in file] == ["brano0.wav", "brano1.flac", "brano2.mp3", "rotto.wav"]

    eventi = []
    uscita = str(tmp_path / "uscita")
    ris = serie.elabora_tutti(file, uscita, rif, catena.impostazioni(),
                              avanzamento=lambda *a: eventi.append(a[3]))
    fatti = [r for r in ris if r[1]]
    errori = [r for r in ris if not r[1]]
    assert len(fatti) == 3 and len(errori) == 1
    assert eventi.count("fatto") == 3 and eventi.count("errore") == 1
    nomi = sorted(os.listdir(uscita))
    assert nomi == ["brano0_ottimizzato.wav", "brano1_ottimizzato.flac", "brano2_ottimizzato.mp3"]
    for n in nomi:
        a, sr, info = audio_io.leggi(os.path.join(uscita, n))
        p = analisi.analizza(a, sr)
        assert abs(p["lufs"] - rif["lufs"]) < 0.8   # mp3 compreso
    # stesso formato forzato e nomi che non si sovrascrivono
    ris2 = serie.elabora_tutti(file[:1], uscita, rif, catena.impostazioni(), formato="flac16")
    assert os.path.basename(ris2[0][1]) == "brano0_ottimizzato.flac"
    ris3 = serie.elabora_tutti(file[:1], uscita, rif, catena.impostazioni(), formato="flac16")
    assert os.path.basename(ris3[0][1]) == "brano0_ottimizzato_2.flac"


def test_ferma(tmp_path):
    a = np.zeros((SR, 2), np.float32)
    file = []
    for i in range(3):
        p = str(tmp_path / ("x%d.wav" % i))
        audio_io.scrivi(p, a + 0.01, SR, "wav16")
        file.append(p)
    ris = serie.elabora_tutti(file, str(tmp_path / "u"), None, catena.impostazioni(),
                              fermati=lambda: True)
    assert ris == []


def test_avvisi_nella_serie(tmp_path):
    rng = np.random.default_rng(2)
    a = (0.1 * rng.standard_normal((SR * 4, 2))).astype(np.float32)
    p = str(tmp_path / "rif.wav")
    audio_io.scrivi(p, a, SR, "wav24")
    rif = analisi.analizza(audio_io.leggi(p)[0], SR)
    ris = serie.elabora_tutti([p], str(tmp_path / "u"), rif, catena.impostazioni())
    assert "⚠ uguale al riferimento" in ris[0][2]


def test_percento_del_file_in_corso(tmp_path):
    import numpy as np
    import audio_io
    import catena
    import serie
    sr = 44100
    a = (0.2 * np.random.default_rng(1).standard_normal((sr * 4, 2))).astype(np.float32)
    p = str(tmp_path / "uno.wav")
    audio_io.scrivi(p, a, sr, "wav16")
    eventi = []
    ris = serie.elabora_tutti([p], str(tmp_path / "out"), None, catena.impostazioni(),
                              percento=lambda i, f, pc: eventi.append((i, f, pc)))
    assert ris[0][1]
    pc = [e[2] for e in eventi]
    assert pc == sorted(pc) and pc[-1] == 100
    assert eventi[0][1] == "Lettura e analisi" and eventi[-1][1] == "Scrittura del file"
