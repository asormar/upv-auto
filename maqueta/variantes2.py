"""Segunda tanda de variantes del indicador de límite (el usuario pidió más opciones)."""
import os, re, importlib.util
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("v1", os.path.join(R, "maqueta/variantes.py"))
leer = lambda p: open(os.path.join(R, p), encoding="utf-8").read()
tok = leer("sistema/tokens.css")
piezas = "\n".join(re.findall(r"```css\n(.*?)```", leer("sistema/piezas.md"), re.S))
cola = [("Lun", "18:30"), ("Mar", "13:30"), ("Jue", "18:30"), ("Vie", "09:30")]

def caja(cuerpo, cabecera=True):
    cab = '<div class="lim__fila"><span>Musculación</span><span class="nota">4 de 6</span></div>' if cabecera else ""
    return f'<div class="lim">{cab}{cuerpo}</div>'

ops = []
# 7 · Barra con discos: la barra de pesas cargada con 4 de 6 discos.
discos = "".join(f'<i class="{"on" if i < 4 else ""}"></i>' for i in range(3))
discos_d = "".join(f'<i class="{"on" if i < 1 else ""}"></i>' for i in range(3))
ops.append(("7", "Barra con discos", "Una barra de pesas: cada hora en tu cola es un disco cargado; los huecos, discos que faltan. Lleno = barra cargada.",
  caja(f'<div class="barra"><span class="discos discos--izq">{"".join(f"<i class=\"on\"></i>" for _ in range(2))}<i></i></span><span class="barra__eje"></span><span class="discos">{"".join(f"<i class=\"on\"></i>" for _ in range(2))}<i></i></span></div>')))
# 8 · Piezas con la hora
ops.append(("8", "Piezas con la hora", "Cada pieza llena lleva su día y hora; las vacías dicen «Libre». Es casi la cola resumida.",
  caja('<div class="horas">' + "".join(f'<span class="on"><b>{d}</b>{h}</span>' for d, h in cola) + '<span>Libre</span><span>Libre</span></div>')))
# 9 · Paño 3×2
ops.append(("9", "Paño de 3×2", "Seis azulejos en un pequeño paño cuadrado, como la pieza del logo. Se llena de arriba abajo.",
  caja('<div class="pano">' + "".join(f'<i class="{"on" if i < 4 else ""}">{cola[i][0][0] if i < 4 else ""}</i>' for i in range(6)) + '</div><p class="nota">Te quedan 2</p>')))
# 10 · La u que se llena
ops.append(("10", "La u que se llena", "El símbolo del logo hace de vaso: se llena de rojo según las horas que tienes (4 de 6).",
  caja('<div class="uvaso"><svg viewBox="0 0 256 256" aria-hidden="true"><defs><clipPath id="cu"><path d="M50 55L50 139A20 20 0 0 0 90 139L90 55A20 20 0 0 0 50 55ZM166 55L166 139A20 20 0 0 0 206 139L206 55A20 20 0 0 0 166 55ZM50 139A78 78 0 0 0 206 139L166 139A38 38 0 0 1 90 139Z"/></clipPath></defs>'
       '<path fill="var(--uso-superficie-suave)" stroke="var(--uso-borde-control)" stroke-width="3" d="M50 55L50 139A20 20 0 0 0 90 139L90 55A20 20 0 0 0 50 55ZM166 55L166 139A20 20 0 0 0 206 139L206 55A20 20 0 0 0 166 55ZM50 139A78 78 0 0 0 206 139L166 139A38 38 0 0 1 90 139Z"/>'
       '<rect clip-path="url(#cu)" x="0" y="112" width="256" height="160" fill="var(--uso-en-cola)"/><circle cx="128" cy="95" r="26" fill="var(--uso-texto)"/></svg>'
       '<div><strong class="grande">4 de 6</strong><p class="nota">Te quedan 2 horas</p></div></div>', cabecera=False)))
# 11 · Frase con fichas
ops.append(("11", "Frase con fichas", "Una sola línea de texto con las fichas dentro: se lee como una frase, sin gráfico aparte.",
  caja('<p class="frase">Tienes <span class="ficha on">4</span> de <span class="ficha">6</span> horas · te quedan <strong>2</strong></p>', cabecera=False)))
# 12 · Lista de huecos
ops.append(("12", "Seis huecos en lista", "Seis renglones fijos: cuatro con tu hora y dos vacíos que invitan a elegir. Ocupa más alto, pero sustituye a la cola.",
  caja('<ol class="huecos">' + "".join(f'<li class="on"><span>{i+1}</span>{d} · {h}</li>' for i, (d, h) in enumerate(cola)) + '<li><span>5</span>Libre</li><li><span>6</span>Libre</li></ol>')))

