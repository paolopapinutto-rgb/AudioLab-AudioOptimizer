"""Preset: regolazioni con un nome, salvate in file .json nella cartella
dei dati del programma (una per preset, facili da copiare su un altro computer)."""

import json
import os
import re

ESTENSIONE = ".preset.json"


def cartella():
    """Cartella dei preset (creata se manca)."""
    try:
        from PySide6.QtCore import QStandardPaths
        base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
    except Exception:
        base = ""
    if not base:
        base = os.path.join(os.path.expanduser("~"), ".audiooptimizer")
    c = os.path.join(base, "preset")
    os.makedirs(c, exist_ok=True)
    return c


def nome_valido(nome):
    """Toglie i caratteri che i nomi dei file non accettano; '' se non resta niente."""
    nome = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", str(nome)).strip().strip(".")
    return nome[:60]


def _file(nome, base=None):
    return os.path.join(base or cartella(), nome_valido(nome) + ESTENSIONE)


def elenco(base=None):
    """Nomi dei preset, in ordine alfabetico."""
    base = base or cartella()
    nomi = [f[:-len(ESTENSIONE)] for f in os.listdir(base) if f.endswith(ESTENSIONE)]
    return sorted(nomi, key=str.casefold)


def esiste(nome, base=None):
    return bool(nome_valido(nome)) and os.path.isfile(_file(nome, base))


def salva(nome, regolazioni, base=None):
    """Salva (o sovrascrive) un preset. Restituisce il nome usato."""
    n = nome_valido(nome)
    if not n:
        raise ValueError("Nome del preset non valido")
    dati = {"tipo": "AudioOptimizer preset", "versione": 1, "regolazioni": dict(regolazioni)}
    tmp = _file(n, base) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _file(n, base))
    return n


def apri(nome, base=None):
    """Regolazioni del preset (dict), o None se manca o è rovinato."""
    try:
        with open(_file(nome, base), encoding="utf-8") as f:
            d = json.load(f)
        r = d.get("regolazioni") if isinstance(d, dict) else None
        return r if isinstance(r, dict) else None
    except (OSError, ValueError):
        return None


def elimina(nome, base=None):
    try:
        os.remove(_file(nome, base))
        return True
    except OSError:
        return False
