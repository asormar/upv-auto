"""Página de comparación: variantes del borde del friso y del indicador de límite (pedido del usuario, parada 2)."""
import os, re
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
leer = lambda p: open(os.path.join(R, p), encoding="utf-8").read()
tok = leer("sistema/tokens.css")
piezas = "\n".join(re.findall(r"```css\n(.*?)```", leer("sistema/piezas.md"), re.S))
hor = leer("marca/final/upv-auto-horizontal-oscuro.svg"); vb = re.search(r'viewBox="([^"]+)"', hor).group(1)
inner = hor[hor.index(">") + 1: hor.rindex("</svg>")]
logo_blanco = f'<svg viewBox="{vb}" aria-hidden="true" style="height:var(--base-espacio-6);width:auto">{inner.replace("#ffffff","currentColor").replace("#c8102e","currentColor")}</svg>'
hor2 = leer("marca/final/upv-auto-horizontal.svg"); vb2 = re.search(r'viewBox="([^"]+)"', hor2).group(1)
logo_color = f'<svg viewBox="{vb2}" aria-hidden="true" style="height:var(--base-espacio-6);width:auto">{hor2[hor2.index(">")+1:hor2.rindex("</svg>")].replace("#111111","var(--uso-texto)")}</svg>'
iconos = '<span class="ic"></span><span class="ic"></span><span class="ic"></span>'

frisos = [
 ("A", "Cenefa actual (medios círculos)", "La que tienes ahora: recuerda a un toldo o a un borde de puntilla.", "f-actual"),
 ("B", "Recto con zócalo de azulejos", "Borde recto y, debajo, una fila de azulejos pequeños rojo oscuro/rojo, como el zócalo de una pared valenciana.", "f-zocalo"),
 ("C", "Recto, sin adorno", "Un friso rojo limpio. Lo más sobrio; el azulejo queda solo en las horas.", "f-recto"),
 ("D", "Pieza con esquinas", "El friso es una pieza más: esquinas inferiores redondeadas y separada del borde de la pantalla.", "f-pieza"),
 ("E", "Cabecera blanca con raya roja", "Fondo claro, logo en color (cabeza roja) y una raya roja abajo. El rojo pasa a ser acento.", "f-blanca"),
 ("F", "Recto con trama de azulejo", "Friso rojo con una cuadrícula de juntas muy sutil dentro, como un paño de azulejos rojos.", "f-trama"),
]
limites = [
 ("1", "Seis azulejos (actual)", "Barras rellenas: se lee como progreso, pero no dice qué horas son.", "l-actual"),
 ("2", "Azulejos con el día", "Cada pieza llena lleva el día de esa hora (L, M, J, V); las vacías, un +. Se ve qué tienes y cuánto queda.", "l-dias"),
 ("3", "Cabezas del logo", "Seis puntos: rojos los usados, en hueco los libres, como la cabeza de la u.", "l-puntos"),
 ("4", "Cifra grande", "«4 de 6» grande y una línea fina debajo. Lo más directo.", "l-cifra"),
 ("5", "Lo que queda", "«Te quedan 2 horas» en texto, con dos casillas vacías. Pone el foco en lo que aún puedes añadir.", "l-quedan"),
 ("6", "Semana en miniatura", "Lun-Vie en columnas con tus horas marcadas y el total a la derecha: el límite y el reparto en la semana a la vez.", "l-semana"),
]

def friso_html(clase):
    logo = logo_color if clase == "f-blanca" else logo_blanco
    extra = '<div class="zocalo" aria-hidden="true"></div>' if clase == "f-zocalo" else ""
    return f'<header class="fr {clase}"><div class="fr__barra">{logo}<span class="fr__acc">{iconos}</span></div></header>{extra}<div class="fr__pagina"><h2>Musculación · Campus de Vera</h2><p class="nota">Semana del 14 al 18 de diciembre</p></div>'

