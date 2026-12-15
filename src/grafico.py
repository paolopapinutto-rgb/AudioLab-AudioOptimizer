"""Grafici disegnati con QPainter: curve di frequenza, correzione EQ, barre stereo."""

import math

import numpy as np

from PySide6.QtCore import QPointF, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

import tema

F_MIN, F_MAX = 20.0, 20000.0
GRIGLIA_F = [(50, "50"), (100, "100"), (200, "200"), (500, "500"), (1000, "1k"),
             (2000, "2k"), (5000, "5k"), (10000, "10k")]


def _testo_f(f):
    return "%.1f kHz" % (f / 1000) if f >= 1000 else "%d Hz" % round(f)


def _font(widget, px=11, grassetto=False):
    f = QFont(widget.font())
    f.setPixelSize(px)
    f.setBold(grassetto)
    return f


def _interp(xs, ys, x):
    if not xs:
        return None
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    lo, hi = 0, len(xs) - 1
    while hi - lo > 1:
        m = (lo + hi) // 2
        if xs[m] <= x:
            lo = m
        else:
            hi = m
    t = (math.log(x) - math.log(xs[lo])) / (math.log(xs[hi]) - math.log(xs[lo]))
    return ys[lo] + t * (ys[hi] - ys[lo])


class _Base(QWidget):
    MARGINI = (46, 12, 14, 26)  # sinistra, sopra, destra, sotto
    ALTEZZA_LEGENDA = 6

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.frequenze = []
        self.mouse_x = None

    def _area(self):
        s, a, d, b = self.MARGINI
        return QRectF(self.rect()).adjusted(s, a, -d, -b)

    def _x(self, f, r):
        t = (math.log10(f) - math.log10(F_MIN)) / (math.log10(F_MAX) - math.log10(F_MIN))
        return r.left() + t * r.width()

    def _f(self, x, r):
        t = (x - r.left()) / max(1.0, r.width())
        return 10 ** (math.log10(F_MIN) + t * (math.log10(F_MAX) - math.log10(F_MIN)))

    def mouseMoveEvent(self, e):
        self.mouse_x = e.position().x()
        self.update()

    def leaveEvent(self, _e):
        self.mouse_x = None
        self.update()

    def _sfondo(self, p, r):
        c = tema.colori()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["grafico"]))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)

    def _griglia_f(self, p, r):
        c = tema.colori()
        for f, etichetta in GRIGLIA_F:
            x = self._x(f, r)
            p.setPen(QPen(QColor(c["griglia"]), 1))
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.setPen(QColor(c["testo2"]))
            p.drawText(QRectF(x - 20, r.bottom() + 5, 40, 16), Qt.AlignCenter, etichetta)

    def _griglia_db(self, p, r, basso, alto, passo, y):
        c = tema.colori()
        v = basso
        while v <= alto + 0.01:
            p.setPen(QPen(QColor(c["griglia"]), 1.4 if abs(v) < 0.01 else 1))
            p.drawLine(QPointF(r.left(), y(v)), QPointF(r.right(), y(v)))
            p.setPen(QColor(c["testo2"]))
            p.drawText(QRectF(0, y(v) - 8, self.MARGINI[0] - 8, 16),
                       Qt.AlignRight | Qt.AlignVCenter, "%+d" % v if v else "0")
            v += passo

    def _riquadro_info(self, p, r, righe):
        """Riquadro con i valori sotto il mouse: righe = [(colore o None, testo)]."""
        c = tema.colori()
        fm = p.fontMetrics()
        larg = max(fm.horizontalAdvance(t) for _, t in righe) + 30
        alt = len(righe) * (fm.height() + 2) + 10
        x = self.mouse_x + 14
        if x + larg > r.right():
            x = self.mouse_x - 14 - larg
        box = QRectF(x, r.top() + self.ALTEZZA_LEGENDA, larg, alt)
        p.setPen(QPen(QColor(c["bordo"]), 1))
        p.setBrush(QColor(c["pannello"]))
        p.drawRoundedRect(box, 6, 6)
        yy = box.top() + 5
        for col, testo in righe:
            if col is not None:
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawEllipse(QPointF(box.left() + 11, yy + fm.height() / 2), 4, 4)
            p.setPen(QColor(c["testo"]))
            p.drawText(QPointF(box.left() + 20, yy + fm.ascent()), testo)
            yy += fm.height() + 2


