"""Prove di lettura e scrittura: tutti i formati, andata e ritorno."""

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import audio_io  # noqa: E402

SR = 44100


def _segnale(secondi=2.0, canali=2):
    t = np.arange(int(SR * secondi)) / SR
    sx = 0.5 * np.sin(2 * np.pi * 440 * t)
    dx = 0.3 * np.sin(2 * np.pi * 660 * t)
    a = np.stack([sx, dx], axis=1) if canali == 2 else sx[:, None]
    return a.astype(np.float32)


def test_ffmpeg_e_formati():
    print("FFmpeg:", audio_io.trova_ffmpeg())
    disp = audio_io.formati_disponibili()
    print("Formati disponibili:", disp)
    mancanti = [k for k in audio_io.FORMATI if k not in disp]
    print("Formati mancanti:", mancanti)
    for k in ("wav16", "wav24", "wav32f", "aiff16", "aiff24", "flac16", "flac24"):
        assert k in disp


@pytest.mark.parametrize("formato", list(audio_io.FORMATI))
def test_andata_e_ritorno(tmp_path, formato):
    if formato not in audio_io.formati_disponibili():
        pytest.skip("encoder non presente")
    a = _segnale()
    est = audio_io.FORMATI[formato][1]
    p = str(tmp_path / ("prova" + est))
    audio_io.scrivi(p, a, SR, formato)
    b, sr, info = audio_io.leggi(p)
    assert b.shape[1] == 2
    assert info["canali"] == 2
    if formato == "opus":
        assert sr == 48000
        return
    assert sr == SR
    # i formati con perdita possono aggiungere silenzio all'inizio o alla fine
    assert abs(len(b) - len(a)) < SR * 0.1


@pytest.mark.parametrize("formato,bit", [
    ("wav16", 16), ("wav24", 24), ("aiff16", 16), ("aiff24", 24),
    ("flac16", 16), ("flac24", 24),
])
def test_senza_perdita_identico(tmp_path, formato, bit):
    """Un file senza perdita letto e risalvato nello stesso formato resta identico."""
    a = _segnale()
    q = 2.0 ** (bit - 1)
    a = (np.round(a * q) / q).astype(np.float32)  # già quantizzato a quei bit
    est = audio_io.FORMATI[formato][1]
    p1 = str(tmp_path / ("uno" + est))
    p2 = str(tmp_path / ("due" + est))
    audio_io.scrivi(p1, a, SR, formato)
    b, sr, info = audio_io.leggi(p1)
    assert info["bit"] == bit
    assert audio_io.formato_simile(info) == formato
    audio_io.scrivi(p2, b, sr, formato, originale=p1)
    c, _, _ = audio_io.leggi(p2)
    assert np.array_equal(a, b)
    assert np.array_equal(b, c)


def test_wav_float_identico(tmp_path):
    a = _segnale()
    p = str(tmp_path / "f.wav")
    audio_io.scrivi(p, a, SR, "wav32f")
    b, _, info = audio_io.leggi(p)
    assert info["float"]
    assert audio_io.formato_simile(info) == "wav32f"
    assert np.array_equal(a, b)


def test_mono(tmp_path):
    a = _segnale(canali=1)
    p = str(tmp_path / "mono.wav")
    audio_io.scrivi(p, a, SR, "wav16")
    b, _, info = audio_io.leggi(p)
    assert info["canali"] == 1 and b.shape[1] == 1


def test_tag_copiati(tmp_path):
    a = _segnale(0.5)
    p1 = str(tmp_path / "uno.flac")
    audio_io.scrivi(p1, a, SR, "flac16")
    p1t = str(tmp_path / "uno_tag.flac")
    import subprocess
    subprocess.run([audio_io.trova_ffmpeg(), "-y", "-loglevel", "error", "-i", p1,
                    "-c", "copy", "-metadata", "title=Prova AudioLab", p1t], check=True)
    b, sr, _ = audio_io.leggi(p1t)
    p2 = str(tmp_path / "due.mp3")
    if "mp3" not in audio_io.formati_disponibili():
        pytest.skip("mp3 non presente")
    audio_io.scrivi(p2, b, sr, "mp3", originale=p1t)
    r = subprocess.run([audio_io.trova_ffmpeg(), "-hide_banner", "-i", p2],
                       capture_output=True)
    assert "Prova AudioLab" in r.stderr.decode("utf-8", "replace")
