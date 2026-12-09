"""Tercera tanda de variantes del indicador de límite (13-18)."""
import os, re, math
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
leer = lambda p: open(os.path.join(R, p), encoding="utf-8").read()
tok = leer("sistema/tokens.css")
piezas = "\n".join(re.findall(r"```css\n(.*?)```", leer("sistema/piezas.md"), re.S))
v1 = leer("maqueta/variantes.py"); base_css = v1[v1.index('css = """') + 9: v1.index('"""', v1.index('css = """') + 9)]
def caja(c, cab=True):
    return '<div class="lim">' + ('<div class="lim__fila"><span>Musculación</span><span class="nota">4 de 6</span></div>' if cab else "") + c + "</div>"
ops = []
# 13 Taquillas
ops.append(("13", "Taquillas del vestuario", "Seis taquillas numeradas: cerradas en rojo las que ya tienes, abiertas las libres. Objeto del propio gimnasio.",
  caja('<div class="taq">' + "".join(f'<span class="{"on" if i < 4 else ""}"><b>{i+1}</b><i></i></span>' for i in range(6)) + "</div>")))
# 14 En el selector de días
dias = [("Lun", 1), ("Mar", 1), ("Mié", 0), ("Jue", 1), ("Vie", 1)]
ops.append(("14", "Dentro del selector de días", "Sin pieza aparte: cada día muestra un punto por hora tuya y el total va junto al título. Ahorra espacio en el móvil.",
  caja('<div class="lim__fila"><strong>Tu semana</strong><span class="pastilla">4/6</span></div><div class="dsel">' + "".join(f'<span class="{"act" if d == "Lun" else ""}">{d}<em>{"•" * n if n else "&nbsp;"}</em></span>' for d, n in dias) + "</div>", cab=False)))
# 15 Escalones
ops.append(("15", "Escalones", "Seis escalones que suben: los que ya has subido, en rojo. El último escalón es el máximo.",
  caja('<div class="esc">' + "".join(f'<i class="{"on" if i < 4 else ""}" style="height:calc(var(--base-espacio-2) * {i+2})"></i>' for i in range(6)) + '</div><p class="nota">Te quedan 2 escalones</p>')))
# 16 Marcador
ops.append(("16", "Marcador", "Como el marcador de un pabellón: dos cifras grandes en piezas. Se lee desde lejos.",
  caja('<div class="marc"><span>0</span><span class="on">4</span><em>/</em><span>0</span><span>6</span></div>', cab=True)))
# 17 Dial
segs, r0, r1, cx, cy = "", 46, 70, 80, 80
for i in range(6):
    a0, a1 = math.pi + i * math.pi / 6 + 0.03, math.pi + (i + 1) * math.pi / 6 - 0.03
    p = lambda a, r: (cx + r * math.cos(a), cy + r * math.sin(a))
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = p(a0, r1), p(a1, r1), p(a1, r0), p(a0, r0)
    segs += f'<path class="{"on" if i < 4 else ""}" d="M{x0:.1f} {y0:.1f}A{r1} {r1} 0 0 1 {x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}A{r0} {r0} 0 0 0 {x3:.1f} {y3:.1f}Z"/>'
ops.append(("17", "Dial", "Medio círculo en seis tramos con la cifra dentro, como un cuentarrevoluciones. Muy visual, ocupa poco ancho.",
  caja(f'<div class="dial"><svg viewBox="0 0 160 90" aria-hidden="true">{segs}</svg><strong>4<small> de 6</small></strong></div>')))
# 18 En la barra inferior
ops.append(("18", "En la barra de abajo (móvil)", "El límite vive en la barra fija del móvil, siempre a la vista mientras eliges horas; en escritorio, junto a la cuenta atrás.",
  '<div class="lim lim--barra"><div class="bmov"><span class="bmov__t"><strong>4 de 6 horas</strong><span class="pips">' + "".join(f'<i class="{"on" if i < 4 else ""}"></i>' for i in range(6)) + '</span></span><span class="boton">Actualizar</span></div></div>'))