class GraficoCurve(_Base):
    """Curve di frequenza in dB relativi."""

    MARGINI = (46, 30, 14, 26)  # sopra: spazio per la legenda
    ALTEZZA_LEGENDA = 4

    def __init__(self, parent=None, messaggio_vuoto=""):
        super().__init__(parent)
        self.setMinimumHeight(150)
        self.curve = []  # dict(nome, colore, valori, spessore, tratteggio)
        self.messaggio_vuoto = messaggio_vuoto

    def imposta(self, frequenze, curve):
        self.frequenze = list(frequenze)
        self.curve = curve
        self.update()

    def svuota(self):
        self.frequenze, self.curve = [], []
        self.update()

    def paintEvent(self, _e):
        c = tema.colori()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(_font(self))
        r = self._area()
        self._sfondo(p, r)
        if not self.curve:
            p.setPen(QColor(c["testo2"]))
            p.drawText(self.rect(), Qt.AlignCenter, self.messaggio_vuoto)
            return

        tutti = [v for cu in self.curve for v in cu["valori"]]
        alto = math.ceil((max(tutti) + 1) / 6.0) * 6.0
        basso = max(math.floor((min(tutti) - 1) / 6.0) * 6.0, alto - 60.0)
        if alto - basso < 24:
            basso = alto - 24
        passo = 6 if alto - basso <= 36 else 12

        def y(v):
            v = min(max(v, basso), alto)
            return r.bottom() - (v - basso) / (alto - basso) * r.height()

        self._griglia_db(p, r, basso, alto, passo, y)
        self._griglia_f(p, r)

        for cu in self.curve:
            path = QPainterPath()
            for i, (f, v) in enumerate(zip(self.frequenze, cu["valori"])):
                pt = QPointF(self._x(f, r), y(v))
                path.moveTo(pt) if i == 0 else path.lineTo(pt)
            penna = QPen(QColor(cu["colore"]), cu.get("spessore", 2.2))
            penna.setCapStyle(Qt.RoundCap)
            penna.setJoinStyle(Qt.RoundJoin)
            if cu.get("tratteggio"):
                penna.setStyle(Qt.DashLine)
            p.setPen(penna)
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)

        # legenda
        p.setFont(_font(self, 12))
        lx = r.left() + 10
        for cu in self.curve:
            p.setPen(QPen(QColor(cu["colore"]), 3, Qt.DashLine if cu.get("tratteggio") else Qt.SolidLine))
            p.drawLine(QPointF(lx, r.top() - 14), QPointF(lx + 16, r.top() - 14))
            p.setPen(QColor(c["testo"]))
            p.drawText(QPointF(lx + 22, r.top() - 10), cu["nome"])
            lx += 22 + p.fontMetrics().horizontalAdvance(cu["nome"]) + 18

        if self.mouse_x is not None and r.left() <= self.mouse_x <= r.right():
            f = self._f(self.mouse_x, r)
            p.setPen(QPen(QColor(c["testo2"]), 1, Qt.DotLine))
            p.drawLine(QPointF(self.mouse_x, r.top()), QPointF(self.mouse_x, r.bottom()))
            righe = [(None, _testo_f(f))]
            for cu in self.curve:
                v = _interp(self.frequenze, cu["valori"], f)
                righe.append((QColor(cu["colore"]), "%s  %+.1f dB" % (cu["nome"], v)))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(cu["colore"]))
                p.drawEllipse(QPointF(self.mouse_x, y(v)), 3.5, 3.5)
            p.setFont(_font(self, 12))
            self._riquadro_info(p, r, righe)
        p.end()


