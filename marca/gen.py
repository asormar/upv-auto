"""Generador de conceptos de logo de upv-auto (pictogramas de persona + móvil).

Todo se dibuja con primitivas rellenas (cápsulas, círculos, rectángulos redondeados) en un lienzo de 256.
Uso: python gen.py <ronda> <carpeta>
"""
import math
import os
import sys

INK = "#000"
PAPER = "#fff"


def f(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def cap(x1, y1, x2, y2, w, fill=INK):
    """Trazo grueso con puntas redondas, como forma rellena."""
    dx, dy = x2 - x1, y2 - y1
    n = math.hypot(dx, dy) or 1
    px, py = -dy / n * w / 2, dx / n * w / 2
    h = w / 2
    d = (f"M{f(x1+px)} {f(y1+py)}L{f(x2+px)} {f(y2+py)}A{f(h)} {f(h)} 0 0 0 {f(x2-px)} {f(y2-py)}"
         f"L{f(x1-px)} {f(y1-py)}A{f(h)} {f(h)} 0 0 0 {f(x1+px)} {f(y1+py)}Z")
    return f'<path fill="{fill}" d="{d}"/>'


def poly(points, w, fill=INK):
    """Trazo por varios puntos: cápsulas encadenadas más juntas redondas."""
    out = ""
    for (a, b), (c, d) in zip(points, points[1:]):
        out += cap(a, b, c, d, w, fill)
    return out


def circ(cx, cy, r, fill=INK):
    return f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{f(r)}" fill="{fill}"/>'


def rr(x0, y0, x1, y1, r, fill=INK):
    return f'<rect x="{f(x0)}" y="{f(y0)}" width="{f(x1-x0)}" height="{f(y1-y0)}" rx="{f(r)}" fill="{fill}"/>'


def check(x, y, s, w, fill=PAPER):
    """Visto con el vértice en (x, y); s = escala del brazo largo."""
    return poly([(x - s * 0.45, y - s * 0.45), (x, y), (x + s * 0.8, y - s * 0.95)], w, fill)


def phone(x0, y0, x1, y1, r, fill=INK, screen=None, mark="check"):
    out = rr(x0, y0, x1, y1, r, fill)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    wdt = x1 - x0
    if mark == "check":
        out += check(cx - wdt * 0.06, cy + wdt * 0.16, wdt * 0.42, max(6, wdt * 0.14))
    elif mark == "dot":
        out += circ(cx, cy, wdt * 0.14, PAPER)
    elif mark == "tile":
        s = wdt * 0.3
        out += rr(cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2, s * 0.25, PAPER)
    return out


def svg(body, path):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">{body}</svg>\n')


# ---------------------------------------------------------------- ronda 1: abrir el abanico (10)
def ronda1():
    L = W = 22  # grosor de miembros
    c = {}
    # 01 Levantar el móvil, proporciones de pictograma deportivo
    c["01-levantar"] = (rr(30, 26, 226, 74, 18) + rr(46, 40, 60, 60, 5, PAPER) +
                        circ(128, 106, 22) + cap(112, 146, 70, 72, W) + cap(144, 146, 186, 72, W) +
                        rr(106, 132, 150, 190, 18) + cap(118, 184, 100, 236, W) + cap(138, 184, 156, 236, W))
    # 02 Levantar con el visto en la pantalla del móvil-barra
    c["02-levantar-visto"] = (rr(30, 22, 226, 78, 20) + check(124, 60, 40, 10) +
                              circ(128, 110, 22) + cap(112, 148, 72, 76, W) + cap(144, 148, 184, 76, W) +
                              rr(106, 136, 150, 192, 18) + cap(118, 186, 100, 236, W) + cap(138, 186, 156, 236, W))
    # 03 Mirando la pantalla, de perfil y con la cabeza inclinada
    c["03-mirando"] = (circ(96, 58, 28) + rr(64, 98, 126, 236, 28) + cap(112, 126, 152, 152, W) +
                       phone(144, 100, 206, 196, 14))
    # 04 De frente con el móvil en las dos manos
    c["04-frente"] = (circ(128, 52, 28) + rr(84, 94, 172, 236, 30, INK) + phone(98, 118, 158, 210, 12, PAPER, mark=None) +
                      check(124, 174, 34, 10, INK))
    # 05 Brazo arriba con el móvil: «¡la tengo!»
    c["05-brazo-arriba"] = (circ(110, 92, 26) + rr(80, 128, 140, 236, 28) + cap(132, 142, 172, 70, W) +
                            phone(156, 16, 216, 102, 14))
    # 06 Corriendo con el móvil: rapidez de las 10:01
    c["06-corriendo"] = (circ(150, 48, 24) + cap(138, 82, 116, 148, 26) + cap(116, 148, 150, 186, W) +
                         cap(150, 186, 136, 236, W) + cap(116, 148, 82, 178, W) + cap(82, 178, 46, 176, W) +
                         cap(132, 96, 96, 112, W) + cap(136, 92, 168, 116, W) + phone(160, 96, 212, 170, 12))
    # 07 Sacando bíceps con el móvil en la mano
    c["07-biceps"] = (circ(92, 60, 26) + rr(62, 98, 122, 236, 28) + cap(116, 116, 172, 136, W) +
                      cap(172, 136, 178, 92, W) + phone(152, 22, 208, 102, 14))
    # 08 Dentro del móvil, alguien levanta la barra
    c["08-pantalla-barra"] = ('<path fill-rule="evenodd" fill="#000" d="M86 12H170A30 30 0 0 1 200 42V214A30 30 0 0 1 170 244H86A30 30 0 0 1 56 214V42A30 30 0 0 1 86 12ZM92 34A14 14 0 0 0 78 48V208A14 14 0 0 0 92 222H164A14 14 0 0 0 178 208V48A14 14 0 0 0 164 34Z"/>' +
                              cap(92, 70, 164, 70, 14) + circ(128, 100, 15) + cap(118, 124, 98, 72, 14) + cap(138, 124, 158, 72, 14) +
                              rr(114, 116, 142, 160, 12) + cap(120, 158, 108, 200, 14) + cap(136, 158, 148, 200, 14))
    # 09 La mano que sostiene el móvil y el pulgar que reserva
    c["09-mano"] = (rr(86, 20, 178, 176, 20) + check(126, 108, 44, 12) +
                    rr(64, 132, 196, 236, 44) + cap(80, 150, 112, 98, 30) + circ(112, 98, 15, INK))
    # 10 La cámara del móvil es la cabeza: el móvil entero es una persona
    c["10-movil-persona"] = (rr(70, 20, 186, 236, 34) + circ(128, 62, 22, PAPER) + check(124, 156, 52, 16))
    return c


# ---------------------------------------------------------------- ronda 2: afinar las 4 que funcionan (10)
def ronda2():
    W = 24
    c = {}
    # Levantar: brazos más abiertos, barra-móvil más fina, cuerpo más atlético
    def levantar(bar_h=40, mark=None, legs="abiertas", head=22):
        b = rr(24, 28, 232, 28 + bar_h, bar_h / 2)
        if mark == "camara":
            b += circ(48, 28 + bar_h / 2, 7, PAPER)
        elif mark == "visto":
            b += check(122, 28 + bar_h * 0.72, bar_h * 0.9, 9)
        y0 = 28 + bar_h
        body = circ(128, y0 + 38, head) + cap(110, y0 + 82, 66, y0 + 6, W) + cap(146, y0 + 82, 190, y0 + 6, W)
        body += rr(104, y0 + 64, 152, y0 + 126, 22)
        if legs == "abiertas":
            body += cap(116, y0 + 120, 92, 232, W) + cap(140, y0 + 120, 164, 232, W)
        else:
            body += cap(116, y0 + 120, 112, 232, W) + cap(140, y0 + 120, 144, 232, W)
        return b + body
    c["01-levantar-camara"] = levantar(mark="camara")
    c["02-levantar-visto"] = levantar(bar_h=50, mark="visto")
    c["03-levantar-sentadilla"] = (rr(24, 40, 232, 84, 22) + circ(48, 62, 7, PAPER) + circ(128, 118, 22) +
                                   cap(110, 158, 66, 90, W) + cap(146, 158, 190, 90, W) + rr(104, 140, 152, 196, 22) +
                                   poly([(114, 190), (84, 212), (100, 236)], W) + poly([(142, 190), (172, 212), (156, 236)], W))
    # Brazo arriba: más vertical, más contraste, móvil con visto
    c["04-brazo-arriba"] = (circ(104, 96, 28) + rr(72, 136, 136, 240, 30) + cap(126, 150, 160, 80, W) +
                            phone(148, 14, 212, 104, 16))
    c["05-brazo-arriba-salto"] = (circ(112, 84, 26) + rr(82, 120, 142, 196, 28) + cap(132, 134, 164, 70, W) +
                                  cap(96, 190, 76, 236, W) + cap(128, 190, 150, 232, W) + phone(150, 10, 210, 94, 16))
    # Mirando: más compacto, móvil más grande, sin brazo duplicado
    c["06-mirando"] = (circ(90, 60, 30) + rr(56, 102, 124, 240, 32) + cap(112, 132, 146, 150, W) +
                       phone(136, 92, 212, 206, 18))
    c["07-mirando-sentado"] = (circ(86, 54, 28) + rr(54, 94, 116, 180, 28) + rr(54, 160, 150, 196, 18) +
                               cap(132, 186, 132, 238, W) + cap(104, 120, 150, 136, W) + phone(142, 70, 206, 164, 16))
    # Móvil-persona: el notch es la cabeza
    c["08-movil-persona"] = (rr(66, 16, 190, 240, 38) + circ(128, 64, 24, PAPER) + check(122, 162, 58, 18))
    c["09-movil-persona-hombros"] = (circ(128, 50, 30) + '<path fill="#000" d="M70 120A36 36 0 0 1 106 88H150A36 36 0 0 1 186 120V240H70Z"/>' +
                                     check(122, 186, 54, 17))
    # Dentro de la pantalla, más gruesa
    c["10-pantalla-barra"] = ('<path fill-rule="evenodd" fill="#000" d="M84 10H172A32 32 0 0 1 204 42V214A32 32 0 0 1 172 246H84A32 32 0 0 1 52 214V42A32 32 0 0 1 84 10ZM90 30A14 14 0 0 0 76 44V212A14 14 0 0 0 90 226H166A14 14 0 0 0 180 212V44A14 14 0 0 0 166 30Z"/>' +
                              cap(90, 66, 166, 66, 18) + circ(128, 100, 17) + cap(116, 130, 94, 68, 18) + cap(140, 130, 162, 68, 18) +
                              rr(112, 120, 144, 166, 14) + cap(120, 162, 106, 206, 18) + cap(136, 162, 150, 206, 18))
    return c


# ---------------------------------------------------------------- ronda 3: pulir las finalistas en rojo (10)
RED = "#c8102e"


def ronda3():
    W = 26
    c = {}

    def levantar(fill=INK, bar=RED, mark="camara", legs=(92, 164)):
        out = rr(22, 30, 234, 72, 21, bar)
        if mark == "camara":
            out += circ(46, 51, 7, PAPER)
        y0 = 72
        out += circ(128, y0 + 40, 23, fill) + cap(110, y0 + 84, 64, y0 + 4, W, fill) + cap(146, y0 + 84, 192, y0 + 4, W, fill)
        out += rr(103, y0 + 66, 153, y0 + 128, 24, fill)
        out += cap(116, y0 + 122, legs[0], 234, W, fill) + cap(140, y0 + 122, legs[1], 234, W, fill)
        return out
    c["01-levantar-rojo"] = levantar()
    c["02-levantar-todo-rojo"] = levantar(fill=RED)
    c["03-levantar-pies-juntos"] = levantar(legs=(108, 148))
    c["04-levantar-azulejo"] = (rr(8, 8, 248, 248, 40, RED) +
                                rr(36, 40, 220, 76, 18, PAPER) + circ(58, 58, 6, RED) +
                                circ(128, 110, 20, PAPER) + cap(112, 150, 72, 78, 22, PAPER) + cap(144, 150, 184, 78, 22, PAPER) +
                                rr(106, 134, 150, 188, 20, PAPER) + cap(118, 184, 98, 228, 22, PAPER) + cap(138, 184, 158, 228, 22, PAPER))
    c["05-levantar-solo-mitad"] = (rr(22, 52, 234, 96, 22, RED) + circ(46, 74, 7, PAPER) + circ(128, 136, 24) +
                                   cap(110, 184, 62, 100, W) + cap(146, 184, 194, 100, W) +
                                   '<path fill="#000" d="M102 186A26 26 0 0 1 128 160A26 26 0 0 1 154 186V240H102Z"/>')
    c["06-brazo-arriba-rojo"] = (circ(104, 96, 28) + rr(72, 136, 136, 240, 30) + cap(126, 150, 160, 80, W) +
                                 phone(148, 14, 212, 104, 16, RED))
    c["07-brazo-arriba-azulejo"] = (rr(8, 8, 248, 248, 40, RED) + circ(104, 104, 24, PAPER) + rr(76, 138, 132, 236, 26, PAPER) +
                                    cap(124, 150, 154, 90, 22, PAPER) + phone(142, 30, 198, 110, 14, PAPER) +
                                    check(166, 80, 22, 8, RED))
    c["08-mirando-rojo"] = (circ(90, 60, 30) + rr(56, 102, 124, 240, 32) + cap(112, 132, 146, 150, W) +
                            phone(136, 92, 212, 206, 18, RED))
    c["09-movil-persona-rojo"] = (rr(66, 16, 190, 240, 38, RED) + circ(128, 64, 24, PAPER) + check(122, 162, 58, 18))
    c["10-sentadilla-rojo"] = (rr(22, 40, 234, 84, 22, RED) + circ(46, 62, 7, PAPER) + circ(128, 118, 23) +
                              cap(110, 160, 64, 92, W) + cap(146, 160, 192, 92, W) + rr(103, 140, 153, 198, 24) +
                              poly([(114, 192), (82, 212), (98, 238)], W) + poly([(142, 192), (174, 212), (158, 238)], W))
    return c


if __name__ == "__main__":
    ronda, carpeta = sys.argv[1], sys.argv[2]
    os.makedirs(carpeta, exist_ok=True)
    conceptos = {"1": ronda1, "2": ronda2, "3": ronda3}[ronda]()
    for nombre, cuerpo in conceptos.items():
        svg(cuerpo, os.path.join(carpeta, nombre + ".svg"))
    print("\n".join(sorted(conceptos)))
