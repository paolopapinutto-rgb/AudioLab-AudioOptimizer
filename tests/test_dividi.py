"""Prove della divisione in brani: un lato finto con fruscio, crepitio, rombo e uno stacco interno."""

import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))
import audio_io  # noqa: E402
import dividi  # noqa: E402
from test_declick import _brano  # noqa: E402
from test_decrackle import _crepitio  # noqa: E402

SR = 44100


def _lato(durate=(50, 35, 70, 30), pause=(2.4, 1.9, 3.1), stacco_nel=2):
    rng = np.random.default_rng(4)
    parti = [np.zeros((SR * 4, 2), np.float32)]
    inizi = []
    pos = SR * 4
    for k, d in enumerate(durate):
        b, _ = _brano(d, seme=20 + k)
        b[:SR] *= np.linspace(0, 1, SR)[:, None]
        b[-SR * 3:] *= (np.linspace(1, 0, SR * 3) ** 2)[:, None]
        if k == stacco_nel:
            b[SR * 30:SR * 31] *= 0.02          # stacco di 1 s dentro il brano
        inizi.append(pos)
        parti.append(b)
        pos += len(b)
        silenzio = pause[k] if k < len(pause) else 10.0
        parti.append(np.zeros((int(SR * silenzio), 2), np.float32))
        pos += int(SR * silenzio)
    x = np.concatenate(parti)
    x += (rng.standard_normal(x.shape) * 10 ** (-58 / 20)).astype(np.float32)
    x += _crepitio(len(x), 3, scala=0.004, al_secondo=400)
    x += (0.01 * np.sin(2 * np.pi * 5 * np.arange(len(x)) / SR))[:, None].astype(np.float32)
    return x, inizi


def test_trova_le_pause_giuste():
    x, inizi = _lato()
    inizio, fine, tagli = dividi.trova(x, SR, 1.5, 0)
    assert len(tagli) == 3
    for k, t in enumerate(tagli):
        fine_prec = inizi[k + 1] - int(SR * (2.4, 1.9, 3.1)[k])
        assert fine_prec - SR * 0.5 < t < inizi[k + 1], (k, t / SR)   # dentro la pausa
    assert 3.0 * SR < inizio < 4.0 * SR                       # silenzio iniziale tolto
    assert fine < len(x) - 5 * SR                               # solco d'uscita tolto


def test_numero_di_brani_atteso():
    x, _ = _lato()
    _, _, tagli = dividi.trova(x, SR, 1.5, 4)
    assert len(tagli) == 3
    _, _, due = dividi.trova(x, SR, 1.5, 2)       # se ne chiedo 2: la pausa più lunga
    assert len(due) == 1
    # pausa minima corta: lo stacco interno di 1 s diventa un taglio in più
    _, _, molti = dividi.trova(x, SR, 0.8, 0)
    assert len(molti) == 4


def test_tratti_taglia_e_nomi():
    assert dividi.tratti(10, 100, [50, 30, 200]) == [(10, 30), (30, 50), (50, 100)]
    a = np.ones((SR, 2), np.float32)
    y = dividi.taglia(a, SR, 1000, 3000)
    assert y.shape == (2000, 2) and y[0, 0] == 0 and y[-1, 0] == 0 and y[1000, 0] == 1
    assert dividi.nome_file(3, 'A/B: "x"?', ".flac") == "03 - AB x.flac"
    assert dividi.nome_file(12, "", ".mp3") == "12 - Brano 12.mp3"
    assert dividi.trova(np.zeros((SR, 2), np.float32), SR) == (0, SR, [])


def test_tag_nei_file(tmp_path):
    p = str(tmp_path / "01 - Prova.flac")
    a = (np.random.default_rng(1).standard_normal((SR, 2)) * 0.1).astype(np.float32)
    audio_io.scrivi(p, a, SR, "flac16", tag={"title": "Prova è", "artist": "Paolo", "track": "1/5",
                                            "album": ""})
    r = subprocess.run([audio_io.trova_ffmpeg(), "-hide_banner", "-i", p, "-f", "ffmetadata", "-"],
                       capture_output=True)
    testo = r.stdout.decode("utf-8", "replace").lower()
    assert "title=prova è" in testo and "artist=paolo" in testo and "track=1/5" in testo
    assert "album=" not in testo
