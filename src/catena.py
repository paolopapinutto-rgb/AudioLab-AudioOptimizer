"""Catena di elaborazione: EQ match, ampiezza stereo, calore, poi volume (LUFS) e limiter.

Usata sia per il singolo file sia (più avanti) per l'elaborazione in serie.
"""

import numpy as np

import ambienza
import bilancia
import analisi
import declick
import deesser
import decrackle
import dehiss
import rumble
import calore
import eq_match
import loudness
import stereo

PREDEFINITE = {
    "restauro_attivo": False,      # restauro vinile (declick)
    "declick_sensibilita": "media",  # bassa / media / alta
    "decrackle_quantita": 0.0,     # crepitio: 0 = spento
    "dehiss_quantita": 0.0,        # fruscio di fondo: 0 = spento
    "antirumble": False,           # passa-alto a 22 Hz contro il rombo del giradischi
    "bilancia_lr": False,          # sinistra e destra allo stesso livello
    "eq_attivo": True,
    "eq_quantita": 0.7,        # 0..1
    "eq_dettaglio": "medio",   # morbido / medio / preciso
    "deesser_attivo": False,       # abbassa le sibilanti della voce
    "deesser_db": 6.0,             # riduzione massima
    "deesser_frequenza": "auto",   # auto / 5k / 7k / 9k
    "stereo_attivo": True,
    "stereo_quantita": 0.5,    # 0..1
    "bassi_mono": False,
    "stereo_precisione": "bande",  # bande / fine / eq (EQ separato sui lati)
    "calore_attivo": False,
    "calore_quantita": 0.2,    # 0..1
    "calore_carattere": "nastro",
    "ambienza_attivo": False,      # riverbero leggero
    "ambienza_quantita": 0.25,
    "ambienza_tipo": "stanza",     # stanza / sala / piatto
    "volume": "riferimento",   # riferimento / scelto / invariato
    "lufs_scelto": -14.0,
    "tetto_db": -1.0,
    "non_schiacciare": True,
    "limiter": True,
    "uscita_float": False,     # il file salvato è WAV 32 bit float (decide chi salva)
}

TETTI = [-0.1, -0.3, -0.5, -1.0, -1.5, -2.0]


def impostazioni(**modifiche):
    d = dict(PREDEFINITE)
    d.update(modifiche)
    return d


def lufs_obiettivo(imp, profilo_rif):
    if imp["volume"] == "scelto":
        return float(imp["lufs_scelto"])
    if imp["volume"] == "riferimento" and profilo_rif and profilo_rif.get("lufs") is not None:
        return float(profilo_rif["lufs"])
    return None


def guadagni_stereo(imp, profilo_rif, profilo_file):
    if not imp.get("stereo_attivo", True) or profilo_file.get("canali", 2) < 2:
        return None
    if profilo_rif is None:
        if not imp["bassi_mono"]:
            return None
        bande_file = profilo_file["bande_stereo"]
        bande_rif = bande_file  # solo bassi in mono
        quantita = 0.0
    else:
        forti = analisi.usa_forti(profilo_rif, profilo_file)
        bande_rif = analisi.dato(profilo_rif, "bande_stereo", forti)
        bande_file = analisi.dato(profilo_file, "bande_stereo", forti)
        quantita = imp["stereo_quantita"]
    g = stereo.guadagni_bande(bande_rif, bande_file, quantita, imp["bassi_mono"])
    return g if abs(g).max() > 0.05 else None


