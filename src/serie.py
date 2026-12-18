"""Elaborazione in serie: tutti i file audio di una cartella con lo stesso profilo."""

import os

import analisi
import audio_io
import catena
import controlli

SUFFISSO = "_ottimizzato"


def trova_file(cartella):
    """File audio della cartella (non delle sottocartelle), in ordine alfabetico."""
    est = set(audio_io.ESTENSIONI_INGRESSO)
    out = []
    for n in sorted(os.listdir(cartella), key=str.lower):
        p = os.path.join(cartella, n)
        if os.path.isfile(p) and os.path.splitext(n)[1].lower() in est and not n.startswith("."):
            out.append(p)
    return out


def nome_uscita(percorso, cartella_uscita, formato, suffisso=SUFFISSO):
    """Nome del file elaborato. Senza suffisso si tiene il nome dell'originale, ma mai
    sopra l'originale stesso: in quel caso il suffisso si aggiunge comunque."""
    base = os.path.splitext(os.path.basename(percorso))[0]
    est = audio_io.FORMATI[formato][1]
    p = os.path.join(cartella_uscita, base + suffisso + est)
    if os.path.abspath(p) == os.path.abspath(percorso):
        suffisso = SUFFISSO
        p = os.path.join(cartella_uscita, base + suffisso + est)
    i = 2
    while os.path.exists(p):
        p = os.path.join(cartella_uscita, "%s%s_%d%s" % (base, suffisso, i, est))
        i += 1
    return p


def elabora_uno(percorso, cartella_uscita, profilo, imp, formato=None, percento=None):
    """Elabora un file. formato None = come l'originale. Restituisce (uscita, info);
    info["avvisi"] contiene gli avvisi dei controlli sul file.
    percento(fase, percentuale), se indicato, riceve a che punto è il file."""
    if percento:
        percento(catena.FASI["lettura"][0], 0)
    audio, sr, info_file = audio_io.leggi(percorso)
    p_file = analisi.analizza(audio, sr, os.path.basename(percorso))
    k = formato or audio_io.formato_simile(info_file)
    imp = dict(imp, uscita_float=(k == "wav32f"))
    av = None
    if percento:
        av = catena.Avanzamento(catena.fasi_attive(imp, profilo, p_file, k, lettura=True), percento, k)
        av("lettura", 1)
    out, info = catena.elabora(audio, sr, profilo, p_file, imp, av)
    info["avvisi"] = controlli.avvisi(p_file, profilo)
    uscita = nome_uscita(percorso, cartella_uscita, k, imp.get("suffisso_nome", SUFFISSO))
    if av:
        av("scrittura", 0)
    audio_io.scrivi(uscita, out, sr, k, percorso, av.fase("scrittura") if av else None)
    return uscita, info


def elabora_tutti(file, cartella_uscita, profilo, imp, formato=None,
                  avanzamento=None, fermati=None, percento=None):
    """Elabora la lista di file uno dopo l'altro.

    avanzamento(indice, totale, percorso, stato, testo) viene chiamata prima e
    dopo ogni file (stato: "in corso", "fatto", "errore"); fermati() -> True
    interrompe prima del file successivo. percento(indice, fase, percentuale) riceve
    a che punto è il file in corso. Restituisce la lista dei risultati.
    """
    os.makedirs(cartella_uscita, exist_ok=True)
    risultati = []
    for i, p in enumerate(file):
        if fermati and fermati():
            break
        if avanzamento:
            avanzamento(i, len(file), p, "in corso", "")
        try:
            uscita, info = elabora_uno(p, cartella_uscita, profilo, imp, formato,
                                       (lambda f, pc, i=i: percento(i, f, pc)) if percento else None)
        except Exception as e:
            risultati.append((p, None, str(e)))
            if avanzamento:
                avanzamento(i, len(file), p, "errore", str(e))
            continue
        testo = "%s LUFS · %.1f dBTP" % (
            "-" if info.get("lufs") is None else "%.1f" % info["lufs"], info["true_peak_db"])
        if "clic" in info:
            testo += " · %d clic riparati" % info["clic"]
        if info.get("avvisi"):
            testo += "  ⚠ " + controlli.testo_breve(info["avvisi"])
        risultati.append((p, uscita, testo))
        if avanzamento:
            avanzamento(i, len(file), p, "fatto", testo)
    return risultati
