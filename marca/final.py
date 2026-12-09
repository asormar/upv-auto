"""Marca final de upv-auto: la «u» que celebra (u negra, cabeza roja) y el logotipo «upv-auto».

Todo son formas rellenas (sin trazos ni texto), en la geometría de la u:
grosor de trazo T, remates redondos, arcos de círculo.
Uso: python final.py  -> escribe marca/final/*.svg
"""
import math
import os

INK = "#111111"
RED = "#c8102e"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "final")


def f(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def cap(x1, y1, x2, y2, w):
    dx, dy = x2 - x1, y2 - y1
    n = math.hypot(dx, dy) or 1
    px, py = -dy / n * w / 2, dx / n * w / 2
    h = w / 2
    return (f"M{f(x1+px)} {f(y1+py)}L{f(x2+px)} {f(y2+py)}A{f(h)} {f(h)} 0 0 0 {f(x2-px)} {f(y2-py)}"
            f"L{f(x1-px)} {f(y1-py)}A{f(h)} {f(h)} 0 0 0 {f(x1+px)} {f(y1+py)}Z")


def disc(cx, cy, r):
    return f"M{f(cx-r)} {f(cy)}A{f(r)} {f(r)} 0 1 0 {f(cx+r)} {f(cy)}A{f(r)} {f(r)} 0 1 0 {f(cx-r)} {f(cy)}Z"


def ring(cx, cy, r, w):
    """Anillo como dos círculos en sentidos opuestos (agujero real con la regla nonzero)."""
    ro, ri = r + w / 2, r - w / 2
    return (disc(cx, cy, ro) +
            f"M{f(cx-ri)} {f(cy)}A{f(ri)} {f(ri)} 0 1 1 {f(cx+ri)} {f(cy)}A{f(ri)} {f(ri)} 0 1 1 {f(cx-ri)} {f(cy)}Z")


def bowl(cx, cy, r, w):
    """Media corona inferior (el fondo de la u) con los extremos planos a la altura cy."""
    ro, ri = r + w / 2, r - w / 2
    return (f"M{f(cx-ro)} {f(cy)}A{f(ro)} {f(ro)} 0 0 0 {f(cx+ro)} {f(cy)}"
            f"L{f(cx+ri)} {f(cy)}A{f(ri)} {f(ri)} 0 0 1 {f(cx-ri)} {f(cy)}Z")


def u_shape(x, top, w, base, t):
    """u de anchura w (eje a eje), astas desde top hasta base, fondo semicircular."""
    r = w / 2
    return cap(x, top, x, base, t) + cap(x + w, top, x + w, base, t) + bowl(x + r, base, r, t)


# ------------------------------------------------------------------ símbolo
# Lienzo 256. Asta a asta 116, grosor 40, cabeza r 26 con 12 de aire a cada lado.
def symbol(ink=INK, red=RED, t=40, head=26, dy=-17):
    x, top, w, base = 70, 72 + dy, 116, 156 + dy
    u = f'<path fill="{ink}" d="{u_shape(x, top, w, base, t)}"/>'
    h = f'<path fill="{red}" d="{disc(128, 112 + dy, head)}"/>'
    return u + h


def symbol_small():
    """Versión para 16-32 px: más grosor y cabeza mayor, aire suficiente para que no se cierre."""
    x, top, w, base, t = 58, 48, 140, 148, 52
    return (f'<path fill="{INK}" d="{u_shape(x, top, w, base, t)}"/>' +
            f'<path fill="{RED}" d="{disc(128, 96, 30)}"/>')


# ------------------------------------------------------------------ logotipo «upv-auto»
# Minúsculas monolínea con el mismo remate que la u. Altura x = 100, grosor 22.
T = 22
XH = 100      # altura x
BASE = 200    # línea base
TOP = BASE - XH
GAP = 22      # espacio entre letras (eje a eje se calcula por letra)


def l_u(x):
    w = 64
    return u_shape(x + T / 2, TOP + T / 2, w, BASE - w / 2 - T / 2 + 2, T) + cap(x + T / 2 + w, TOP + T / 2, x + T / 2 + w, BASE - T / 2, T), w + T


def l_p(x):
    r = (XH - T) / 2
    cx, cy = x + T / 2 + r, TOP + XH / 2
    d = cap(x + T / 2, TOP + T / 2, x + T / 2, BASE + 52, T) + ring(cx, cy, r, T)
    return d, 2 * r + T


def l_v(x):
    w = 70
    d = cap(x + T / 2, TOP + T / 2, x + w / 2 + T / 2, BASE - T / 2, T) + cap(x + w + T / 2, TOP + T / 2, x + w / 2 + T / 2, BASE - T / 2, T)
    return d, w + T


def l_hyphen(x):
    return cap(x + T / 2, TOP + XH / 2 + 4, x + 30 + T / 2, TOP + XH / 2 + 4, T), 30 + T


def l_a(x):
    r = (XH - T) / 2
    cx, cy = x + T / 2 + r, TOP + XH / 2
    d = ring(cx, cy, r, T) + cap(cx + r, TOP + T / 2, cx + r, BASE - T / 2, T)
    return d, 2 * r + T


def l_t(x):
    d = cap(x + 22 + T / 2, TOP - 34, x + 22 + T / 2, BASE - T / 2, T) + cap(x + T / 2, TOP + T / 2, x + 44 + T / 2, TOP + T / 2, T)
    return d, 44 + T


def l_o(x):
    r = (XH - T) / 2
    return ring(x + T / 2 + r, TOP + XH / 2, r, T), 2 * r + T


def wordmark(x0=0):
    x, parts = x0, []
    for fn in (l_u, l_p, l_v, l_hyphen, l_a, l_u, l_t, l_o):
        d, w = fn(x)
        parts.append(d)
        x += w + GAP
    return "".join(parts), x - GAP


def write(name, body, vb):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
        fh.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">{body}</svg>\n')


if __name__ == "__main__":
    write("upv-auto-simbolo.svg", symbol(), "0 0 256 256")
    write("upv-auto-simbolo-pequeno.svg", symbol_small(), "0 0 256 256")
    wm, wm_w = wordmark()
    write("upv-auto-logotipo.svg", f'<path fill="{INK}" d="{wm}"/>', f"-6 {TOP-46} {f(wm_w+12)} {BASE+60-(TOP-46)}")
    # Horizontal: símbolo a la altura del logotipo (de la parte alta de la t a la base), separación = media u.
    s = (BASE - (TOP - 34)) / 182          # el símbolo ocupa 182 de alto en su lienzo (52..234)
    sx, sy = 0, (TOP - 34) - 52 * s
    gap = 26 * s
    wm2, w2 = wordmark(256 * s - 50 * s + gap)
    body = f'<g transform="translate({f(sx - 50*s)} {f(sy)}) scale({f(s)})">{symbol(dy=0)}</g><path fill="{INK}" d="{wm2}"/>'
    write("upv-auto-horizontal.svg", body, f"-6 {f(TOP-46)} {f(w2+12)} {f(BASE+60-(TOP-46))}")
    # Apilado: símbolo centrado sobre el logotipo.
    wm3, w3 = wordmark(0)
    sc = 1.3
    body = (f'<g transform="translate({f(w3/2 - 128*sc)} {f(-310)}) scale({sc})">{symbol(dy=0)}</g>'
            f'<path fill="{INK}" d="{wm3}"/>')
    write("upv-auto-apilado.svg", body, f"-10 -260 {f(w3+20)} {f(BASE+60+260)}")
    # Icono de app y favicon: azulejo negro, u blanca, cabeza roja (versión gruesa para tamaños pequeños).
    tile = f'<rect x="0" y="0" width="256" height="256" rx="56" fill="{INK}"/>'
    small = symbol_small().replace(INK, "#ffffff")
    write("upv-auto-icono-app.svg", tile + f'<g transform="translate(25.6 30) scale(0.8)">{small}</g>', "0 0 256 256")
    print("hecho:", OUT)
