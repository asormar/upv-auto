"""Construye maqueta/index.html desde plantilla.html, los tokens, las piezas y el logo (una copia autónoma)."""
import os, re
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
leer = lambda p: open(os.path.join(R, p), encoding="utf-8").read()
piezas = "\n".join(re.findall(r"```css\n(.*?)```", leer("sistema/piezas.md"), re.S))
svg_in = lambda s: s[s.index(">") + 1: s.rindex("</svg>")]
sim = leer("marca/final/upv-auto-simbolo.svg")
vb_s = re.search(r'viewBox="([^"]+)"', sim).group(1)
simbolo = f'<svg viewBox="{vb_s}" role="img" aria-label="upv-auto">{svg_in(sim)}</svg>'.replace("#111111", "currentColor")
hor = leer("marca/final/upv-auto-horizontal-oscuro.svg")
vb_h = re.search(r'viewBox="([^"]+)"', hor).group(1)
# En el friso rojo, todo en blanco (la cabeza roja no se vería): ver sistema/reglas.md DS-MARCO-01.
logo_h = f'<svg viewBox="{vb_h}" aria-hidden="true">{svg_in(hor)}</svg>'.replace("#ffffff", "currentColor").replace("#c8102e", "currentColor")
html = (leer("maqueta/plantilla.html").replace("{{TOKENS}}", leer("sistema/tokens.css")).replace("{{PIEZAS}}", piezas)
        .replace("{{SIMBOLO}}", simbolo).replace("{{LOGO_H}}", logo_h))
open(os.path.join(R, "maqueta/index.html"), "w", encoding="utf-8").write(html)
print("maqueta/index.html", len(html), "bytes")