def limite_html(clase):
    usados, dias = 4, ["L", "M", "J", "V"]
    if clase == "l-actual":
        cuerpo = '<div class="seg">' + "".join(f'<i class="{"on" if i < usados else ""}"></i>' for i in range(6)) + "</div>"
    elif clase == "l-dias":
        cuerpo = '<div class="seg seg--dias">' + "".join(f'<i class="on">{dias[i]}</i>' if i < usados else '<i>+</i>' for i in range(6)) + "</div>"
    elif clase == "l-puntos":
        cuerpo = '<div class="puntos">' + "".join(f'<i class="{"on" if i < usados else ""}"></i>' for i in range(6)) + "</div>"
    elif clase == "l-cifra":
        cuerpo = '<div class="cifra"><strong>4</strong><span> de 6</span></div><div class="linea"><i style="width:66.6%"></i></div>'
    elif clase == "l-quedan":
        cuerpo = '<p class="quedan"><strong>Te quedan 2 horas</strong></p><div class="seg seg--quedan"><i></i><i></i></div>'
    else:
        cols = {"Lun": 1, "Mar": 1, "Mié": 0, "Jue": 1, "Vie": 1}
        cuerpo = '<div class="mini">' + "".join(f'<span><b class="{"on" if n else ""}"></b><small>{d}</small></span>' for d, n in cols.items()) + '<em>4/6</em></div>'
    return f'<div class="lim"><div class="lim__fila"><span>Musculación</span><span class="nota">4 de 6</span></div>{cuerpo}</div>'