def correzione_lati(imp, profilo_rif, profilo_file):
    """Curva da applicare ai lati: (frequenze, curva_db, guadagni_per_banda) o None."""
    if not imp.get("stereo_attivo", True) or profilo_file.get("canali", 2) < 2:
        return None
    forti = analisi.usa_forti(profilo_rif, profilo_file) if profilo_rif is not None else True
    bande_file = analisi.dato(profilo_file, "bande_stereo", forti)
    if imp.get("stereo_precisione") == "fine" and profilo_rif is not None:
        n = min(len(profilo_rif["frequenze"]), len(profilo_file["frequenze"]))
        f, curva = stereo.curva_fine(
            profilo_rif["frequenze"][:n],
            analisi.dato(profilo_rif, "mid_db", forti)[:n], analisi.dato(profilo_rif, "side_db", forti)[:n],
            analisi.dato(profilo_file, "mid_db", forti)[:n], analisi.dato(profilo_file, "side_db", forti)[:n],
            imp["stereo_quantita"], imp["bassi_mono"])
        if np.max(np.abs(curva)) <= 0.05:
            return None
        return f, curva, stereo.bande_da_curva(bande_file, f, curva)
    if imp.get("stereo_precisione") == "eq" and profilo_rif is not None:
        # EQ separato sui lati: con il dettaglio scelto per l'EQ
        n = min(len(profilo_rif["frequenze"]), len(profilo_file["frequenze"]))
        curva_eq = np.zeros(n)
        if imp.get("eq_attivo", True) and imp["eq_quantita"] > 0:
            curva_eq = eq_match.correzione(profilo_rif, profilo_file, imp["eq_dettaglio"],
                                           imp["eq_quantita"])[1][:n]
        f, curva = stereo.curva_eq_lati(
            profilo_rif["frequenze"][:n],
            analisi.dato(profilo_rif, "mid_db", forti)[:n], analisi.dato(profilo_rif, "side_db", forti)[:n],
            analisi.dato(profilo_file, "mid_db", forti)[:n], analisi.dato(profilo_file, "side_db", forti)[:n],
            curva_eq, eq_match.DETTAGLI.get(imp["eq_dettaglio"], eq_match.DETTAGLI["medio"])[1],
            imp["stereo_quantita"], imp["bassi_mono"])
        if np.max(np.abs(curva)) <= 0.05:
            return None
        return f, curva, stereo.bande_da_curva(bande_file, f, curva)
    g = guadagni_stereo(imp, profilo_rif, profilo_file)
    if g is None:
        return None
    f, curva = stereo.curva_lati(bande_file, g)
    return f, curva, g


# fasi dell'elaborazione: nome mostrato e peso (tempo relativo, misurato su un brano di 4 minuti)
FASI = {
    "lettura": ("Lettura e analisi", 3.0),
    "restauro": ("Restauro vinile", 3.5),
    "eq": ("Equalizzazione", 1.0),
    "deesser": ("De-esser", 0.5),
    "stereo": ("Ampiezza stereo", 0.5),
    "calore": ("Calore", 3.0),
    "ambienza": ("Ambienza", 1.5),
    "volume": ("Volume e limiter", 10.0),
    "scrittura": ("Scrittura del file", 1.0),
}
# la scrittura pesa di più nei formati compressi (il codificatore è lento)
PESO_SCRITTURA = {"mp3": 3.5, "m4a": 6.0, "ogg": 3.0, "opus": 3.3, "flac16": 1.0, "flac24": 1.0}


def fasi_attive(imp, profilo_rif, profilo_file, formato=None, lettura=False):
    """Fasi che l'elaborazione eseguirà davvero (formato: se c'è anche la scrittura;
    lettura: se prima si legge e si analizza il file, come nella Serie)."""
    f = ["lettura"] if lettura else []
    if imp.get("restauro_attivo", False):
        f.append("restauro")
    if profilo_rif is not None and imp.get("eq_attivo", True) and imp["eq_quantita"] > 0:
        f.append("eq")
    if imp.get("deesser_attivo", False) and imp.get("deesser_db", 0) > 0:
        f.append("deesser")
    if correzione_lati(imp, profilo_rif, profilo_file) is not None:
        f.append("stereo")
    if imp.get("calore_attivo", True) and imp["calore_quantita"] > 0:
        f.append("calore")
    if imp.get("ambienza_attivo", False) and imp.get("ambienza_quantita", 0) > 0:
        f.append("ambienza")
    f.append("volume")
    if formato is not None:
        f.append("scrittura")
    return f


class Avanzamento:
    """Trasforma l'avanzamento di ogni fase in una percentuale unica.

    richiamo(testo della fase, percentuale 0..100) viene chiamato solo quando
    la percentuale intera cambia (o cambia la fase)."""

    def __init__(self, fasi, richiamo, formato=None):
        self.richiamo = richiamo
        self.pesi = {k: (PESO_SCRITTURA.get(formato, 0.7) if k == "scrittura" else FASI[k][1])
                     for k in fasi}
        self.totale = sum(self.pesi.values()) or 1.0
        self.inizio = {}
        t = 0.0
        for k in fasi:
            self.inizio[k] = t
            t += self.pesi[k]
        self._ultimo = None

    def __call__(self, fase, frazione):
        if fase not in self.pesi:
            return
        frazione = min(1.0, max(0.0, float(frazione)))
        pc = int(100 * (self.inizio[fase] + self.pesi[fase] * frazione) / self.totale)
        chiave = (fase, pc)
        if chiave != self._ultimo:
            self._ultimo = chiave
            self.richiamo(FASI[fase][0], pc)

    def fase(self, nome):
        """Funzione avanzamento(frazione) per una sola fase."""
        return lambda f: self(nome, f)


