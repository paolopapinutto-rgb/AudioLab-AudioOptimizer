"""Impostazioni del programma, salvate sul computer (registro di Windows o
preferenze del Mac) con QSettings."""

import json
import os

from PySide6.QtCore import QSettings, QStandardPaths

PREDEFINITE = {
    "tema": "auto",                  # auto / chiaro / scuro
    "riapri_profilo": True,
    "ricorda_regolazioni": True,
    "ricorda_cartelle": True,
    "controlla_aggiornamenti": False,
    "chiedi_salvare": True,          # alla chiusura, se il brano non è salvato
    "aggiungi_suffisso": True,       # "_ottimizzato" nel nome dei file salvati
}


class Impostazioni:
    def __init__(self, qsettings=None):
        self.q = qsettings or QSettings("AudioLab", "AudioOptimizer")

    # --- opzioni semplici ---
    def get(self, chiave):
        v = self.q.value(chiave, PREDEFINITE[chiave])
        if isinstance(PREDEFINITE[chiave], bool):
            return v in (True, "true", "True", 1, "1")
        return v

    def set(self, chiave, valore):
        self.q.setValue(chiave, valore)
        self.q.sync()

    # --- regolazioni della scheda Elabora ---
    def regolazioni(self):
        testo = self.q.value("regolazioni", "")
        try:
            d = json.loads(testo) if testo else None
        except ValueError:
            d = None
        return d if isinstance(d, dict) else None

    def salva_regolazioni(self, d):
        self.q.setValue("regolazioni", json.dumps(d))
        self.q.sync()

    def cancella_regolazioni(self):
        self.q.remove("regolazioni")
        self.q.sync()

    # --- cartelle ---
    def cartella(self, nome):
        if not self.get("ricorda_cartelle"):
            return ""
        c = self.q.value("cartelle/" + nome, "")
        return c if c and os.path.isdir(c) else ""

    def ricorda_cartella(self, nome, percorso):
        if not percorso:
            return
        c = percorso if os.path.isdir(percorso) else os.path.dirname(percorso)
        self.q.setValue("cartelle/" + nome, c)
        self.q.sync()

    # --- ultimo profilo di riferimento ---
    @staticmethod
    def file_ultimo_profilo():
        base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
        if not base:
            base = os.path.join(os.path.expanduser("~"), ".audiooptimizer")
        return os.path.join(base, "ultimo_riferimento.profilo.json")
