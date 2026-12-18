"""Finestra Informazioni (versione, licenza, crediti, guida) e Impostazioni."""

import os

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
    QTabWidget, QVBoxLayout, QWidget,
)

URL_GITHUB = "https://github.com/paolopapinutto-rgb/AudioLab-AudioOptimizer"
NOME_GUIDA = "Guida_AudioOptimizer.pdf"

CREDITI = [
    ("FFmpeg", "lettura e scrittura dei formati audio", "LGPL/GPL", "https://ffmpeg.org"),
    ("Qt / PySide6", "interfaccia", "LGPL", "https://www.qt.io/qt-for-python"),
    ("NumPy", "calcolo", "BSD", "https://numpy.org"),
    ("SciPy", "filtri e analisi", "BSD", "https://scipy.org"),
    ("pyloudnorm", "misura LUFS (ITU-R BS.1770)", "MIT", "https://github.com/csteinmetz1/pyloudnorm"),
    ("sounddevice", "ascolto A/B (PortAudio)", "MIT", "https://python-sounddevice.readthedocs.io"),
]


def percorso_guida():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), NOME_GUIDA)
    return p if os.path.isfile(p) else None


def apri_guida():
    p = percorso_guida()
    if p:
        QDesktopServices.openUrl(QUrl.fromLocalFile(p))
    return p is not None


def _label(testo, nome=None, a_capo=True):
    l = QLabel(testo)
    if nome:
        l.setObjectName(nome)
    l.setWordWrap(a_capo)
    return l


def _separatore():
    f = QFrame()
    f.setObjectName("separatore")
    f.setFixedHeight(1)
    return f


