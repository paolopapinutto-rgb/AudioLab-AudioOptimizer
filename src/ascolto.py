"""Ascolto A/B: riproduce in loop un estratto, originale (A) o risultato (B).

Il passaggio tra A e B avviene senza interrompere la riproduzione, con una
breve dissolvenza per evitare click. Usa sounddevice (PortAudio).
"""

import threading

import numpy as np

DISSOLVENZA = 512  # campioni


class ErroreAscolto(Exception):
    pass


def _stereo(a):
    a = np.asarray(a, dtype=np.float32)
    if a.ndim == 1:
        a = a[:, None]
    if a.shape[1] == 1:
        a = np.repeat(a, 2, axis=1)
    return np.ascontiguousarray(a[:, :2])


class Lettore:
    def __init__(self):
        self._lock = threading.Lock()
        self._stream = None
        self._sr = None
        self._buf = {"A": None, "B": None, "C": None}   # C = rumore tolto dal restauro
        self._gain = {"A": 1.0, "B": 1.0, "C": 1.0}
        self.scelta = "B"
        self._prima = None      # sorgente da cui si sta sfumando
        self._sfuma = 0
        self.pos = 0
        self.in_riproduzione = False

    # --- dati ---
    def carica(self, sr, a=None, b=None, c=None):
        """Imposta gli estratti (None = lascia com'è). A, B e C devono avere la stessa lunghezza."""
        with self._lock:
            if sr != self._sr:
                self._chiudi_stream()
                self._sr = sr
            if a is not None:
                self._buf["A"] = _stereo(a)
            if b is not None:
                self._buf["B"] = _stereo(b)
            if c is not None:
                self._buf["C"] = _stereo(c)
            n = self.lunghezza()
            if n and self.pos >= n:
                self.pos = 0

    def svuota(self, quale=None):
        with self._lock:
            for k in ([quale] if quale else ["A", "B", "C"]):
                self._buf[k] = None

    def pronto(self, quale):
        return self._buf.get(quale) is not None

    def lunghezza(self):
        lun = [len(b) for b in self._buf.values() if b is not None]
        return min(lun) if lun else 0

    def imposta_guadagni(self, a=1.0, b=1.0, c=None):
        with self._lock:
            self._gain = {"A": float(a), "B": float(b), "C": float(a if c is None else c)}

    def scegli(self, quale):
        with self._lock:
            if quale != self.scelta:
                self._prima = self.scelta
                self._sfuma = DISSOLVENZA
                self.scelta = quale

    def secondi(self):
        return self.pos / self._sr if self._sr else 0.0

    def durata(self):
        return self.lunghezza() / self._sr if self._sr else 0.0

    # --- riproduzione ---
    def _blocco(self, quale, i, frames):
        buf = self._buf.get(quale)
        if buf is None:
            return np.zeros((frames, 2), np.float32)
        n = len(buf)
        idx = (i + np.arange(frames)) % n
        return buf[idx] * self._gain[quale]

    def riempi(self, outdata, frames):
        """Riempie `outdata` (frames x 2): usato dal callback e dalle prove."""
        with self._lock:
            n = self.lunghezza()
            quale = self.scelta
            if self._buf.get(quale) is None:  # non ancora pronto: si sente l'altro
                quale = "A" if quale == "B" else "B"
            if not self.in_riproduzione or n == 0 or self._buf.get(quale) is None:
                outdata.fill(0)
                return
            out = self._blocco(quale, self.pos, frames)
            if self._sfuma > 0 and self._prima is not None:
                k = min(self._sfuma, frames)
                vecchio = self._blocco(self._prima, self.pos, k)
                t = (DISSOLVENZA - self._sfuma + np.arange(k)) / DISSOLVENZA
                t = t[:, None].astype(np.float32)
                out[:k] = vecchio * (1 - t) + out[:k] * t
                self._sfuma -= k
            outdata[:] = out
            self.pos = (self.pos + frames) % n

    def _callback(self, outdata, frames, _tempo, _stato):
        self.riempi(outdata, frames)

    def _chiudi_stream(self):
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def avvia(self):
        if self.lunghezza() == 0:
            return
        if self._stream is None:
            try:
                import sounddevice as sd
                self._stream = sd.OutputStream(samplerate=self._sr, channels=2, dtype="float32",
                                               callback=self._callback, blocksize=1024)
                self._stream.start()
            except Exception as e:
                self._stream = None
                raise ErroreAscolto("Impossibile avviare l'audio:\n%s" % e)
        self.in_riproduzione = True

    def pausa(self):
        self.in_riproduzione = False

    def ferma(self):
        self.in_riproduzione = False
        self.pos = 0

    def chiudi(self):
        self.in_riproduzione = False
        with self._lock:
            self._chiudi_stream()
