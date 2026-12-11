"""Grafico della curva di frequenza (Mid e Side), disegnato con QPainter."""

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

F_MIN, F_MAX = 20.0, 20000.0
GRIGLIA_F = [(50, "50"), (100, "100"), (200, "200"), (500, "500"), (1000, "1k"),
             (2000, "2k"), (5000, "5k"), (10000, "10k")]
COLORE_MID = QColor("#2f7fd8")
COLORE_SIDE = QColor("#e07b39")


class GraficoCurva(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(220)
        self.frequenze = []
        self.curve = []  # [(nome, colore, valori_db)]

    def imposta(self, frequenze, mid_db, side_db):
        """Le curve vengono riportate a 0 dB = media del Mid tra 100 Hz e 10 kHz."""
        rif = [v for f, v in zip(frequenze, mid_db) if 100 <= f <= 10000]
        zero = sum(rif) / len(rif) if rif else 0.0
        self.frequenze = list(frequenze)
        self.curve = [
            ("Mid (centro)", COLORE_MID, [v - zero for v in mid_db]),
            ("Side (lati)", COLORE_SIDE, [v - zero for v in side_db]),
        ]
        self.update()

    def svuota(self):
        self.frequenze, self.curve = [], []
        self.update()

    def _x(self, f, r):
        t = (math.log10(f) - math.log10(F_MIN)) / (math.log10(F_MAX) - math.log10(F_MIN))
        return r.left() + t * r.width()

    def paintEvent(self, _evento):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = self.palette()
        testo = pal.color(pal.ColorRole.Text)
        griglia = QColor(testo)
        griglia.setAlpha(40)
        p.fillRect(self.rect(), pal.color(pal.ColorRole.Base))

        r = QRectF(self.rect()).adjusted(44, 10, -10, -24)

        if not self.curve:
            p.setPen(testo)
            p.drawText(self.rect(), Qt.AlignCenter, "Analizza un brano o apri un profilo")
            return

        tutti = [v for _, _, vals in self.curve for v in vals]
        alto = math.ceil(max(tutti) / 6.0) * 6.0
        basso = max(math.floor(min(tutti) / 6.0) * 6.0, alto - 60.0)
        if alto - basso < 24:
            basso = alto - 24

        def y(v):
            v = min(max(v, basso), alto)
            return r.bottom() - (v - basso) / (alto - basso) * r.height()

        # griglia orizzontale (dB)
        p.setPen(QPen(griglia, 1))
        passo = 6 if alto - basso <= 36 else 12
        v = basso
        while v <= alto + 0.01:
            p.setPen(QPen(griglia, 1))
            p.drawLine(QPointF(r.left(), y(v)), QPointF(r.right(), y(v)))
            p.setPen(testo)
            p.drawText(QRectF(0, y(v) - 8, 40, 16), Qt.AlignRight | Qt.AlignVCenter,
                       "%+d" % v if v else "0")
            v += passo

        # griglia verticale (Hz)
        for f, etichetta in GRIGLIA_F:
            x = self._x(f, r)
            p.setPen(QPen(griglia, 1))
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.setPen(testo)
            p.drawText(QRectF(x - 20, r.bottom() + 4, 40, 16), Qt.AlignCenter, etichetta)
        p.setPen(testo)
        p.drawText(QRectF(r.right() - 40, r.bottom() + 4, 40, 16), Qt.AlignRight, "Hz")

        # curve
        for nome, colore, vals in self.curve:
            path = QPainterPath()
            for i, (f, v) in enumerate(zip(self.frequenze, vals)):
                pt = QPointF(self._x(f, r), y(v))
                if i == 0:
                    path.moveTo(pt)
                else:
                    path.lineTo(pt)
            p.setPen(QPen(colore, 2))
            p.drawPath(path)

        # legenda
        lx = r.left() + 8
        for nome, colore, _ in self.curve:
            p.setPen(QPen(colore, 3))
            p.drawLine(QPointF(lx, r.top() + 10), QPointF(lx + 18, r.top() + 10))
            p.setPen(testo)
            p.drawText(QPointF(lx + 24, r.top() + 14), nome)
            lx += 24 + p.fontMetrics().horizontalAdvance(nome) + 18
        p.end()
