"""Avvio di AudioOptimizer (la "base").

L'exe contiene Python, Qt, numpy, scipy, FFmpeg e una copia interna del
programma. Gli aggiornamenti stanno in una cartella `app`: dalla base 3 quella
nella cartella dell'utente (dove si può sempre scrivere, anche se macOS fa
girare l'app «in quarantena»), oppure, per i pacchetti vecchi, quella accanto
al programma. All'avvio si usa la più nuova tra queste e la copia interna; se
richiede una base più nuova o non si avvia, si usa la copia interna.
"""

import importlib.abc
import importlib.util
import os
import re
import sys

BASE_VERSIONE = 3
VERSIONE_INTERNA = None   # la compilazione ci scrive la versione della copia interna
LINK_COMPLETO = "https://github.com/paolopapinutto-rgb/AudioLab-AudioOptimizer/releases/latest"
MODULI_APP = ("main", "audio_io", "analisi", "eq_match", "grafico", "tema", "catena", "loudness",
              "ascolto", "stereo", "calore", "serie", "aggiorna", "controlli", "declick", "dividi",
              "decrackle", "dehiss", "rumble", "preset", "ambienza", "deesser", "bilancia", "rinomina",
              "finestra_rinomina", "quarantena", "impostazioni", "finestra_info")

sys.dont_write_bytecode = True


class _CercaApp(importlib.abc.MetaPathFinder):
    """Fa trovare per primi i moduli presenti nella cartella `app`."""

    def __init__(self, cartella):
        self.cartella = cartella

    def find_spec(self, nome, path=None, target=None):
        if "." in nome:
            return None
        f = os.path.join(self.cartella, nome + ".py")
        if os.path.isfile(f):
            return importlib.util.spec_from_file_location(nome, f)
        return None


def _cartella_programma():
    """Cartella che contiene il programma (e la cartella `app`).

    Windows: la cartella di AudioOptimizer.exe.
    Mac: la cartella che contiene AudioOptimizer.app (fuori dal pacchetto,
    così l'aggiornamento non tocca l'app firmata).
    """
    if getattr(sys, "frozen", False):
        exe = os.path.abspath(sys.executable)
        parti = exe.split(os.sep)
        for i in range(len(parti) - 1, 0, -1):
            if parti[i].endswith(".app") and parti[i + 1:i + 3] == ["Contents", "MacOS"]:
                return os.sep.join(parti[:i]) or os.sep
        return os.path.dirname(exe)
    return os.path.dirname(os.path.abspath(__file__))


def cartella_utente():
    """Cartella dei dati di AudioOptimizer nella cartella dell'utente (contiene `app`)."""
    if sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    elif os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        base = os.path.join(base, "AudioLab")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "AudioOptimizer")


def _versione(file_main):
    try:
        with open(file_main, encoding="utf-8") as f:
            m = re.search(r'^VERSIONE\s*=\s*"([^"]+)"', f.read(), re.M)
        return tuple(int(x) for x in re.findall(r"\d+", m.group(1))) if m else ()
    except OSError:
        return ()


def _base_minima(file_main):
    try:
        with open(file_main, encoding="utf-8") as f:
            m = re.search(r"^BASE_MINIMA\s*=\s*(\d+)", f.read(), re.M)
        return int(m.group(1)) if m else 1
    except OSError:
        return None


def _togli_moduli_app(cartella):
    for n in MODULI_APP:
        sys.modules.pop(n, None)
    sys.meta_path[:] = [m for m in sys.meta_path if not isinstance(m, _CercaApp)]
    norm = os.path.normcase(os.path.abspath(cartella))
    sys.path[:] = [p for p in sys.path
                   if not p or os.path.normcase(os.path.abspath(p)) != norm]


def _avviso(testo, solo_testo):
    """Messaggio all'utente (in modalità prova finisce solo nel risultato)."""
    if solo_testo:
        return
    from PySide6.QtWidgets import QApplication, QMessageBox
    app = QApplication.instance() or QApplication(sys.argv)
    box = QMessageBox()
    box.setWindowTitle("AudioOptimizer")
    box.setIcon(QMessageBox.Warning)
    box.setTextFormat(1)  # testo con link
    box.setText(testo)
    box.exec()
    return app


def carica():
    """Importa il modulo `main` dalla cartella app o dalla copia interna.

    Restituisce (modulo, origine, avviso)."""
    solo_testo = len(sys.argv) >= 2 and sys.argv[1].startswith("--")
    avviso = ""
    # cartelle app candidate: prima quella dell'utente (a parità di versione vince lei)
    candidate = []
    for i, cartella in enumerate((os.path.join(cartella_utente(), "app"),
                                  os.path.join(_cartella_programma(), "app"))):
        file_main = os.path.join(cartella, "main.py")
        if not os.path.isfile(file_main):
            continue
        richiesta = _base_minima(file_main)
        if richiesta is not None and richiesta > BASE_VERSIONE:
            if not avviso:
                avviso = ("Questo aggiornamento richiede la base %d (hai la base %d).<br><br>"
                          "Scarica il pacchetto completo:<br><a href='%s'>%s</a><br><br>"
                          "Intanto si avvia la versione interna." %
                          (richiesta, BASE_VERSIONE, LINK_COMPLETO, LINK_COMPLETO))
            continue
        candidate.append((_versione(file_main), -i, cartella))
    scelta = max(candidate)[2] if candidate else None
    interna = tuple(int(x) for x in re.findall(r"\d+", VERSIONE_INTERNA or ""))
    if scelta and interna and max(candidate)[0] < interna:
        scelta = None            # il pacchetto installato è più nuovo dell'aggiornamento
    if scelta is None:
        if avviso:               # c'era solo un aggiornamento per una base più nuova
            _avviso(avviso, solo_testo)
    else:
        avviso = ""
        sys.meta_path.insert(0, _CercaApp(scelta))
        try:
            import main
            origine = "cartella utente" if scelta.startswith(cartella_utente()) else "cartella app"
            return main, origine, ""
        except Exception as e:   # aggiornamento rovinato: si usa la copia interna
            _togli_moduli_app(scelta)
            avviso = ("L'aggiornamento nella cartella app non si avvia:<br>%s<br><br>"
                      "Si avvia la versione interna." % e)
            _avviso(avviso, solo_testo)

    import main
    return main, "interna", avviso


def avvia():
    os.environ["AUDIOOPTIMIZER_BASE"] = str(BASE_VERSIONE)
    main, origine, avviso = carica()
    os.environ["AUDIOOPTIMIZER_ORIGINE"] = origine

    if len(sys.argv) >= 3 and sys.argv[1] == "--versione":
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            f.write("app %s\nbase %d\norigine %s\n" % (main.VERSIONE, BASE_VERSIONE, origine))
            f.write("cartella_utente %s\n" % cartella_utente())
            if avviso:
                f.write("avviso %s\n" % re.sub("<[^>]+>", " ", avviso))
        return
    main.main()


if __name__ == "__main__":
    avvia()
