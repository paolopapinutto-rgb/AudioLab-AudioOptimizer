"""Toglie un testo (per esempio «_ottimizzato») dai nomi dei file di una cartella.

Cambia solo i nomi, mai il contenuto, e non sovrascrive niente: se il nome
nuovo è già preso, quel file si salta. Tiene la lista di quello che ha fatto,
così si può tornare indietro.
"""

import os

TESTO = "_ottimizzato"


def proposte(cartella, testo=TESTO, sottocartelle=False):
    """Lista di (percorso attuale, percorso nuovo, stato). stato: "ok" oppure
    "esiste" (il nome nuovo è già preso, il file verrà saltato)."""
    if not testo:
        return []
    out = []
    nuovi = set()
    for radice, cartelle, file in os.walk(cartella):
        if not sottocartelle:
            cartelle[:] = []
        cartelle.sort(key=str.casefold)
        for nome in sorted(file, key=str.casefold):
            base, est = os.path.splitext(nome)
            if testo not in base or nome.startswith("."):
                continue
            nuovo_base = base.replace(testo, "").strip()
            if not nuovo_base:
                continue
            vecchio = os.path.join(radice, nome)
            nuovo = os.path.join(radice, nuovo_base + est)
            chiave = os.path.normcase(nuovo)
            stato = "esiste" if os.path.exists(nuovo) or chiave in nuovi else "ok"
            if stato == "ok":
                nuovi.add(chiave)
            out.append((vecchio, nuovo, stato))
    return out


def esegui(lista):
    """Rinomina i file con stato "ok". Restituisce (fatti, errori): fatti è la lista
    di (vecchio, nuovo) per tornare indietro, errori la lista di (vecchio, messaggio)."""
    fatti, errori = [], []
    for vecchio, nuovo, stato in lista:
        if stato != "ok":
            continue
        try:
            if os.path.exists(nuovo):
                raise OSError("il nome nuovo è già preso")
            os.rename(vecchio, nuovo)
            fatti.append((vecchio, nuovo))
        except OSError as e:
            errori.append((vecchio, str(e)))
    return fatti, errori


def annulla(fatti):
    """Rimette i nomi di prima. Restituisce il numero di file rimessi a posto."""
    n = 0
    for vecchio, nuovo in reversed(fatti):
        try:
            if os.path.exists(nuovo) and not os.path.exists(vecchio):
                os.rename(nuovo, vecchio)
                n += 1
        except OSError:
            pass
    return n
