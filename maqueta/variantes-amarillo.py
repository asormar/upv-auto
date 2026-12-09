"""Opciones para sustituir el amarillo (azafrán) de avisos y «pocas plazas»."""
import os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tok = open(os.path.join(R, "sistema/tokens.css"), encoding="utf-8").read()
def L(h):
    c = [int(h[i:i+2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def cr(a, b):
    x, y = sorted([L(a), L(b)], reverse=True); return (x + .05) / (y + .05)
# id, nombre, explicación, claro (fondo, borde/marca, texto, punto), oscuro (fondo, borde, texto, punto)
ops = [
 ("A", "Azafrán (actual)", "Amarillo cálido. Se distingue bien del rojo, pero es el color que no te convence.",
  ("#fdf1d6", "#7f5300", "#111111", "#7f5300"), ("#33240a", "#f2c25c", "#e9edf3", "#f2c25c")),
 ("B", "Cobalto de azulejo", "El azul de los azulejos valencianos: los avisos pasan a azul y «pocas plazas» a un punto azul. Va con la dirección y no se confunde con el rojo de «en tu cola».",
  ("#e8eefa", "#2a56b8", "#111111", "#2a56b8"), ("#101c33", "#8fb0f0", "#e9edf3", "#8fb0f0")),
 ("C", "Terracota", "Naranja tostado, del barro cocido. Sigue diciendo «atención», más apagado que el amarillo. Queda cerca del rojo de la marca.",
  ("#fbe9df", "#a3461a", "#111111", "#c2551e"), ("#331a0f", "#f0a27a", "#e9edf3", "#f0a27a")),
 ("D", "Ocre apagado", "El mismo tono amarillo, pero menos saturado y más oscuro, como un esmalte envejecido. Cambio mínimo.",
  ("#f3eee2", "#7a6326", "#111111", "#a8862f"), ("#2a2518", "#d8c28a", "#e9edf3", "#d8c28a")),
 ("E", "Gris de junta", "Sin color: aviso gris con borde gris y «pocas plazas» con punto gris oscuro. Lo más sobrio; los avisos pierden algo de fuerza.",
  ("#e9edf3", "#4a5466", "#111111", "#4a5466"), ("#1b2029", "#b7c1cf", "#e9edf3", "#b7c1cf")),
 ("F", "Rosa de la marca", "Un rojo muy claro, de la familia del logo. Todo en una sola gama; riesgo: se parece al aviso de error.",
  ("#fde8eb", "#a20c25", "#111111", "#e0607a"), ("#3d0610", "#ff8fa0", "#e9edf3", "#ff8fa0")),
]
def panel(c, oscuro):
    fondo_pag, sup, texto = ("#0e1116", "#151920", "#e9edf3") if oscuro else ("#f4f6f9", "#ffffff", "#111111")
    av_f, av_b, av_t, punto = c
    r_txt = cr(av_t, av_f); r_pt = cr(punto, sup)
    return f'''<div class="pan" style="background:{fondo_pag};color:{texto}">
<p class="av" style="background:{av_f};border-color:{av_b};color:{av_t}"><strong>Datos de ejemplo.</strong> Los cambios hasta las 10:00 cuentan para la reserva de hoy.</p>
<div class="fila"><span class="az" style="background:{sup};border-color:{'#353d4c' if oscuro else '#d6dde7'};color:{texto}"><b>13:30</b><span><i style="background:{punto}"></i>3 plazas</span></span>
<span class="az" style="background:{sup};border-color:{'#353d4c' if oscuro else '#d6dde7'};color:{texto}"><b>18:30</b><span><i style="background:#2a7447"></i>11 plazas</span></span>
<span class="az" style="background:#c8102e;border-color:#c8102e;color:#fff"><b>12:30</b><span>En tu cola</span></span></div>
<p class="med">Texto del aviso {r_txt:.1f}:1 · punto {r_pt:.1f}:1 {'✓' if r_txt >= 4.5 and r_pt >= 3 else '✗'}</p></div>'''
cards = "".join(f'<article class="op"><div class="dos">{panel(cl, False)}{panel(osc, True)}</div><div class="pie"><strong><span class="letra">{i}</span>{n}</strong><span class="nota">{d}</span></div></article>' for i, n, d, cl, osc in ops)
css = """body{font-family:var(--uso-letra-cuerpo-font-family);background:var(--uso-fondo);color:var(--uso-texto);padding:var(--base-espacio-5) var(--base-espacio-4)}h1{margin:0 0 var(--base-espacio-2)}
.rejilla{display:grid;grid-template-columns:repeat(auto-fill,minmax(34rem,1fr));gap:var(--base-espacio-5);margin-top:var(--base-espacio-5)}
@media (max-width:40rem){.rejilla{grid-template-columns:1fr}.dos{grid-template-columns:1fr!important}}
.op{border:1px solid var(--uso-borde);border-radius:16px;overflow:hidden;background:var(--uso-superficie)}
.dos{display:grid;grid-template-columns:1fr 1fr}.pan{padding:var(--base-espacio-4);display:grid;gap:var(--base-espacio-3)}
.av{margin:0;padding:var(--base-espacio-3);border:1px solid;border-radius:10px;font-size:var(--uso-letra-nota-font-size);line-height:1.45}
.fila{display:flex;gap:var(--base-espacio-2);flex-wrap:wrap}.az{display:grid;gap:2px;padding:var(--base-espacio-2) var(--base-espacio-3);border:1px solid;border-radius:6px;min-width:6.5rem}
.az span{display:flex;align-items:center;gap:6px;font-size:var(--uso-letra-nota-font-size)}.az i{width:8px;height:8px;border-radius:999px}
.med{margin:0;font-size:12px;opacity:.85}.pie{padding:var(--base-espacio-4);border-top:1px solid var(--uso-borde);display:grid;gap:4px}
.letra{display:inline-grid;place-items:center;width:28px;height:28px;border-radius:6px;background:var(--uso-texto);color:var(--uso-superficie);margin-right:8px}"""
html = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>upv-auto · opciones del amarillo</title>
<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible+Next:wght@400;700&family=Familjen+Grotesk:wght@700&display=swap" rel="stylesheet">
<style>{tok}\n{css}</style></head><body><h1>Opciones para el amarillo</h1>
<p class="nota">Cada opción cambia a la vez los avisos (fondo y borde) y el punto de «pocas plazas». A la izquierda en claro, a la derecha en oscuro, con el contraste medido (mínimo: texto 4,5:1, punto 3:1).</p>
<div class="rejilla">{cards}</div></body></html>"""
open(os.path.join(R, "decisiones/variantes-amarillo.html"), "w", encoding="utf-8").write(html)
print("ok")