def _timbro(audio, sr, profilo_rif, profilo_file, imp, lufs_riferimento, tieni_rumore=False,
            avanzamento=None):
    """Restauro, EQ, stereo e calore (tutto tranne il volume)."""
    av = avanzamento or (lambda fase, f: None)
    info = {"eq": False, "stereo": False, "calore": False, "restauro": False}
    if imp.get("restauro_attivo", False):
        prima = np.asarray(audio, dtype=np.float32)
        av("restauro", 0)
        rombo = imp.get("antirumble", False)
        crepitio = float(imp.get("decrackle_quantita", 0.0))
        fruscio = float(imp.get("dehiss_quantita", 0.0))
        # passi attivi del restauro, con il loro peso nella barra di avanzamento
        passi = [("declick", 5.5)] + ([("decrackle", 2.0)] if crepitio > 0 else []) + \
                ([("dehiss", 1.5)] if fruscio > 0 else []) + ([("rumble", 0.5)] if rombo else [])
        tot = sum(p for _, p in passi)
        quota, t = {}, 0.0
        for nome, p in passi:
            quota[nome] = (t / tot, p / tot)
            t += p

        def av_passo(nome):
            a, b = quota[nome]
            return lambda f: av("restauro", a + b * f)

        audio, info["clic"] = declick.applica(prima, sr, imp.get("declick_sensibilita", "media"),
                                              av_passo("declick"))
        if crepitio > 0:
            audio, _ = decrackle.applica(audio, sr, crepitio, av_passo("decrackle"))
        if fruscio > 0:
            audio = dehiss.applica(audio, sr, fruscio, av_passo("dehiss"))
        if rombo:
            audio = rumble.applica(audio, sr)
        av("restauro", 1)
        info["restauro"] = True
        if tieni_rumore:  # per l'ascolto "Tolto"
            info["rumore"] = prima - audio
    info["bilancia"] = False
    if imp.get("bilancia_lr", False):
        diff = profilo_file.get("sbilanciamento_db") if profilo_file else None
        if diff is None:
            diff = bilancia.misura(audio, sr)
        if bilancia.da_correggere(diff):
            audio = bilancia.applica(audio, diff)
            info["bilancia"] = True
            info["bilanciato_db"] = diff
    if profilo_rif is not None and imp.get("eq_attivo", True) and imp["eq_quantita"] > 0:
        av("eq", 0)
        f, d, _, _ = eq_match.correzione(profilo_rif, profilo_file,
                                         imp["eq_dettaglio"], imp["eq_quantita"])
        audio, _ = eq_match.applica(audio, sr, f, d, lufs_riferimento, proteggi_picchi=False)
        info["eq"] = True
    info["deesser"] = False
    if imp.get("deesser_attivo", False) and imp.get("deesser_db", 0) > 0:
        av("deesser", 0)
        prima_d = np.asarray(audio, dtype=np.float32)
        audio, info["sibilanti"] = deesser.applica(prima_d, sr, float(imp["deesser_db"]),
                                                   imp.get("deesser_frequenza", "auto"))
        info["deesser"] = True
        if tieni_rumore:  # nell'ascolto "Tolto" anche le sibilanti abbassate
            tolto = prima_d - audio
            info["rumore"] = info["rumore"] + tolto if "rumore" in info else tolto
    lati = correzione_lati(imp, profilo_rif, profilo_file)
    if lati is not None:
        av("stereo", 0)
        audio = stereo.applica_curva(audio, sr, lati[0], lati[1])
        info["stereo"] = True
    if imp.get("calore_attivo", True) and imp["calore_quantita"] > 0:
        av("calore", 0)
        audio = calore.applica(audio, sr, imp["calore_quantita"], imp["calore_carattere"])
        info["calore"] = True
    info["ambienza"] = False
    if imp.get("ambienza_attivo", False) and imp.get("ambienza_quantita", 0) > 0:
        av("ambienza", 0)
        audio = ambienza.applica(audio, sr, imp["ambienza_quantita"], imp.get("ambienza_tipo", "stanza"))
        info["ambienza"] = True
    return audio, info


