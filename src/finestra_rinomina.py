"""Finestra «Togli _ottimizzato dai nomi»: anteprima, rinomina, annulla."""

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLineEdit,
                               QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

import rinomina
from finestra_info import _label


class FinestraRinomina(QDialog):
    def __init__(self, parent, cartella=""):
        super().__init__(parent)
        self.setWindowTitle("AudioOptimizer · Togli il suffisso dai nomi")
        self.setMinimumSize(760, 480)
        self.cartella = cartella if cartella and os.path.isdir(cartella) else ""
        self.lista = []
        self.fatti = []

        self.btn_cartella = QPushButton("Scegli la cartella…")
        self.btn_cartella.setObjectName("primario")
        self.lbl_cartella = _label(self.cartella or "Nessuna cartella", "nomefile")
        self.edit_testo = QLineEdit(rinomina.TESTO)
        self.edit_testo.setToolTip("Il testo da togliere dal nome dei file (l'estensione non si tocca)")
        self.edit_testo.setMaximumWidth(200)
        self.chk_sotto = QCheckBox("Anche nelle sottocartelle")
        r1 = QHBoxLayout()
        r1.addWidget(self.btn_cartella)
        r1.addSpacing(8)
        r1.addWidget(self.lbl_cartella, 1)
        r2 = QHBoxLayout()
        r2.addWidget(_label("TESTO DA TOGLIERE", "etichetta", False))
        r2.addWidget(self.edit_testo)
        r2.addSpacing(12)
        r2.addWidget(self.chk_sotto)
        r2.addStretch(1)

        self.tab = QTableWidget(0, 3)
        self.tab.setHorizontalHeaderLabels(["Nome attuale", "Nome nuovo", ""])
        self.tab.verticalHeader().setVisible(False)
        self.tab.setShowGrid(False)
        self.tab.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tab.setSelectionMode(QTableWidget.NoSelection)
        h = self.tab.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.lbl_riassunto = _label("", "etichetta")

        self.btn_rinomina = QPushButton("Rinomina")
        self.btn_rinomina.setObjectName("primario")
        self.btn_annulla = QPushButton("Annulla l'ultima rinomina")
        self.btn_annulla.setEnabled(False)
        btn_chiudi = QPushButton("Chiudi")
        r3 = QHBoxLayout()
        r3.addWidget(self.btn_annulla)
        r3.addStretch(1)
        r3.addWidget(btn_chiudi)
        r3.addWidget(self.btn_rinomina)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addLayout(r1)
        lay.addLayout(r2)
        lay.addWidget(self.tab, 1)
        lay.addWidget(self.lbl_riassunto)
        lay.addLayout(r3)

        self.btn_cartella.clicked.connect(self.scegli_cartella)
        self.edit_testo.textChanged.connect(lambda _t: self.cerca())
        self.chk_sotto.toggled.connect(lambda _c: self.cerca())
        self.btn_rinomina.clicked.connect(self.rinomina)
        self.btn_annulla.clicked.connect(self.annulla)
        btn_chiudi.clicked.connect(self.close)
        self.cerca()

    def scegli_cartella(self):
        c = QFileDialog.getExistingDirectory(self, "Cartella con i file da rinominare", self.cartella)
        if c:
            self.cartella = c
            self.lbl_cartella.setText(c)
            self.cerca()

    def cerca(self):
        self.lista = rinomina.proposte(self.cartella, self.edit_testo.text(), self.chk_sotto.isChecked()) \
            if self.cartella else []
        self.tab.setRowCount(len(self.lista))
        base = self.cartella
        for r, (vecchio, nuovo, stato) in enumerate(self.lista):
            celle = [os.path.relpath(vecchio, base), os.path.basename(nuovo),
                     "" if stato == "ok" else "già esiste: lo salto"]
            for k, t in enumerate(celle):
                it = QTableWidgetItem(t)
                if stato != "ok":
                    it.setForeground(Qt.gray)
                self.tab.setItem(r, k, it)
        ok = sum(1 for *_, st in self.lista if st == "ok")
        saltati = len(self.lista) - ok
        if not self.cartella:
            testo = "Scegli la cartella con i file da rinominare."
        elif not self.lista:
            testo = "Nessun file con «%s» nel nome." % self.edit_testo.text()
        else:
            testo = "%d file da rinominare" % ok
            if saltati:
                testo += ", %d saltati perché il nome nuovo è già preso" % saltati
            testo += ". Cambia solo il nome, non il contenuto."
        self.lbl_riassunto.setText(testo)
        self.btn_rinomina.setText("Rinomina %d file" % ok if ok else "Rinomina")
        self.btn_rinomina.setEnabled(ok > 0)

    def rinomina(self):
        self.fatti, errori = rinomina.esegui(self.lista)
        self.btn_annulla.setEnabled(bool(self.fatti))
        self.cerca()
        msg = "%d file rinominati." % len(self.fatti)
        if errori:
            msg += "\n\n%d non riusciti:\n" % len(errori) + "\n".join(
                "%s: %s" % (os.path.basename(v), e) for v, e in errori[:10])
        QMessageBox.information(self, "AudioOptimizer", msg)

    def annulla(self):
        n = rinomina.annulla(self.fatti)
        self.fatti = []
        self.btn_annulla.setEnabled(False)
        self.cerca()
        QMessageBox.information(self, "AudioOptimizer", "%d file riportati al nome di prima." % n)