css = """
body{padding:var(--base-espacio-5) var(--base-espacio-4);}
h1{margin-bottom:var(--base-espacio-2)} section.grupo{margin-top:var(--base-espacio-7)}
.rejilla{display:grid;grid-template-columns:repeat(auto-fill,minmax(20rem,1fr));gap:var(--base-espacio-5);margin-top:var(--base-espacio-4)}
.op{border:var(--base-grosor-fino) solid var(--uso-borde);border-radius:var(--base-radio-tarjeta);overflow:hidden;background:var(--uso-fondo)}
.op__pie{padding:var(--base-espacio-4);background:var(--uso-superficie);border-top:var(--base-grosor-fino) solid var(--uso-borde);display:grid;gap:var(--base-espacio-1)}
.op__pie strong{font-size:var(--uso-letra-t3-font-size)}
.letra{display:inline-grid;place-items:center;width:var(--base-espacio-6);height:var(--base-espacio-6);border-radius:var(--base-radio-azulejo);background:var(--uso-texto);color:var(--uso-superficie);font-weight:var(--base-peso-fuerte);margin-right:var(--base-espacio-2)}
.fr{color:var(--componente-navegacion-texto);background:var(--componente-navegacion-fondo);position:relative}
.fr__barra{display:flex;align-items:center;gap:var(--base-espacio-3);padding:var(--base-espacio-3) var(--base-espacio-4);min-height:calc(var(--base-medida-tactil) + var(--base-espacio-3))}
.fr__acc{margin-left:auto;display:flex;gap:var(--base-espacio-3)}
.ic{width:var(--base-espacio-5);height:var(--base-espacio-5);border-radius:var(--base-radio-total);border:var(--base-grosor-grueso) solid currentColor;opacity:.85}
.fr__pagina{padding:var(--base-espacio-6) var(--base-espacio-4) var(--base-espacio-5)}
.f-actual::after{content:"";position:absolute;inset:100% 0 auto;height:var(--base-espacio-3);background:radial-gradient(circle at 50% 0,var(--componente-navegacion-fondo) 60%,transparent 62%) 0 0/var(--base-espacio-5) var(--base-espacio-3) repeat-x}
.zocalo{height:var(--base-espacio-4);background:repeating-linear-gradient(90deg,var(--uso-marco) 0 calc(var(--base-espacio-4) - var(--base-grosor-grueso)),var(--uso-superficie) 0 var(--base-espacio-4),var(--uso-marco-hover) 0 calc(var(--base-espacio-4)*2 - var(--base-grosor-grueso)),var(--uso-superficie) 0 calc(var(--base-espacio-4)*2));border-top:var(--base-grosor-grueso) solid var(--uso-superficie)}
.f-pieza{margin:var(--base-espacio-2) var(--base-espacio-2) 0;border-radius:var(--base-radio-tarjeta)}
.f-blanca{background:var(--uso-superficie);color:var(--uso-texto);border-bottom:var(--base-espacio-1) solid var(--uso-marco)}
.f-trama{background-color:var(--componente-navegacion-fondo);background-image:linear-gradient(var(--uso-marco-hover) var(--base-grosor-fino),transparent 0),linear-gradient(90deg,var(--uso-marco-hover) var(--base-grosor-fino),transparent 0);background-size:var(--base-espacio-6) var(--base-espacio-6)}
.lim{padding:var(--base-espacio-5);background:var(--uso-superficie);display:grid;gap:var(--base-espacio-3);min-height:9rem;align-content:center}
.lim__fila{display:flex;justify-content:space-between}
.seg{display:grid;grid-template-columns:repeat(6,1fr);gap:var(--base-espacio-1)}
.seg i{height:var(--base-espacio-5);border-radius:var(--base-radio-azulejo);background:var(--uso-superficie-suave);border:var(--base-grosor-fino) solid var(--uso-borde)}
.seg i.on{background:var(--uso-en-cola);border-color:var(--uso-en-cola)}
.seg--dias i{height:var(--base-espacio-6);display:grid;place-items:center;font-style:normal;font-weight:var(--base-peso-fuerte);color:var(--uso-texto-suave)}
.seg--dias i.on{color:var(--uso-sobre-en-cola)}
.seg--quedan{grid-template-columns:repeat(6,var(--base-espacio-6))}.seg--quedan i{height:var(--base-espacio-6);border-style:dashed;border-color:var(--uso-borde-control);background:transparent}
.puntos{display:flex;gap:var(--base-espacio-2)}.puntos i{width:var(--base-espacio-5);height:var(--base-espacio-5);border-radius:var(--base-radio-total);border:var(--base-grosor-grueso) solid var(--uso-acento)}.puntos i.on{background:var(--uso-acento)}
.cifra strong{font:var(--uso-letra-t1-font-weight) var(--uso-letra-t1-font-size)/1 var(--uso-letra-t1-font-family);color:var(--uso-acento)}.cifra span{color:var(--uso-texto-suave)}
.linea{height:var(--base-espacio-1);border-radius:var(--base-radio-total);background:var(--uso-superficie-suave)}.linea i{display:block;height:100%;border-radius:inherit;background:var(--uso-acento)}
.quedan{margin:0}
.mini{display:flex;align-items:flex-end;gap:var(--base-espacio-2)}.mini span{display:grid;justify-items:center;gap:var(--base-espacio-1)}
.mini b{width:var(--base-espacio-6);height:var(--base-espacio-6);border-radius:var(--base-radio-azulejo);background:var(--uso-superficie-suave);border:var(--base-grosor-fino) solid var(--uso-borde)}.mini b.on{background:var(--uso-en-cola);border-color:var(--uso-en-cola)}
.mini small{font-size:var(--uso-letra-nota-font-size);color:var(--uso-texto-suave)}.mini em{margin-left:auto;font-style:normal;font-weight:var(--base-peso-fuerte)}
.tema{position:fixed;top:var(--base-espacio-3);right:var(--base-espacio-3)}
"""
cards_f = "".join(f'<article class="op">{friso_html(c)}<div class="op__pie"><strong><span class="letra">{l}</span>{t}</strong><span class="nota">{d}</span></div></article>' for l, t, d, c in frisos)
cards_l = "".join(f'<article class="op">{limite_html(c)}<div class="op__pie"><strong><span class="letra">{l}</span>{t}</strong><span class="nota">{d}</span></div></article>' for l, t, d, c in limites)
html = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>upv-auto · variantes</title>
<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible+Next:wght@400;700&family=Familjen+Grotesk:wght@700&display=swap" rel="stylesheet">
<style>{tok}\n{piezas}\n{css}</style></head><body>
<button class="boton boton--secundario tema" type="button" onclick="document.documentElement.dataset.theme=document.documentElement.dataset.theme==='dark'?'light':'dark'">Claro / oscuro</button>
<h1>Más opciones</h1><p class="nota">Pintadas con los colores y piezas del sistema. Prueba también en oscuro (botón de arriba).</p>
<section class="grupo"><h2>Borde de la cabecera</h2><div class="rejilla">{cards_f}</div></section>
<section class="grupo"><h2>Indicador del límite (4 de 6)</h2><div class="rejilla">{cards_l}</div></section>
</body></html>"""
open(os.path.join(R, "decisiones/variantes-friso-limite.html"), "w", encoding="utf-8").write(html)
print("ok")