def elabora(audio, sr, profilo_rif, profilo_file, imp, avanzamento=None):
    """Restituisce (audio elaborato, info). avanzamento: un oggetto Avanzamento (facoltativo)."""
    av = avanzamento or (lambda fase, f: None)
    audio, info = _timbro(audio, sr, profilo_rif, profilo_file, imp, profilo_file.get("lufs"),
                          avanzamento=av)
    av("volume", 0)
    # dopo stereo e calore il volume si rimisura (None), tranne se non sono stati usati
    cambiato = (info["stereo"] or info["calore"] or info["restauro"] or info["ambienza"]
                or info["deesser"] or info["bilancia"])
    lufs_ora = profilo_file.get("lufs") if not cambiato else None
    if not imp.get("limiter", True):
        audio, vol = loudness.applica_senza_limiter(audio, sr, lufs_obiettivo(imp, profilo_rif),
                                                    imp["tetto_db"], lufs_attuale=lufs_ora,
                                                    uscita_float=imp.get("uscita_float", False))
    else:
        audio, vol = loudness.applica(audio, sr, lufs_obiettivo(imp, profilo_rif), imp["tetto_db"],
                                      lufs_attuale=lufs_ora,
                                      non_schiacciare=imp.get("non_schiacciare", True),
                                      avanzamento=lambda f: av("volume", f))
    av("volume", 1)
    info.update(vol)
    return audio, info


DURATA_ANTEPRIMA = 30.0  # secondi


def estratto(audio, sr, inizio_s, durata_s=DURATA_ANTEPRIMA):
    n = len(audio)
    lun = min(n, int(durata_s * sr))
    a = int(max(0.0, inizio_s) * sr)
    a = max(0, min(a, n - lun))
    return audio[a:a + lun], a / sr


def inizio_piu_forte(audio, sr, durata_s=DURATA_ANTEPRIMA):
    """Secondo d'inizio dei `durata_s` secondi più forti del brano (di solito il drop)."""
    import numpy as np
    a = np.asarray(audio, dtype=np.float32)
    if a.ndim == 1:
        a = a[:, None]
    n = len(a)
    lun = int(durata_s * sr)
    if n <= lun:
        return 0.0
    blocco = max(1, int(0.1 * sr))
    nb = n // blocco
    potenza = np.mean(a[:nb * blocco].astype(np.float64) ** 2, axis=1)
    potenza = potenza.reshape(nb, blocco).mean(axis=1)
    k = max(1, lun // blocco)
    if nb <= k:
        return 0.0
    somme = np.convolve(potenza, np.ones(k), mode="valid")
    return float(int(np.argmax(somme)) * blocco / sr)


def elabora_anteprima(pezzo, sr, profilo_rif, profilo_file, imp):
    """Come `elabora`, ma su un estratto: il guadagno del volume è quello che
    avrebbe il brano intero, così l'ascolto corrisponde al file salvato."""
    import numpy as np
    if len(pezzo) < int(0.5 * sr):
        return np.asarray(pezzo, dtype=np.float32).copy(), {}
    lufs_pezzo = loudness.misura_lufs(pezzo, sr)
    pezzo, info = _timbro(pezzo, sr, profilo_rif, profilo_file, imp, lufs_pezzo, tieni_rumore=True)
    restauro = {k: info[k] for k in ("clic", "rumore", "sibilanti") if k in info}
    lufs_brano = profilo_file.get("lufs")
    cambiato = (info["stereo"] or info["calore"] or info["restauro"] or info["ambienza"]
                or info["deesser"] or info["bilancia"])
    if cambiato and lufs_pezzo is not None and lufs_brano is not None:
        # restauro, stereo e calore cambiano un po' il volume: si stima sul pezzo di quanto
        dopo = loudness.misura_lufs(pezzo, sr)
        if dopo is not None:
            lufs_brano = lufs_brano + (dopo - lufs_pezzo)
    if not imp.get("limiter", True):
        # in ascolto non si può superare 0 dB: come un file non float
        out, vol = loudness.applica_senza_limiter(pezzo, sr, lufs_obiettivo(imp, profilo_rif),
                                                  imp["tetto_db"], lufs_attuale=lufs_brano,
                                                  uscita_float=False)
    else:
        out, vol = loudness.applica(pezzo, sr, lufs_obiettivo(imp, profilo_rif), imp["tetto_db"],
                                    lufs_attuale=lufs_brano, correggi=False,
                                    non_schiacciare=imp.get("non_schiacciare", True))
    vol.update(restauro)
    return out, vol
