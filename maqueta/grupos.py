"""Pone en maqueta/grupos.html el CSS de la web actual, los tokens, las fuentes y el logo (queda autónomo).

Uso: python maqueta/grupos.py [carpeta web/node_modules]
Se puede repetir: sustituye lo que ya hubiera. Las fuentes salen de @fontsource; si no está
instalado, se conservan las que ya lleva el HTML. El marcado y el JavaScript se editan en el HTML.
"""
import base64
import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent
MODULOS = Path(sys.argv[1]) if len(sys.argv) > 1 else R / "web/node_modules"
SALIDA = R / "maqueta/grupos.html"


def leer(p):
    return (R / p).read_text(encoding="utf-8")


html = SALIDA.read_text(encoding="utf-8")

FUENTES = [("Familjen Grotesk", "familjen-grotesk", 700), ("Atkinson Hyperlegible Next", "atkinson-hyperlegible-next", 400),
           ("Atkinson Hyperlegible Next", "atkinson-hyperlegible-next", 700)]
caras = []
for familia, paquete, peso in FUENTES:
    f = MODULOS / f"@fontsource/{paquete}/files/{paquete}-latin-{peso}-normal.woff2"
    if f.exists():
        datos = base64.b64encode(f.read_bytes()).decode()
        caras.append(f'@font-face{{font-family:"{familia}";font-weight:{peso};font-display:swap;'
                     f'src:url(data:font/woff2;base64,{datos}) format("woff2")}}')
if len(caras) < len(FUENTES):
    caras = re.findall(r"@font-face\{.*?\}", html)
    if len(caras) < len(FUENTES):
        sys.exit("Faltan las fuentes: pasa la carpeta web/node_modules como argumento.")

estilos = [leer(f"web/src/styles/{n}.css") for n in ("base", "semana", "cola", "amigos")]
css = "\n".join([*caras, leer("sistema/tokens.css"), *estilos])

# El logo de la cabecera es el de web/src/components/Logo.tsx, variante «fusionado».
tsx = leer("web/src/components/Logo.tsx")


def trazo(nombre):
    return re.search(rf'{nombre} =\s*"([^"]+)"', tsx).group(1)


alto = 0.74 * 1200
esc = alto / 182
dx = 156 * esc + 0.03 * 1200
logo = (f'<svg class="logo" viewBox="0 {-alto:g} {dx + 3888:.2f} {alto + 200:g}" fill="currentColor" aria-hidden="true">'
        f'<g transform="translate(0 {-alto:g}) scale({esc:.5f}) translate(-50 -35)">'
        f'<path d="{trazo("SIMBOLO_U")}"/><path d="{trazo("SIMBOLO_CABEZA")}"/></g>'
        f'<path transform="translate({dx:.2f} 0)" d="{trazo("NOMBRE_GROTESK")}"/></svg>')

html = re.sub(r'(<style id="web">).*?(</style>)', lambda m: m[1] + "\n" + css + "\n" + m[2], html, count=1, flags=re.S)
html = re.sub(r"const LOGO = `.*?`;", lambda m: f"const LOGO = `{logo}`;", html, count=1, flags=re.S)
SALIDA.write_text(html, encoding="utf-8", newline="\n")
print(SALIDA, len(html), "caracteres")
