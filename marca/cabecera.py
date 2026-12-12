"""Nombre de la cabecera (T52): «pv-auto» en Familjen Grotesk 700 convertido a
formas, con la U de marca delante (opción B). Sin fuente al usarlo.

Las posiciones de cada letra (con el kerning de la fuente) las mide un
navegador; las formas salen del archivo de la fuente con fontTools.
Uso: python marca/cabecera.py  -> imprime las constantes para Logo.tsx
"""
import os
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(ROOT, "web/node_modules/@fontsource/familjen-grotesk/files/familjen-grotesk-latin-700-normal.woff2")
TEXT = "pv-auto"
TRACKING = -0.01  # em, como en la maqueta

font = TTFont(FONT)
upm = font["head"].unitsPerEm
cmap = font.getBestCmap()
glyphs = font.getGlyphSet()

url = "file:///" + FONT.replace(os.sep, "/")
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    pg.set_content(f"""<style>@font-face{{font-family:F;src:url('{url}')}}
      span{{font:700 {upm}px F;letter-spacing:{TRACKING}em;white-space:pre}}</style><span id=s>{TEXT}</span>""")
    pg.evaluate("document.fonts.ready")
    pg.wait_for_timeout(300)
    xs = pg.evaluate("""() => { const n = s.firstChild, r = document.createRange(), x0 = s.getBoundingClientRect().left;
      return [...n.data].map((_, i) => { r.setStart(n, i); r.setEnd(n, i + 1); return r.getBoundingClientRect().left - x0; }); }""")
    b.close()

pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
bounds = BoundsPen(glyphs)
for ch, x in zip(TEXT, xs):
    # Fuente: y hacia arriba; SVG: y hacia abajo, línea base en y=0.
    for target in (pen, bounds):
        glyphs[cmap[ord(ch)]].draw(TransformPen(target, (1, 0, 0, -1, x, 0)))
name = pen.getCommands()
last = glyphs[cmap[ord(TEXT[-1])]]
width = xs[-1] + last.width
os2 = font["OS/2"]
print(f"UPM {upm} ancho {width:.1f} cap {os2.sCapHeight} x {os2.sxHeight} asc {os2.sTypoAscender} desc {os2.sTypoDescender}")
x_min, y_min, x_max, y_max = bounds.bounds
print(f"tinta x {x_min:.1f}..{x_max:.1f} y {y_min:.1f}..{y_max:.1f}")
print(f'const NOMBRE_GROTESK = "{name}";')

# Piezas en marca/final/: cabecera (U y nombre del mismo color) en tinta, en
# blanco y de color (cabeza roja), con la misma composición que Logo.tsx.
import re  # noqa: E402

logo_tsx = open(os.path.join(ROOT, "web/src/components/Logo.tsx"), encoding="utf-8").read()
SIMBOLO_U = re.search(r'const SIMBOLO_U =\s*"([^"]+)"', logo_tsx).group(1)
SIMBOLO_CABEZA = re.search(r'const SIMBOLO_CABEZA = "([^"]+)"', logo_tsx).group(1)
alto_u = 0.74 * upm
escala = alto_u / 182
dx = 156 * escala + 0.03 * upm
ancho = dx + x_max
caja = f"0 {-alto_u:.1f} {ancho:.1f} {alto_u + 200:.1f}"
for sufijo, tinta, cabeza in (("", "#111111", "#c8102e"), ("-white", "#ffffff", "#ffffff"), ("-oscuro", "#ffffff", "#c8102e")):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{caja}" role="img" aria-label="upv-auto">'
           f'<g transform="translate(0 {-alto_u:.1f}) scale({escala:.4f}) translate(-50 -35)">'
           f'<path fill="{tinta}" d="{SIMBOLO_U}"/><path fill="{cabeza}" d="{SIMBOLO_CABEZA}"/></g>'
           f'<path fill="{tinta}" transform="translate({dx:.1f} 0)" d="{name}"/></svg>\n')
    with open(os.path.join(ROOT, f"marca/final/upv-auto-cabecera{sufijo}.svg"), "w", encoding="utf-8") as fh:
        fh.write(svg)
print("marca/final/upv-auto-cabecera*.svg escritos")
