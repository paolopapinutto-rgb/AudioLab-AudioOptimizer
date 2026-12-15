"""Lettura e scrittura dei file audio tramite FFmpeg.

L'audio viene letto in un array numpy float32 di forma (campioni, canali),
con valori tra -1 e 1, e riscritto nel formato scelto.
"""

import os
import re
import shutil
import subprocess
import sys

import numpy as np

# Su Windows i processi di FFmpeg non devono aprire una finestra nera
_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

# Formati di uscita: chiave -> (descrizione, estensione, encoder, argomenti)
FORMATI = {
    "wav16": ("WAV 16 bit", ".wav", "pcm_s16le", ["-c:a", "pcm_s16le"]),
    "wav24": ("WAV 24 bit", ".wav", "pcm_s24le", ["-c:a", "pcm_s24le"]),
    "wav32f": ("WAV 32 bit float", ".wav", "pcm_f32le", ["-c:a", "pcm_f32le"]),
    "aiff16": ("AIFF 16 bit", ".aiff", "pcm_s16be", ["-c:a", "pcm_s16be"]),
    "aiff24": ("AIFF 24 bit", ".aiff", "pcm_s24be", ["-c:a", "pcm_s24be"]),
    "flac16": ("FLAC 16 bit", ".flac", "flac", ["-c:a", "flac", "-sample_fmt", "s16"]),
    "flac24": ("FLAC 24 bit", ".flac", "flac", ["-c:a", "flac", "-sample_fmt", "s32"]),
    "mp3": ("MP3 320 kbps", ".mp3", "libmp3lame", ["-c:a", "libmp3lame", "-b:a", "320k"]),
    "m4a": ("M4A (AAC) 256 kbps", ".m4a", "aac", ["-c:a", "aac", "-b:a", "256k"]),
    "ogg": ("OGG Vorbis (qualità 8)", ".ogg", "libvorbis", ["-c:a", "libvorbis", "-q:a", "8"]),
    "opus": ("OPUS 192 kbps", ".opus", "libopus", ["-c:a", "libopus", "-b:a", "192k"]),
}

# Estensioni che si possono aprire (FFmpeg ne legge anche altre)
ESTENSIONI_INGRESSO = [
    ".wav", ".aif", ".aiff", ".flac", ".mp3", ".m4a", ".aac", ".mp4",
    ".ogg", ".oga", ".opus", ".wma", ".alac", ".caf", ".ape", ".wv",
]

_CANALI_PER_NOME = {
    "mono": 1, "stereo": 2, "2.1": 3, "3.0": 3, "quad": 4, "4.0": 4,
    "5.0": 5, "5.1": 6, "6.1": 7, "7.1": 8,
}


class ErroreAudio(Exception):
    """Errore leggibile da mostrare all'utente."""


def trova_ffmpeg():
    """Percorso di ffmpeg: accanto al programma, poi imageio-ffmpeg, poi PATH."""
    nome = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    cartelle = []
    if getattr(sys, "frozen", False):
        cartelle.append(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)))
        cartelle.append(os.path.dirname(sys.executable))
    cartelle.append(os.path.dirname(os.path.abspath(__file__)))
    for c in cartelle:
        p = os.path.join(c, nome)
        if os.path.isfile(p):
            return p
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    p = shutil.which("ffmpeg")
    if p:
        return p
    raise ErroreAudio("FFmpeg non trovato.")


def _esegui(cmd, input_bytes=None):
    return subprocess.run(
        cmd, input=input_bytes, capture_output=True, creationflags=_NO_WINDOW
    )


_encoder_cache = None


def encoder_disponibili():
    """Insieme degli encoder audio presenti nel FFmpeg in uso."""
    global _encoder_cache
    if _encoder_cache is None:
        r = _esegui([trova_ffmpeg(), "-hide_banner", "-encoders"])
        testo = r.stdout.decode("utf-8", "replace")
        _encoder_cache = set(re.findall(r"^\s*A\S*\s+(\S+)", testo, re.M))
    return _encoder_cache


def formati_disponibili():
    """Chiavi di FORMATI il cui encoder è presente."""
    enc = encoder_disponibili()
    return [k for k, v in FORMATI.items() if v[2] in enc]


def informazioni(percorso):
    """Legge formato, durata, frequenza, canali e bit del primo flusso audio."""
    if not os.path.isfile(percorso):
        raise ErroreAudio("File non trovato: %s" % percorso)
    r = _esegui([trova_ffmpeg(), "-hide_banner", "-i", percorso])
    testo = r.stderr.decode("utf-8", "replace")

    m = re.search(r"Stream #\S+.*?: Audio: (.+)", testo)
    if not m:
        raise ErroreAudio("Nel file non c'è audio leggibile:\n%s" % percorso)
    riga = m.group(1)
    parti = [p.strip() for p in riga.split(",")]

    codec = parti[0].split(" ")[0]
    frequenza = None
    canali = None
    nome_canali = ""
    formato_campioni = ""
    for i, p in enumerate(parti):
        hz = re.match(r"(\d+) Hz", p)
        if hz:
            frequenza = int(hz.group(1))
            if i + 1 < len(parti):
                nome_canali = parti[i + 1]
            if i + 2 < len(parti):
                formato_campioni = parti[i + 2]
            break
    if frequenza is None:
        raise ErroreAudio("Frequenza di campionamento non riconosciuta.")

    n = re.match(r"(\d+) channels", nome_canali)
    if n:
        canali = int(n.group(1))
    else:
        base = nome_canali.split("(")[0]
        canali = _CANALI_PER_NOME.get(base, 2)

    bit = None
    b = re.search(r"\((\d+) bit\)", formato_campioni)
    if b:
        bit = int(b.group(1))
    elif formato_campioni.startswith("s16"):
        bit = 16
    elif formato_campioni.startswith("s32"):
        bit = 32
    elif formato_campioni.startswith("flt") or formato_campioni.startswith("dbl"):
        bit = 32
    if codec in ("pcm_s24le", "pcm_s24be"):
        bit = 24

    durata = None
    d = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", testo)
    if d:
        durata = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3))

    contenitore = ""
    c = re.search(r"Input #0, ([^,]+)", testo)
    if c:
        contenitore = c.group(1)

    return {
        "percorso": percorso,
        "contenitore": contenitore,
        "codec": codec,
        "frequenza": frequenza,
        "canali": canali,
        "nome_canali": nome_canali,
        "bit": bit,
        "float": formato_campioni.startswith(("flt", "dbl")),
        "durata": durata,
    }