css3 = """
.taq{display:grid;grid-template-columns:repeat(6,1fr);gap:var(--base-espacio-1)}
.taq span{display:grid;justify-items:center;gap:var(--base-espacio-1);padding:var(--base-espacio-2) 0;border-radius:var(--base-radio-azulejo);border:var(--base-grosor-fino) solid var(--uso-borde-control);background:var(--uso-superficie)}
.taq span.on{background:var(--uso-en-cola);border-color:var(--uso-en-cola);color:var(--uso-sobre-en-cola)}
.taq b{font-size:var(--uso-letra-nota-font-size)}.taq i{width:var(--base-espacio-1);height:var(--base-espacio-3);border-radius:var(--base-radio-total);background:currentColor;opacity:.6}
.pastilla{padding:0 var(--base-espacio-2);border-radius:var(--base-radio-total);background:var(--uso-en-cola);color:var(--uso-sobre-en-cola);font-weight:var(--base-peso-fuerte)}
.dsel{display:flex;gap:var(--base-espacio-2)}.dsel span{flex:1;display:grid;justify-items:center;padding:var(--base-espacio-2) 0;border-radius:var(--base-radio-total);border:var(--base-grosor-fino) solid var(--uso-borde)}
.dsel span.act{background:var(--uso-texto);color:var(--uso-superficie)}.dsel em{font-style:normal;color:var(--uso-acento);line-height:1}.dsel span.act em{color:var(--uso-superficie)}
.esc{display:flex;align-items:flex-end;gap:var(--base-espacio-1)}.esc i{flex:1;border-radius:var(--base-radio-azulejo) var(--base-radio-azulejo) 0 0;background:var(--uso-superficie-suave);border:var(--base-grosor-fino) solid var(--uso-borde)}.esc i.on{background:var(--uso-en-cola);border-color:var(--uso-en-cola)}
.marc{display:flex;align-items:center;gap:var(--base-espacio-1)}.marc span{display:grid;place-items:center;width:var(--base-espacio-7);height:calc(var(--base-espacio-7)*1.3);border-radius:var(--base-radio-azulejo);background:var(--uso-texto);color:var(--uso-superficie);font:var(--uso-letra-t1-font-weight) var(--uso-letra-t1-font-size)/1 var(--uso-letra-t1-font-family)}
.marc span.on{background:var(--uso-en-cola);color:var(--uso-sobre-en-cola)}.marc em{font-style:normal;font-size:var(--uso-letra-t2-font-size);color:var(--uso-texto-suave);padding:0 var(--base-espacio-1)}
.dial{position:relative;display:grid;justify-items:center}.dial svg{width:12rem}.dial path{fill:var(--uso-superficie-suave);stroke:var(--uso-borde);stroke-width:1}.dial path.on{fill:var(--uso-en-cola);stroke:var(--uso-en-cola)}
.dial strong{position:absolute;bottom:0;font:var(--uso-letra-t2-font-weight) var(--uso-letra-t2-font-size)/1 var(--uso-letra-t2-font-family)}.dial small{font-size:var(--uso-letra-nota-font-size);color:var(--uso-texto-suave)}
.lim--barra{background:var(--uso-fondo);align-content:end}
.bmov{display:flex;align-items:center;gap:var(--base-espacio-3);padding:var(--base-espacio-3);background:var(--uso-superficie);border:var(--base-grosor-fino) solid var(--uso-borde);border-radius:var(--base-radio-control)}
.bmov__t{flex:1;display:grid;gap:var(--base-espacio-1)}.pips{display:flex;gap:var(--base-espacio-1)}.pips i{width:var(--base-espacio-4);height:var(--base-espacio-2);border-radius:var(--base-radio-total);background:var(--uso-superficie-suave);border:var(--base-grosor-fino) solid var(--uso-borde)}.pips i.on{background:var(--uso-en-cola);border-color:var(--uso-en-cola)}
.op{display:flex;flex-direction:column}.op__pie{margin-top:auto}
"""
cards = "".join(f'<article class="op">{c}<div class="op__pie"><strong><span class="letra">{l}</span>{t}</strong><span class="nota">{d}</span></div></article>' for l, t, d, c in ops)
html = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>upv-auto · límite, tercera tanda</title>
<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible+Next:wght@400;700&family=Familjen+Grotesk:wght@700&display=swap" rel="stylesheet">
<style>{tok}\n{piezas}\n{base_css}\n{css3}</style></head><body>
<button class="boton boton--secundario tema" type="button" onclick="document.documentElement.dataset.theme=document.documentElement.dataset.theme==='dark'?'light':'dark'">Claro / oscuro</button>
<h1>Indicador del límite: tercera tanda</h1><p class="nota">4 horas en tu cola de 6 posibles. Siguen valiendo las anteriores (1-12).</p>
<section class="grupo"><div class="rejilla">{cards}</div></section></body></html>"""
open(os.path.join(R, "decisiones/variantes-limite-3.html"), "w", encoding="utf-8").write(html)
print("ok")
