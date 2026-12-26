"""Mac: l'app «in quarantena» (App Translocation).

Quando un'app scaricata da internet si apre dalla cartella in cui è stata
estratta (o dal .dmg), macOS la fa girare da una copia temporanea in sola
lettura. Gli aggiornamenti non ne soffrono più (stanno nella cartella
dell'utente), ma la quarantena resta finché non la si toglie. Qui si trova la
posizione vera dell'app e si toglie la quarantena dalla sua cartella, come fa
il comando  xattr -dr com.apple.quarantine  nel Terminale.
"""

import os
import subprocess
import sys


ISTRUZIONI = (
    "Per toglierla a mano, una volta sola: chiudi AudioOptimizer, sposta con il Finder la cartella "
    "AudioOptimizer in Applicazioni, poi nel Terminale scrivi  xattr -dr com.apple.quarantine  "
    "(con uno spazio alla fine), trascina dentro la cartella e premi Invio. "
    "Gli aggiornamenti funzionano comunque.")


def eseguibile():
    return os.path.abspath(sys.executable)


def in_quarantena(percorso=None):
    p = percorso or eseguibile()
    return sys.platform == "darwin" and "AppTranslocation" in p.replace("\\", "/").split("/")


def _pacchetto(percorso):
    """Da .../Nome.app/Contents/MacOS/eseguibile a .../Nome.app."""
    parti = percorso.split("/")
    for i in range(len(parti) - 1, 0, -1):
        if parti[i].endswith(".app"):
            return "/".join(parti[:i + 1])
    return None


def posizione_vera():
    """Dov'è davvero AudioOptimizer.app (fuori dalla copia temporanea), o None.

    Usa le funzioni del sistema SecTranslocateIsTranslocatedURL e
    SecTranslocateCreateOriginalPathForURL (Security.framework)."""
    if not in_quarantena():
        return None
    app = _pacchetto(eseguibile())
    if not app:
        return None
    try:
        import ctypes
        from ctypes import byref, c_bool, c_char_p, c_long, c_void_p, create_string_buffer
        cf = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        sec = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/Security.framework/Security")
        cf.CFURLCreateFromFileSystemRepresentation.restype = c_void_p
        cf.CFURLCreateFromFileSystemRepresentation.argtypes = [c_void_p, c_char_p, c_long, c_bool]
        cf.CFURLGetFileSystemRepresentation.restype = c_bool
        cf.CFURLGetFileSystemRepresentation.argtypes = [c_void_p, c_bool, c_char_p, c_long]
        cf.CFRelease.argtypes = [c_void_p]
        sec.SecTranslocateIsTranslocatedURL.restype = c_bool
        sec.SecTranslocateIsTranslocatedURL.argtypes = [c_void_p, ctypes.POINTER(c_bool), c_void_p]
        sec.SecTranslocateCreateOriginalPathForURL.restype = c_void_p
        sec.SecTranslocateCreateOriginalPathForURL.argtypes = [c_void_p, c_void_p]
        dati = app.encode("utf-8")
        url = cf.CFURLCreateFromFileSystemRepresentation(None, dati, len(dati), True)
        if not url:
            return None
        try:
            tras = c_bool(False)
            if not sec.SecTranslocateIsTranslocatedURL(url, byref(tras), None) or not tras.value:
                return None
            orig = sec.SecTranslocateCreateOriginalPathForURL(url, None)
            if not orig:
                return None
            try:
                buf = create_string_buffer(4096)
                if not cf.CFURLGetFileSystemRepresentation(orig, True, buf, 4096):
                    return None
                vero = buf.value.decode("utf-8").rstrip("/")
            finally:
                cf.CFRelease(orig)
        finally:
            cf.CFRelease(url)
        return vero if vero.endswith(".app") and os.path.isdir(vero) else None
    except Exception:
        return None


def cartella_da_liberare(app_vera):
    """La cartella AudioOptimizer che contiene l'app (se si chiama così), altrimenti l'app."""
    cartella = os.path.dirname(app_vera)
    return cartella if os.path.basename(cartella).lower().startswith("audiooptimizer") else app_vera


def libera_e_riavvia(app_vera):
    """Toglie la quarantena e riapre l'app dalla sua posizione vera. True se riuscito."""
    bersaglio = cartella_da_liberare(app_vera)
    r = subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", bersaglio],
                       capture_output=True)
    if r.returncode != 0:
        return False
    subprocess.Popen(["/usr/bin/open", "-n", app_vera])
    return True