def formato_simile(info):
    """Formato di uscita più vicino a quello del file aperto."""
    est = os.path.splitext(info["percorso"])[1].lower()
    bit = info.get("bit") or 16
    if est == ".wav":
        if info.get("float"):
            k = "wav32f"
        else:
            k = "wav24" if bit >= 24 else "wav16"
    elif est in (".aif", ".aiff"):
        k = "aiff24" if bit >= 24 else "aiff16"
    elif est == ".flac":
        k = "flac24" if bit >= 24 else "flac16"
    elif est == ".mp3":
        k = "mp3"
    elif est in (".m4a", ".aac", ".mp4", ".alac"):
        k = "m4a"
    elif est in (".ogg", ".oga"):
        k = "ogg"
    elif est == ".opus":
        k = "opus"
    else:
        k = "wav24"
    return k if k in formati_disponibili() else "wav24"


def leggi(percorso):
    """Restituisce (audio float32 [campioni, canali], frequenza, info)."""
    info = informazioni(percorso)
    sr, ch = info["frequenza"], info["canali"]
    cmd = [
        trova_ffmpeg(), "-hide_banner", "-loglevel", "error",
        "-i", percorso, "-map", "0:a:0", "-vn",
        "-f", "f32le", "-acodec", "pcm_f32le", "-ar", str(sr), "-ac", str(ch), "-",
    ]
    r = _esegui(cmd)
    if r.returncode != 0:
        raise ErroreAudio("Lettura non riuscita:\n%s" % r.stderr.decode("utf-8", "replace"))
    audio = np.frombuffer(r.stdout, dtype="<f4")
    audio = audio[: (len(audio) // ch) * ch].reshape(-1, ch).copy()
    return audio, sr, info


def scrivi(percorso, audio, frequenza, formato, originale=None, avanzamento=None, tag=None):
    """Scrive l'audio nel formato scelto.

    Se `originale` è indicato, ne copia i tag (titolo, artista…); `tag` (dict,
    per esempio {"title": …, "track": "3/8"}) li imposta o li sostituisce.
    avanzamento(frazione 0..1), se indicato, riceve a che punto è la scrittura.
    """
    if formato not in FORMATI:
        raise ErroreAudio("Formato sconosciuto: %s" % formato)
    if formato not in formati_disponibili():
        raise ErroreAudio("Il formato %s non è disponibile." % FORMATI[formato][0])
    audio = np.ascontiguousarray(audio, dtype="<f4")
    if audio.ndim == 1:
        audio = audio[:, None]
    ch = audio.shape[1]

    cmd = [
        trova_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
        "-f", "f32le", "-ar", str(frequenza), "-ac", str(ch), "-i", "-",
    ]
    if originale:
        cmd += ["-i", originale, "-map", "0:a", "-map_metadata", "1"]
    cmd += FORMATI[formato][3]
    for chiave, valore in (tag or {}).items():
        if valore not in (None, ""):
            cmd += ["-metadata", "%s=%s" % (chiave, valore)]
    cmd.append(percorso)

    if avanzamento is None:
        r = _esegui(cmd, input_bytes=audio.tobytes())
        codice, errori = r.returncode, r.stderr
    else:
        codice, errori = _esegui_a_pezzi(cmd, audio, frequenza, avanzamento)
    if codice != 0:
        raise ErroreAudio("Salvataggio non riuscito:\n%s" % errori.decode("utf-8", "replace"))


def _esegui_a_pezzi(cmd, audio, frequenza, avanzamento):
    """Passa l'audio a FFmpeg un secondo alla volta, così si sa a che punto è."""
    import threading
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, creationflags=_NO_WINDOW)
    errori = []
    lettore = threading.Thread(target=lambda: errori.append(proc.stderr.read()), daemon=True)
    lettore.start()
    n = len(audio)
    passo = max(1, int(frequenza))
    try:
        for a in range(0, n, passo):
            proc.stdin.write(audio[a:a + passo].tobytes())
            avanzamento(min(a + passo, n) / n)
    except (BrokenPipeError, OSError):
        pass  # FFmpeg si è fermato: l'errore arriva dal suo codice d'uscita
    finally:
        try:
            proc.stdin.close()
        except OSError:
            pass
    codice = proc.wait()
    lettore.join(5)
    return codice, (errori[0] if errori else b"")