class FinestraInfo(QDialog):
    """Due schede: Informazioni e Impostazioni."""

    tema_cambiato = Signal(str)
    ripristina_predefinite = Signal()

    def __init__(self, parent, versione, base, impostazioni, icona_png=None, scheda=0):
        super().__init__(parent)
        self.setWindowTitle("AudioOptimizer · Informazioni")
        self.setMinimumWidth(560)
        self.imp = impostazioni
        schede = QTabWidget()
        schede.setDocumentMode(True)
        schede.addTab(self._informazioni(versione, base, icona_png), "Informazioni")
        schede.addTab(self._impostazioni(), "Impostazioni")
        schede.setCurrentIndex(scheda)
        chiudi = QPushButton("Chiudi")
        chiudi.setObjectName("primario")
        chiudi.clicked.connect(self.accept)
        basso = QHBoxLayout()
        basso.addStretch(1)
        basso.addWidget(chiudi)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.addWidget(schede, 1)
        lay.addLayout(basso)

    # ------------------------------------------------------------------
    def _informazioni(self, versione, base, icona_png):
        testa = QHBoxLayout()
        if icona_png and os.path.isfile(icona_png):
            img = QLabel()
            img.setPixmap(QPixmap(icona_png).scaled(72, 72, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            testa.addWidget(img)
            testa.addSpacing(12)
        nomi = QVBoxLayout()
        nomi.setSpacing(2)
        nomi.addWidget(_label("AUDIOLAB", "sottotitolo"))
        nomi.addWidget(_label("AudioOptimizer", "titolo"))
        testo_v = "Versione %s" % versione
        if base:
            testo_v += "  ·  base %s" % base
        nomi.addWidget(_label(testo_v, "etichetta"))
        testa.addLayout(nomi, 1)

        descr = _label("Avvicina il suono dei file «piatti» a un brano di riferimento: equalizzazione, "
                       "ampiezza stereo, calore e volume, con un limiter trasparente. Tutto funziona "
                       "sul tuo computer, senza internet.")

        self.btn_guida = QPushButton("Apri la guida (PDF)")
        self.btn_guida.setObjectName("primario")
        self.btn_guida.clicked.connect(apri_guida)
        if not percorso_guida():
            self.btn_guida.setEnabled(False)
            self.btn_guida.setToolTip("La guida arriva con un prossimo aggiornamento")
        btn_github = QPushButton("Pagina su GitHub")
        btn_github.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(URL_GITHUB)))
        pulsanti = QHBoxLayout()
        pulsanti.addWidget(self.btn_guida)
        pulsanti.addWidget(btn_github)
        pulsanti.addStretch(1)

        import tema
        col = tema.colori()["accento"]
        crediti = "<br>".join(
            "<b>%s</b> — %s · %s · <a style='color:%s; text-decoration:none' href='%s'>sito</a>"
            % (n, a, l, col, u) for n, a, l, u in CREDITI)
        lbl_crediti = _label(crediti)
        lbl_crediti.setTextFormat(Qt.RichText)
        lbl_crediti.setOpenExternalLinks(True)
        lbl_crediti.setObjectName("crediti")

        licenza = _label("Licenza GPL-3.0. Puoi usare, studiare, modificare e ridistribuire il programma; "
                         "chi distribuisce versioni modificate deve pubblicarne anche il codice.",
                         "etichetta")

        lay = QVBoxLayout()
        lay.setContentsMargins(4, 14, 4, 6)
        lay.setSpacing(12)
        lay.addLayout(testa)
        lay.addWidget(descr)
        lay.addLayout(pulsanti)
        lay.addWidget(_separatore())
        lay.addWidget(_label("Realizzato con", "sezione"))
        lay.addWidget(lbl_crediti)
        lay.addWidget(_separatore())
        lay.addWidget(licenza)
        lay.addStretch(1)
        w = QWidget()
        w.setLayout(lay)
        return w

    # ------------------------------------------------------------------
    def _impostazioni(self):
        imp = self.imp
        lay = QVBoxLayout()
        lay.setContentsMargins(4, 14, 4, 6)
        lay.setSpacing(10)

        lay.addWidget(_label("Aspetto", "sezione"))
        lay.addWidget(_label("TEMA", "etichetta"))
        self.gruppo_tema = QButtonGroup(self)
        riga = QHBoxLayout()
        riga.setSpacing(0)
        voci = [("auto", "Automatico"), ("chiaro", "Chiaro"), ("scuro", "Scuro")]
        for i, (k, t) in enumerate(voci):
            b = QPushButton(t)
            b.setCheckable(True)
            b.setObjectName("segmento")
            b.setProperty("chiave", k)
            if i == 0:
                b.setStyleSheet("border-top-left-radius: 8px; border-bottom-left-radius: 8px;")
            if i == len(voci) - 1:
                b.setStyleSheet("border-top-right-radius: 8px; border-bottom-right-radius: 8px;")
            b.setChecked(imp.get("tema") == k)
            self.gruppo_tema.addButton(b)
            riga.addWidget(b, 1)
        lay.addLayout(riga)
        lay.addWidget(_label("Automatico segue l'impostazione chiaro/scuro del sistema.", "etichetta"))
        self.gruppo_tema.buttonClicked.connect(self._tema)

        lay.addWidget(_separatore())
        lay.addWidget(_label("Avvio", "sezione"))
        self.chk_profilo = self._casella("Riapri l'ultimo riferimento usato", "riapri_profilo")
        self.chk_regolazioni = self._casella(
            "Ricorda le regolazioni (EQ, stereo, calore, volume, tetto, formato)", "ricorda_regolazioni")
        self.chk_cartelle = self._casella("Ricorda le ultime cartelle usate", "ricorda_cartelle")
        self.chk_aggiorna = self._casella(
            "Controlla gli aggiornamenti all'avvio (si collega a GitHub)", "controlla_aggiornamenti")
        for c in (self.chk_profilo, self.chk_regolazioni, self.chk_cartelle, self.chk_aggiorna):
            lay.addWidget(c)
        lay.addWidget(_label("Chiusura", "sezione"))
        self.chk_chiedi = self._casella(
            "Chiedi di salvare il brano se non è stato salvato", "chiedi_salvare")
        lay.addWidget(self.chk_chiedi)
        lay.addWidget(_label("Nomi dei file", "sezione"))
        self.chk_suffisso = self._casella(
            "Aggiungi «_ottimizzato» al nome dei file salvati", "aggiungi_suffisso")
        self.chk_suffisso.setToolTip("Spenta, i file salvati tengono il nome dell'originale "
                                     "(mai però sopra l'originale stesso)")
        lay.addWidget(self.chk_suffisso)
        btn_rinomina = QPushButton("Togli «_ottimizzato» dai file già salvati…")
        btn_rinomina.setToolTip("Sceglie una cartella e toglie il testo dai nomi, con anteprima e annulla")
        btn_rinomina.clicked.connect(self._apri_rinomina)
        riga_r = QHBoxLayout()
        riga_r.addWidget(btn_rinomina)
        riga_r.addStretch(1)
        lay.addLayout(riga_r)

        lay.addWidget(_separatore())
        btn_ripristina = QPushButton("Ripristina le regolazioni predefinite")
        btn_ripristina.setToolTip("Riporta EQ, stereo, calore, volume e tetto ai valori di fabbrica")
        btn_ripristina.clicked.connect(self.ripristina_predefinite.emit)
        riga2 = QHBoxLayout()
        riga2.addWidget(btn_ripristina)
        riga2.addStretch(1)
        lay.addLayout(riga2)
        lay.addWidget(_label("Le impostazioni restano sul tuo computer (registro di Windows o "
                             "preferenze del Mac).", "etichetta"))
        lay.addStretch(1)
        w = QWidget()
        w.setLayout(lay)
        return w

    def _apri_rinomina(self):
        from finestra_rinomina import FinestraRinomina
        cartella = self.imp.cartella("salva") if hasattr(self.imp, "cartella") else ""
        FinestraRinomina(self, cartella).exec()

    def _casella(self, testo, chiave):
        c = QCheckBox(testo)
        c.setChecked(self.imp.get(chiave))
        c.toggled.connect(lambda v, k=chiave: self.imp.set(k, bool(v)))
        return c

    def _tema(self, b):
        k = b.property("chiave")
        self.imp.set("tema", k)
        self.tema_cambiato.emit(k)
