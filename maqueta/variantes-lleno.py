"""Opciones para el color de «lleno» y festivo (hoy barro beige)."""
import os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tok = open(os.path.join(R, "sistema/tokens.css"), encoding="utf-8").read()
def L(h):
    c = [int(h[i:i+2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
cr = lambda a, b: (max(L(a), L(b)) + .05) / (min(L(a), L(b)) + .05)
# (fondo, borde, texto) claro / oscuro; estilo extra opcional
ops = [
 ("A", "Barro (actual)", "Beige de barro sin esmaltar: es el «amarillo» que no te convence.", ("#efe8e0", "#efe8e0", "#55493e"), ("#2b241e", "#2b241e", "#e2d7ca"), ""),
 ("B", "Gris de junta relleno", "Pieza gris claro con el texto en gris: se lee como «apagado» y va con los avisos en gris.", ("#e9edf3", "#e9edf3", "#4a5466"), ("#1b2029", "#1b2029", "#b7c1cf"), ""),
 ("C", "Blanco con texto gris", "Igual que una hora libre, pero sin punto y con el texto en gris. Lo más limpio; se distingue menos de un vistazo.", ("#ffffff", "#d6dde7", "#626d7e"), ("#151920", "#353d4c", "#8a95a6"), ""),
 ("D", "Contorno discontinuo", "Sin relleno, con el borde a trazos: parece una pieza que falta en el paño.", ("#f4f6f9", "#8a95a6", "#4a5466"), ("#0e1116", "#626d7e", "#b7c1cf"), "dashed"),
 ("E", "Gris más oscuro", "Pieza gris medio con texto blanco: se ve claramente «ocupada», pero pesa más en la semana, que está casi toda llena.", ("#626d7e", "#626d7e", "#ffffff"), ("#353d4c", "#353d4c", "#e9edf3"), ""),
 ("F", "Esmalte azulado", "Gris con un toque azul frío, como el esmalte del fondo pero más marcado.", ("#dde5f0", "#dde5f0", "#3e4a5e"), ("#1c2533", "#1c2533", "#b7c4d8"), ""),
]
def tile(bg, bd, tx, estilo, hora, estado, punto=None):
    p = f'<i style="background:{punto}"></i>' if punto else ""
    return f'<span class="az" style="background:{bg};border:1px {estilo or "solid"} {bd};color:{tx}"><b>{hora}</b><span>{p}{estado}</span></span>'
def panel(c, oscuro, estilo):
    pag, sup, borde, texto, verde, gris, rojo = (("#0e1116", "#151920", "#353d4c", "#e9edf3", "#86d0a0", "#b7c1cf", "#c8102e") if oscuro
                                                 else ("#f4f6f9", "#ffffff", "#d6dde7", "#111111", "#2a7447", "#4a5466", "#c8102e"))
    bg, bd, tx = c
    return f'''<div class="pan" style="background:{pag};color:{texto}"><div class="rej">
{tile(bg, bd, tx, estilo, "07:35", "Lleno ahora mismo")}{tile(sup, borde, texto, "", "08:30", "11 plazas", verde)}
{tile(sup, borde, texto, "", "09:30", "3 plazas", gris)}{tile(rojo, rojo, "#ffffff", "", "12:30", "En tu cola")}
{tile(bg, bd, tx, estilo, "13:30", "Lleno ahora mismo")}{tile(bg, bd, tx, estilo, "14:30", "Lleno ahora mismo")}</div>
<p class="med">Texto {cr(tx, bg):.1f}:1 {"✓" if cr(tx, bg) >= 4.5 else "✗"}</p></div>'''
cards = "".join(f'<article class="op"><div class="dos">{panel(cl, False, e)}{panel(os_, True, e)}</div><div class="pie"><strong><span class="letra">{i}</span>{n}</strong><span class="nota">{d}</span></div></article>' for i, n, d, cl, os_, e in ops)
css = """body{font-family:var(--uso-letra-cuerpo-font-family);background:var(--uso-fondo);color:var(--uso-texto);padding:var(--base-espacio-5) var(--base-espacio-4)}h1{font-family:var(--uso-letra-t1-font-family);margin:0 0 var(--base-espacio-2)}
.rejilla{display:grid;grid-template-columns:repeat(auto-fill,minmax(34rem,1fr));gap:var(--base-espacio-5);margin-top:var(--base-espacio-5)}
@media (max-width:40rem){.rejilla{grid-template-columns:1fr}.dos{grid-template-columns:1fr!important}}
.op{border:1px solid var(--uso-borde);border-radius:16px;overflow:hidden;background:var(--uso-superficie)}.dos{display:grid;grid-template-columns:1fr 1fr}
.pan{padding:var(--base-espacio-4);display:grid;gap:var(--base-espacio-2)}.rej{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.az{display:grid;gap:2px;padding:var(--base-espacio-2) var(--base-espacio-3);border-radius:6px}.az b{font-size:15px}
.az span{display:flex;align-items:center;gap:6px;font-size:13px}.az i{width:8px;height:8px;border-radius:999px}
.med{margin:0;font-size:12px;opacity:.85}.pie{padding:var(--base-espacio-4);border-top:1px solid var(--uso-borde);display:grid;gap:4px}
.letra{display:inline-grid;place-items:center;width:28px;height:28px;border-radius:6px;background:var(--uso-texto);color:var(--uso-superficie);margin-right:8px}
.nota{color:var(--uso-texto-suave);font-size:13px}"""
html = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>upv-auto · opciones de «lleno»</title>
<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible+Next:wght@400;700&family=Familjen+Grotesk:wght@700&display=swap" rel="stylesheet">
<style>{tok}\n{css}</style></head><body><h1>Opciones para «lleno» y festivo</h1>
<p class="nota">Las horas llenas siguen pudiéndose añadir a la cola (la tabla es de esta semana). Cada opción, junto a una hora libre, una con pocas plazas (ya en gris) y una en tu cola. Izquierda claro, derecha oscuro.</p>
<div class="rejilla">{cards}</div></body></html>"""
open(os.path.join(R, "decisiones/variantes-lleno.html"), "w", encoding="utf-8").write(html)
print("ok")
