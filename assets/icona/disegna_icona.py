"""Disegna l'icona di AudioOptimizer (manopola rossa con 8 punti neri, su riquadro chiaro).

Uso: python disegna_icona.py   (richiede cairocffi e Pillow)
Crea icona_<misura>.png, icona.ico (Windows) e copia nella cartella src
le misure usate come icona della finestra.
"""

import math
import os
import shutil

import cairocffi as cairo

ROSSO = (0.86, 0.16, 0.18)
ROSSO_SCURO = (0.62, 0.08, 0.10)
NERO = (0.07, 0.07, 0.08)

def manopola(ctx, S, variante):
    c = S / 2
    if variante == "tessera":
        # fondo a quadrato arrotondato chiaro
        r = S * 0.2
        ctx.new_path()
        ctx.arc(S - r, r, r, -math.pi/2, 0); ctx.arc(S - r, S - r, r, 0, math.pi/2)
        ctx.arc(r, S - r, r, math.pi/2, math.pi); ctx.arc(r, r, r, math.pi, 1.5*math.pi)
        ctx.close_path()
        g = cairo.LinearGradient(0, 0, 0, S); g.add_color_stop_rgb(0, 0.97, 0.97, 0.98); g.add_color_stop_rgb(1, 0.88, 0.89, 0.91)
        ctx.set_source(g); ctx.fill()
    # 8 punti attorno (come i segni di una scala), quello in alto più grande
    R_punti = S * (0.40 if variante == "tessera" else 0.43)
    r_punto = S * (0.045 if variante == "tessera" else 0.05)
    for i in range(8):
        a = -math.pi/2 + i * 2*math.pi/8
        x, y = c + R_punti*math.cos(a), c + R_punti*math.sin(a)
        ctx.arc(x, y, r_punto, 0, 2*math.pi)
        if variante == "contorno":
            ctx.set_source_rgb(*NERO); ctx.fill_preserve()
            ctx.set_source_rgba(1, 1, 1, 0.9); ctx.set_line_width(S*0.012); ctx.stroke()
        else:
            ctx.set_source_rgb(*NERO); ctx.fill()
    # manopola rossa con leggera sfumatura
    R = S * (0.27 if variante == "tessera" else 0.29)
    g = cairo.RadialGradient(c - R*0.35, c - R*0.45, R*0.1, c, c, R*1.05)
    g.add_color_stop_rgb(0, 0.98, 0.36, 0.34); g.add_color_stop_rgb(0.55, *ROSSO); g.add_color_stop_rgb(1, *ROSSO_SCURO)
    ctx.arc(c, c, R, 0, 2*math.pi); ctx.set_source(g); ctx.fill()
    # bordo sottile
    ctx.arc(c, c, R, 0, 2*math.pi); ctx.set_source_rgba(0, 0, 0, 0.25); ctx.set_line_width(S*0.008); ctx.stroke()
    # tacca dell'indicatore (bianca, arrotondata), dal bordo verso il centro
    w = R * 0.20
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_width(w)
    ctx.move_to(c, c - R + w*0.9); ctx.line_to(c, c - R*0.28)
    ctx.set_source_rgb(1, 1, 1); ctx.stroke()


MISURE = [16, 24, 32, 48, 64, 128, 256, 512, 1024]


def png(nome, S):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    manopola(cairo.Context(surf), S, "tessera")
    surf.write_to_png(nome)


if __name__ == "__main__":
    from PIL import Image
    qui = os.path.dirname(os.path.abspath(__file__))
    for s in MISURE:
        png(os.path.join(qui, "icona_%d.png" % s), s)
    immagini = [Image.open(os.path.join(qui, "icona_%d.png" % s)) for s in (16, 24, 32, 48, 64, 128, 256)]
    immagini[-1].save(os.path.join(qui, "icona.ico"), sizes=[im.size for im in immagini],
                      append_images=immagini[:-1])
    src = os.path.join(qui, "..", "..", "src")
    for s in (16, 32, 48, 256):
        shutil.copy(os.path.join(qui, "icona_%d.png" % s), os.path.join(src, "icona_%d.png" % s))
    print("fatto")