class GraficoCorrezione(_Base):
    """Curva di correzione EQ: verde dove alza, rossa dove abbassa."""

    MARGINI = (46, 8, 14, 22)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(90)
        self.valori = []

    def imposta(self, frequenze, valori):
        self.frequenze, self.valori = list(frequenze), list(valori)
        self.update()

    def svuota(self):
        self.frequenze, self.valori = [], []
        self.update()

    def paintEvent(self, _e):
        c = tema.colori()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(_font(self))
        r = self._area()
        self._sfondo(p, r)
        m = max([abs(v) for v in self.valori] + [3.0])
        lim = 6.0 if m <= 6 else 12.0

        def y(v):
            v = min(max(v, -lim), lim)
            return r.center().y() - v / lim * (r.height() / 2)

        self._griglia_db(p, r, -lim, lim, lim / 2, y)
        self._griglia_f(p, r)
        if not self.valori:
            p.setPen(QColor(c["testo2"]))
            p.drawText(r, Qt.AlignCenter, "Correzione EQ")
            return

        pts = [QPointF(self._x(f, r), y(v)) for f, v in zip(self.frequenze, self.valori)]
        zero = y(0)
        for segno, nome in ((1, "verde"), (-1, "rosso")):
            path = QPainterPath()
            path.moveTo(QPointF(pts[0].x(), zero))
            for pt in pts:
                yy = min(pt.y(), zero) if segno > 0 else max(pt.y(), zero)
                path.lineTo(QPointF(pt.x(), yy))
            path.lineTo(QPointF(pts[-1].x(), zero))
            path.closeSubpath()
            col = QColor(c[nome])
            grad = QLinearGradient(0, r.top() if segno > 0 else r.bottom(), 0, zero)
            a, b = QColor(col), QColor(col)
            a.setAlpha(150)
            b.setAlpha(30)
            grad.setColorAt(0, a)
            grad.setColorAt(1, b)
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawPath(path)

        linea = QPainterPath()
        for i, pt in enumerate(pts):
            linea.moveTo(pt) if i == 0 else linea.lineTo(pt)
        p.setPen(QPen(QColor(c["testo"]), 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawPath(linea)

        if self.mouse_x is not None and r.left() <= self.mouse_x <= r.right():
            f = self._f(self.mouse_x, r)
            v = _interp(self.frequenze, self.valori, f)
            p.setPen(QPen(QColor(c["testo2"]), 1, Qt.DotLine))
            p.drawLine(QPointF(self.mouse_x, r.top()), QPointF(self.mouse_x, r.bottom()))
            col = QColor(c["verde"] if v >= 0 else c["rosso"])
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawEllipse(QPointF(self.mouse_x, y(v)), 3.5, 3.5)
            p.setFont(_font(self, 12))
            self._riquadro_info(p, r, [(col, "%s  %+.1f dB" % (_testo_f(f), v))])
        p.end()


class BarreStereo(QWidget):
    """Larghezza stereo per banda, come barre orizzontali."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.bande = []  # [(etichetta, larghezza 0..)]
        self.setMinimumHeight(8 * 22 + 8)

    def imposta(self, bande):
        self.bande = bande
        self.update()

    def paintEvent(self, _e):
        c = tema.colori()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(_font(self, 12))
        if not self.bande:
            p.setPen(QColor(c["testo2"]))
            p.drawText(self.rect(), Qt.AlignCenter, "-")
            return
        alt = min(22.0, (self.height() - 4) / len(self.bande))
        lab = 92
        num = 46
        larg = self.width() - lab - num - 8
        for i, (etichetta, v) in enumerate(self.bande):
            yy = 2 + i * alt
            p.setPen(QColor(c["testo2"]))
            p.drawText(QRectF(0, yy, lab - 8, alt), Qt.AlignRight | Qt.AlignVCenter, etichetta)
            barra = QRectF(lab, yy + alt / 2 - 4, larg, 8)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c["pannello2"]))
            p.drawRoundedRect(barra, 4, 4)
            piena = QRectF(barra)
            piena.setWidth(max(0.0, min(1.0, v / 1.2)) * larg)
            if piena.width() > 1:
                p.setBrush(QColor(c["accento"]))
                p.drawRoundedRect(piena, 4, 4)
            p.setPen(QColor(c["testo"]))
            p.drawText(QRectF(lab + larg + 6, yy, num, alt), Qt.AlignLeft | Qt.AlignVCenter,
                       "%d%%" % round(v * 100))
        p.end()


class BarreConfronto(QWidget):
    """Larghezza stereo per banda: originale (grigio), risultato (azzurro), riferimento (tacca)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.righe = []  # [(etichetta, originale, risultato, riferimento o None)]
        self.setMinimumHeight(8 * 17 + 22)

    def imposta(self, righe):
        self.righe = righe
        self.update()

    def paintEvent(self, _e):
        c = tema.colori()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(_font(self, 11))
        if not self.isEnabled():
            p.setOpacity(0.4)
        if not self.righe:
            p.setPen(QColor(c["testo2"]))
            p.drawText(self.rect(), Qt.AlignCenter, "Apri un file per vedere la larghezza")
            return
        legenda = 18
        alt = min(17.0, (self.height() - legenda) / len(self.righe))
        lab, num = 70, 40
        larg = self.width() - lab - num - 6
        scala = lambda v: max(0.0, min(1.0, v / 1.2)) * larg
        for i, (etichetta, orig, ris, rif) in enumerate(self.righe):
            yy = i * alt
            p.setPen(QColor(c["testo2"]))
            p.drawText(QRectF(0, yy, lab - 6, alt), Qt.AlignRight | Qt.AlignVCenter, etichetta)
            fondo = QRectF(lab, yy + alt / 2 - 4, larg, 8)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c["pannello2"]))
            p.drawRoundedRect(fondo, 4, 4)
            p.setBrush(QColor(c["grigio_curva"]))
            p.drawRoundedRect(QRectF(lab, yy + alt / 2 - 1.5, scala(orig), 3), 1.5, 1.5)
            if scala(ris) > 1:
                col = QColor(c["accento"])
                col.setAlpha(210)
                p.setBrush(col)
                p.drawRoundedRect(QRectF(lab, yy + alt / 2 - 4, scala(ris), 8), 4, 4)
            if rif is not None:
                x = lab + scala(rif)
                p.setPen(QPen(QColor(c["arancio"]), 2.5))
                p.drawLine(QPointF(x, yy + alt / 2 - 6), QPointF(x, yy + alt / 2 + 6))
            p.setPen(QColor(c["testo"]))
            p.drawText(QRectF(lab + larg + 4, yy, num, alt), Qt.AlignLeft | Qt.AlignVCenter,
                       "%d%%" % round(ris * 100))
        # legenda
        y0 = len(self.righe) * alt + 4
        x = lab
        for nome, chiave, forma in (("Originale", "grigio_curva", "linea"), ("Risultato", "accento", "barra"),
                                    ("Riferimento", "arancio", "tacca")):
            col = QColor(c[chiave])
            if forma == "tacca":
                p.setPen(QPen(col, 2.5))
                p.drawLine(QPointF(x + 5, y0 + 2), QPointF(x + 5, y0 + 12))
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                h = 3 if forma == "linea" else 8
                p.drawRoundedRect(QRectF(x, y0 + 7 - h / 2, 12, h), 1.5, 1.5)
            p.setPen(QColor(c["testo2"]))
            p.drawText(QPointF(x + 16, y0 + 11), nome)
            x += 16 + p.fontMetrics().horizontalAdvance(nome) + 14
        p.end()