css = leer("maqueta/variantes.py")
base_css = css[css.index('css = """') + 9: css.index('"""', css.index('css = """') + 9)]
css2 = """
.barra{display:flex;align-items:center;justify-content:center;gap:0;padding:var(--base-espacio-3) 0}
.barra__eje{height:var(--base-espacio-2);flex:1;max-width:8rem;background:var(--uso-borde-control);border-radius:var(--base-radio-total)}
.discos{display:flex;align-items:center;gap:var(--base-espacio-1)}.discos--izq{flex-direction:row-reverse}
.discos i{width:var(--base-espacio-4);height:calc(var(--base-espacio-7)*1.4);border-radius:var(--base-radio-azulejo);background:transparent;border:var(--base-grosor-grueso) dashed var(--uso-borde-control)}
.discos i.on{background:var(--uso-en-cola);border:var(--base-grosor-grueso) solid var(--uso-en-cola)}
.horas{display:grid;grid-template-columns:repeat(3,1fr);gap:var(--base-espacio-2)}
.horas span{display:grid;place-items:center;min-height:var(--base-medida-tactil);border-radius:var(--base-radio-azulejo);border:var(--base-grosor-fino) dashed var(--uso-borde-control);color:var(--uso-texto-suave);font-size:var(--uso-letra-nota-font-size)}
.horas span.on{border:var(--base-grosor-fino) solid var(--uso-en-cola);background:var(--uso-en-cola);color:var(--uso-sobre-en-cola);font-weight:var(--base-peso-fuerte)}
.horas b{font-weight:var(--base-peso-normal);margin-right:var(--base-espacio-1)}
.pano{display:grid;grid-template-columns:repeat(3,var(--base-espacio-7));gap:var(--base-grosor-grueso);padding:var(--base-grosor-grueso);background:var(--uso-borde);border-radius:var(--base-radio-control);width:max-content}
.pano i{height:var(--base-espacio-7);display:grid;place-items:center;background:var(--uso-superficie);border-radius:var(--base-grosor-grueso);font-style:normal;font-weight:var(--base-peso-fuerte)}
.pano i.on{background:var(--uso-en-cola);color:var(--uso-sobre-en-cola)}
.uvaso{display:flex;align-items:center;gap:var(--base-espacio-4)}.uvaso svg{width:calc(var(--base-espacio-7)*2);height:auto}
.grande{font:var(--uso-letra-t1-font-weight) var(--uso-letra-t1-font-size)/var(--uso-letra-t1-line-height) var(--uso-letra-t1-font-family)}
.frase{margin:0;font-size:var(--uso-letra-t3-font-size);line-height:2}
.ficha{display:inline-grid;place-items:center;min-width:var(--base-espacio-6);height:var(--base-espacio-6);padding:0 var(--base-espacio-1);border-radius:var(--base-radio-azulejo);border:var(--base-grosor-fino) solid var(--uso-borde-control);font-weight:var(--base-peso-fuerte)}
.ficha.on{background:var(--uso-en-cola);border-color:var(--uso-en-cola);color:var(--uso-sobre-en-cola)}
.huecos{list-style:none;margin:0;padding:0;display:grid;gap:var(--base-espacio-1)}
.huecos li{display:flex;align-items:center;gap:var(--base-espacio-3);min-height:var(--base-espacio-6);color:var(--uso-texto-suave)}
.huecos li span{display:grid;place-items:center;width:var(--base-espacio-5);height:var(--base-espacio-5);border-radius:var(--base-radio-azulejo);border:var(--base-grosor-fino) dashed var(--uso-borde-control);font-size:var(--uso-letra-nota-font-size)}
.huecos li.on{color:var(--uso-texto);font-weight:var(--base-peso-fuerte)}.huecos li.on span{background:var(--uso-en-cola);border:var(--base-grosor-fino) solid var(--uso-en-cola);color:var(--uso-sobre-en-cola)}
"""
cards = "".join(f'<article class="op">{c}<div class="op__pie"><strong><span class="letra">{l}</span>{t}</strong><span class="nota">{d}</span></div></article>' for l, t, d, c in ops)
html = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>upv-auto · límite, más opciones</title>
<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible+Next:wght@400;700&family=Familjen+Grotesk:wght@700&display=swap" rel="stylesheet">
<style>{tok}\n{piezas}\n{base_css}\n{css2}</style></head><body>
<button class="boton boton--secundario tema" type="button" onclick="document.documentElement.dataset.theme=document.documentElement.dataset.theme==='dark'?'light':'dark'">Claro / oscuro</button>
<h1>Indicador del límite: más opciones</h1><p class="nota">Ejemplo: 4 horas en tu cola de 6 posibles. Siguen valiendo las anteriores (1-6).</p>
<section class="grupo"><div class="rejilla">{cards}</div></section></body></html>"""
open(os.path.join(R, "decisiones/variantes-limite-2.html"), "w", encoding="utf-8").write(html)
print("ok")