class Interruttore(QWidget):
    """Interruttore a scorrimento (acceso = accento azzurro), con animazione."""

    cambiato = Signal(bool)

    def __init__(self, acceso=True, parent=None):
        super().__init__(parent)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._acceso = bool(acceso)
        self._pos = 1.0 if acceso else 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(140)
        self._anim.valueChanged.connect(self._muovi)

    def _muovi(self, v):
        self._pos = float(v)
        self.update()

    def isChecked(self):
        return self._acceso

    def setChecked(self, acceso, anima=False):
        acceso = bool(acceso)
        if acceso == self._acceso:
            return
        self._acceso = acceso
        if anima:
            self._anim.stop()
            self._anim.setStartValue(self._pos)
            self._anim.setEndValue(1.0 if acceso else 0.0)
            self._anim.start()
        else:
            self._pos = 1.0 if acceso else 0.0
            self.update()
        self.cambiato.emit(acceso)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.setChecked(not self._acceso, anima=True)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.setChecked(not self._acceso, anima=True)
        else:
            super().keyPressEvent(e)

    def paintEvent(self, _e):
        c = tema.colori()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        spento, acceso = QColor(c["bordo"]), QColor(c["accento"])
        t = self._pos
        col = QColor(int(spento.red() + (acceso.red() - spento.red()) * t),
                     int(spento.green() + (acceso.green() - spento.green()) * t),
                     int(spento.blue() + (acceso.blue() - spento.blue()) * t))
        if not self.isEnabled():
            col.setAlpha(110)
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 4
        x = r.left() + 2 + t * (r.width() - d - 4)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(x, r.top() + 2, d, d))
        if self.hasFocus():
            p.setPen(QPen(QColor(c["accento"]), 1.2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(-0.5, -0.5, 0.5, 0.5), r.height() / 2, r.height() / 2)
        p.end()


class FormaOnda(QWidget):
    """Forma d'onda di una facciata intera, con inizio, fine e tagli tra i brani.

    Clic: sceglie un punto (cursore) o un taglio. Trascinando si sposta il taglio
    (o l'inizio e la fine). Rotella: niente zoom, la facciata si vede sempre intera.
    """

    cambiato = Signal()          # tagli, inizio o fine spostati
    selezione = Signal(int)      # indice del taglio scelto (-1 nessuno)
    cursore_mosso = Signal(int)  # punto scelto, in campioni

    MARGINI = (12, 22, 12, 22)
    COLONNE = 4000               # risoluzione dell'inviluppo precalcolato
    PRESA = 6                    # pixel di tolleranza per prendere un taglio

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumHeight(150)
        self.n = 0
        self.sr = 44100
        self.picchi = None       # (COLONNE, 2): minimo e massimo
        self.inizio = 0
        self.fine = 0
        self.tagli = []
        self.scelto = -1         # indice in self.tagli
        self.cursore = None
        self._trascina = None    # ("taglio", i) / ("inizio",) / ("fine",)
        self._sopra = None

    # --- dati ---
    def imposta_audio(self, audio, sr):
        x = np.asarray(audio, dtype=np.float32)
        if x.ndim == 2:
            x = x.mean(axis=1)
        self.n = len(x)
        self.sr = sr
        k = max(1, self.n // self.COLONNE)
        m = (self.n // k) * k
        blocchi = x[:m].reshape(-1, k) if m else np.zeros((1, 1), np.float32)
        self.picchi = np.stack([blocchi.min(axis=1), blocchi.max(axis=1)], axis=1)
        self.inizio, self.fine, self.tagli, self.scelto, self.cursore = 0, self.n, [], -1, None
        self.update()

    def imposta_tagli(self, inizio, fine, tagli):
        self.inizio, self.fine = int(inizio), int(fine)
        self.tagli = sorted(int(t) for t in tagli)
        self.scelto = -1
        self.update()
        self.selezione.emit(-1)

    # --- coordinate ---
    def _area(self):
        s, a, d, b = self.MARGINI
        return QRectF(self.rect()).adjusted(s, a, -d, -b)

    def _x(self, campione, r):
        return r.left() + (campione / max(1, self.n)) * r.width()

    def _campione(self, x, r):
        t = (x - r.left()) / max(1.0, r.width())
        return int(min(max(t, 0.0), 1.0) * self.n)

    def _vicino(self, x):
        """Che cosa c'è sotto il mouse: ("taglio", i), ("inizio",), ("fine",) o None."""
        r = self._area()
        migliore, dist = None, self.PRESA + 1
        for i, t in enumerate(self.tagli):
            d = abs(self._x(t, r) - x)
            if d < dist:
                migliore, dist = ("taglio", i), d
        for nome, v in (("inizio", self.inizio), ("fine", self.fine)):
            d = abs(self._x(v, r) - x)
            if d < dist:
                migliore, dist = (nome,), d
        return migliore

    # --- mouse ---
    def mousePressEvent(self, e):
        if self.n == 0 or e.button() != Qt.LeftButton:
            return
        x = e.position().x()
        v = self._vicino(x)
        if v is not None:
            self._trascina = v
            if v[0] == "taglio":
                self.scelto = v[1]
                self.selezione.emit(self.scelto)
        else:
            self.scelto = -1
            self.selezione.emit(-1)
            self.cursore = self._campione(x, self._area())
            self.cursore_mosso.emit(self.cursore)
        self.update()

    def mouseMoveEvent(self, e):
        x = e.position().x()
        if self._trascina is None:
            v = self._vicino(x)
            self.setCursor(Qt.SizeHorCursor if v else Qt.ArrowCursor)
            return
        c = self._campione(x, self._area())
        margine = int(0.5 * self.sr)
        if self._trascina[0] == "taglio":
            i = self._trascina[1]
            sinistra = self.tagli[i - 1] if i > 0 else self.inizio
            destra = self.tagli[i + 1] if i + 1 < len(self.tagli) else self.fine
            self.tagli[i] = int(min(max(c, sinistra + margine), destra - margine))
        elif self._trascina[0] == "inizio":
            limite = self.tagli[0] if self.tagli else self.fine
            self.inizio = int(min(max(c, 0), limite - margine))
        else:
            limite = self.tagli[-1] if self.tagli else self.inizio
            self.fine = int(max(min(c, self.n), limite + margine))
        self.update()

    def mouseReleaseEvent(self, _e):
        if self._trascina is not None:
            self._trascina = None
            self.cambiato.emit()

    # --- disegno ---
    def paintEvent(self, _e):
        c = tema.colori()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["grafico"]))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        r = self._area()
        if self.n == 0 or self.picchi is None:
            p.setPen(QColor(c["testo2"]))
            p.drawText(r, Qt.AlignCenter, "Apri la registrazione di una facciata intera")
            p.end()
            return
        meta = r.center().y()
        alt = r.height() / 2
        # brani: fasce alternate e numero
        punti = [self.inizio] + self.tagli + [self.fine]
        for k in range(len(punti) - 1):
            x0, x1 = self._x(punti[k], r), self._x(punti[k + 1], r)
            if k % 2 == 1:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(c["pannello2"]))
                p.drawRect(QRectF(x0, r.top(), x1 - x0, r.height()))
            p.setPen(QColor(c["testo2"]))
            if x1 - x0 > 18:
                p.drawText(QRectF(x0, 2, x1 - x0, self.MARGINI[1] - 4), Qt.AlignCenter, str(k + 1))
        # forma d'onda
        col = QColor(c["accento"])
        larg = max(1, int(r.width()))
        idx = np.linspace(0, len(self.picchi), larg + 1).astype(int)
        p.setPen(QPen(col, 1))
        for j in range(larg):
            a, b = idx[j], max(idx[j] + 1, idx[j + 1])
            mn = float(self.picchi[a:b, 0].min())
            mx = float(self.picchi[a:b, 1].max())
            x = r.left() + j + 0.5
            p.drawLine(QPointF(x, meta - mx * alt), QPointF(x, meta - mn * alt))
        # fuori dai brani: velato
        velo = QColor(c["grafico"])
        velo.setAlpha(190)
        p.setPen(Qt.NoPen)
        p.setBrush(velo)
        p.drawRect(QRectF(r.left(), r.top(), self._x(self.inizio, r) - r.left(), r.height()))
        xf = self._x(self.fine, r)
        p.drawRect(QRectF(xf, r.top(), r.right() - xf, r.height()))
        # inizio, fine, tagli
        for v in (self.inizio, self.fine):
            p.setPen(QPen(QColor(c["verde"]), 2, Qt.DashLine))
            x = self._x(v, r)
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
        for i, t in enumerate(self.tagli):
            x = self._x(t, r)
            p.setPen(QPen(QColor(c["arancio"]), 3 if i == self.scelto else 1.6))
            p.drawLine(QPointF(x, r.top() - 4), QPointF(x, r.bottom() + 4))
        if self.cursore is not None:
            p.setPen(QPen(QColor(c["testo"]), 1, Qt.DotLine))
            x = self._x(self.cursore, r)
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
        # minuti
        p.setPen(QColor(c["testo2"]))
        durata = self.n / self.sr
        passo = 60 if durata > 240 else 30 if durata > 90 else 10
        s = 0
        while s <= durata:
            x = min(max(self._x(s * self.sr, r), r.left() + 24), r.right() - 24)
            p.drawText(QRectF(x - 24, r.bottom() + 4, 48, 16), Qt.AlignCenter,
                       "%d:%02d" % (s // 60, s % 60))
            s += passo
        p.end()
