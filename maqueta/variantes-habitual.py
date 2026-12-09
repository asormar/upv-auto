"""Variantes del aviso del día «habitual» (martes 15) para que no empuje sus horas.

Genera decisiones/variantes-habitual.html: una página con pestañas A/B/C y, en
cada una, la semana en escritorio (1100 px) y en móvil (390 px), con los
estilos reales de la web (sistema/tokens.css + web/src/styles) y sus fuentes.
Las horas se pueden pulsar para meterlas o sacarlas de la cola.
"""

import base64
import html
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESTILOS = RAIZ / "web" / "src" / "styles"
FUENTES = RAIZ / "web" / "node_modules" / "@fontsource"

HORAS = ["07:35", "08:30", "09:30", "10:30", "11:30", "12:30", "13:30", "14:30",
         "15:30", "16:30", "17:30", "18:30", "19:30", "20:30", "21:30"]
DIAS = [("Lun", "lunes", 14), ("Mar", "martes", 15), ("Mié", "miércoles", 16),
        ("Jue", "jueves", 17), ("Vie", "viernes", 18)]
AVISO = "El martes 15 se reserva con normalidad. Ves su horario habitual: sus plazas libres se verán el sábado."


def fuente(familia: str, archivo: str, peso: int) -> str:
    datos = base64.b64encode((FUENTES / familia / "files" / archivo).read_bytes()).decode()
    nombre = "Familjen Grotesk" if "familjen" in familia else "Atkinson Hyperlegible Next"
    return (f"@font-face{{font-family:'{nombre}';font-weight:{peso};font-display:block;"
            f"src:url(data:font/woff2;base64,{datos}) format('woff2');}}")


def css() -> str:
    partes = [
        fuente("familjen-grotesk", "familjen-grotesk-latin-700-normal.woff2", 700),
        fuente("atkinson-hyperlegible-next", "atkinson-hyperlegible-next-latin-400-normal.woff2", 400),
        fuente("atkinson-hyperlegible-next", "atkinson-hyperlegible-next-latin-700-normal.woff2", 700),
        (RAIZ / "sistema" / "tokens.css").read_text(encoding="utf-8"),
    ]
    for nombre in ("base", "semana"):
        partes.append((ESTILOS / f"{nombre}.css").read_text(encoding="utf-8"))
    texto = "\n".join(partes)
    texto = "\n".join(l for l in texto.splitlines() if not l.startswith("@import"))
    return texto + """
body { background: var(--uso-fondo); padding: var(--base-espacio-4); margin: 0; }
.semana-maqueta { display: grid; gap: var(--base-espacio-4); }
.aviso-leyenda { margin: 0; }
/* Botón «i» con globo (variante D) */
.dia__sub, .dia__habitual { display: inline-flex; align-items: center; gap: var(--base-espacio-1); }
.info { position: relative; display: inline-flex; }
.info__boton { width: var(--base-espacio-5); height: var(--base-espacio-5); padding: 0; border-radius: var(--base-radio-total);
  border: 0; background: var(--uso-acento); color: var(--uso-sobre-en-cola); cursor: help;
  font: var(--base-peso-fuerte) var(--uso-letra-nota-font-size)/1 var(--base-fuente-texto); }
.info__boton::after { content: ""; position: absolute; inset: calc(-1 * var(--base-espacio-3)); }
.info__globo { position: absolute; top: calc(100% + var(--base-espacio-2)); right: calc(-1 * var(--base-espacio-2)); z-index: 5;
  width: 15rem; padding: var(--base-espacio-3); border-radius: var(--base-radio-azulejo);
  background: var(--uso-texto); color: var(--uso-superficie); box-shadow: var(--uso-sombra-dialogo);
  font: var(--uso-letra-nota-font-weight) var(--uso-letra-nota-font-size)/var(--uso-letra-nota-line-height) var(--uso-letra-nota-font-family);
  text-align: left; opacity: 0; visibility: hidden; transform: translateY(-4px);
  transition: opacity 150ms ease-out, transform 150ms ease-out, visibility 0s linear 150ms; }
.dia__habitual .info__globo { left: calc(-1 * var(--base-espacio-2)); right: auto; }
.info:hover .info__globo, .info__boton:focus-visible + .info__globo, .info__boton[aria-expanded="true"] + .info__globo {
  opacity: 1; visibility: visible; transform: none; transition-delay: 0s; }
"""


def plazas(dia: int, i: int):
    """Datos inventados pero creíbles: el lunes con plazas, el resto casi lleno."""
    if dia == 0:
        return [31, 26, 6, 9, 8, 3, 12, 15, 20, 18, 4, 2, 7, 11, 22][i]
    if dia == 2 and i == 1:
        return 2
    return 0


def azulejo(dia: int, i: int, hora: str, variante: str) -> str:
    etiqueta = f"{DIAS[dia][1]} {DIAS[dia][2]} a las {hora}"
    datos = f'data-dia="{dia}" data-hora="{hora}"'
    if dia == 1:
        estado = "Plazas el sábado" if variante in "AD" else "Sin plazo abierto"
        return (f'<button class="azulejo" type="button" {datos} aria-label="Añadir a tu cola: {etiqueta}">'
                f'<span class="azulejo__hora">{hora}</span><span class="azulejo__estado">{estado}</span></button>')
    n = plazas(dia, i)
    if n == 0:
        return (f'<button class="azulejo azulejo--lleno azulejo--encolable" type="button" {datos} '
                f'aria-label="Añadir a tu cola: {etiqueta}, lleno ahora mismo">'
                f'<span class="azulejo__hora">{hora}</span><span class="azulejo__estado">Lleno ahora mismo</span></button>')
    pocas = " azulejo--pocas" if n <= 4 else ""
    return (f'<button class="azulejo{pocas}" type="button" {datos} aria-label="Añadir a tu cola: {etiqueta}">'
            f'<span class="azulejo__hora">{hora}</span>'
            f'<span class="azulejo__estado"><i class="azulejo__pip"></i>{n} plaza{"s" if n != 1 else ""}</span></button>')


def info(d: int, donde: str) -> str:
    """Botón «i» con su globo: sale al pasar el ratón o con el foco, y se fija al tocarlo."""
    ident = f"info-{d}-{donde}"
    return (f'<span class="info"><button class="info__boton" type="button" aria-label="Por qué pone habitual" '
            f'aria-describedby="{ident}" aria-expanded="false">i</button>'
            f'<span class="info__globo" role="tooltip" id="{ident}">{AVISO}</span></span>')


def semana(variante: str) -> str:
    chips = "".join(
        f'<button class="dias__dia" type="button" data-chip="{d}"'
        f'{" aria-current=\"true\"" if d == 1 else ""}>{c} {n}</button>'
        for d, (c, _, n) in enumerate(DIAS))
    columnas = []
    for d, (corto, _, num) in enumerate(DIAS):
        sub = "Habitual" if d == 1 else "15 horas"
        titulo_attr = f' title="{html.escape(AVISO)}"' if (d == 1 and variante == "A") else ""
        aviso = f'<p class="aviso aviso--atencion" role="note">{AVISO}</p>' if d == 1 else ""
        tiles = "".join(azulejo(d, i, h, variante) for i, h in enumerate(HORAS))
        if variante == "A":
            # Sin recuadro; en móvil (un día a la vez) una línea corta bajo el selector.
            cuerpo = (f'<p class="nota solo-movil">{AVISO}</p>' if d == 1 else "") + f'<div class="dia__azulejos">{tiles}</div>'
        elif variante == "B":
            cuerpo = f'<div class="dia__azulejos">{tiles}</div>{aviso}'
        elif variante == "D":
            movil = (f'<p class="nota dia__habitual solo-movil">Horario habitual{info(d, "m")}</p>' if d == 1 else "")
            cuerpo = movil + f'<div class="dia__azulejos">{tiles}</div>'
        else:
            cuerpo = f'<div class="dia__azulejos">{tiles}</div>'
        if variante == "D" and d == 1:
            sub_html = f'<span class="nota dia__sub">{sub}{info(d, "e")}</span>'
        else:
            sub_html = f'<span class="nota"{titulo_attr}>{sub}</span>'
        oculto = "" if d == 1 else " data-oculto-movil"
        columnas.append(
            f'<section class="dia" data-dia-col="{d}"{oculto}>'
            f'<h3 class="dia__titulo">{corto} {num}{sub_html}</h3>{cuerpo}</section>')
    leyenda_extra = (f'<p class="nota aviso-leyenda"><strong>Martes 15:</strong> horario habitual; '
                     f'se reserva con normalidad y sus plazas se verán el sábado.</p>') if variante == "C" else ""
    return f"""
<div class="semana-maqueta">
  <nav class="dias solo-movil" aria-label="Días">{chips}</nav>
  <div class="semana">{''.join(columnas)}</div>
  <ul class="leyenda nota"><li><span class="azulejo__pip"></span>Hay plazas</li>
    <li><span class="azulejo__pip" style="background:var(--uso-pocas)"></span>Pocas plazas</li>
    <li><span class="muestra-color" style="background:var(--uso-lleno-fondo)"></span>Lleno o festivo</li>
    <li><span class="muestra-color" style="background:var(--uso-en-cola);border-color:var(--uso-en-cola)"></span>En tu cola</li></ul>
  {leyenda_extra}
</div>"""


SCRIPT_MARCO = """
<script>
document.addEventListener('click', (e) => {
  const chip = e.target.closest('[data-chip]');
  if (chip) {
    const d = chip.dataset.chip;
    document.querySelectorAll('[data-chip]').forEach(c => c === chip ? c.setAttribute('aria-current', 'true') : c.removeAttribute('aria-current'));
    document.querySelectorAll('[data-dia-col]').forEach(s => s.toggleAttribute('data-oculto-movil', s.dataset.diaCol !== d));
    return;
  }
  const ib = e.target.closest('.info__boton');
  document.querySelectorAll('.info__boton[aria-expanded="true"]').forEach(b => { if (b !== ib) b.setAttribute('aria-expanded', 'false'); });
  if (ib) { ib.setAttribute('aria-expanded', ib.getAttribute('aria-expanded') !== 'true'); return; }
  const t = e.target.closest('.azulejo');
  if (!t) return;
  const en = t.classList.toggle('azulejo--en-cola');
  if (en) { t.dataset.antes = t.querySelector('.azulejo__estado').outerHTML;
            t.querySelector('.azulejo__estado').outerHTML = '<span class="azulejo__estado">En tu cola</span>'; }
  else { t.querySelector('.azulejo__estado').outerHTML = t.dataset.antes; }
  t.setAttribute('aria-pressed', en);
});
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') document.querySelectorAll('.info__boton').forEach(b => b.setAttribute('aria-expanded', 'false')); });
</script>"""


def marco(variante: str, estilos: str) -> str:
    return (f'<!doctype html><html lang="es"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width"><style>{estilos}</style></head>'
            f'<body>{semana(variante)}{SCRIPT_MARCO}</body></html>')


VARIANTES = [
    ("D", "Con una «i»", "Tu idea. Las horas del martes dicen «Plazas el sábado» y junto a «Habitual» hay una «i» roja: "
     "al pasar el ratón (o al tocarla en el móvil) sale la explicación. En móvil va encima de las horas, porque allí no se ve el título del día."),
    ("A", "Dentro de cada hora", "Recomendada. Sin recuadro: las horas del martes dicen «Plazas el sábado». "
     "En escritorio la frase completa sale al pasar el ratón por «Habitual»; en móvil, como solo se ve un día, "
     "va en una línea gris encima de las horas."),
    ("B", "Debajo de las horas", "El recuadro de siempre, pero al final de la columna, tras la última hora."),
    ("C", "En la leyenda", "Una línea bajo la leyenda de colores; las horas del martes siguen diciendo «Sin plazo abierto»."),
]


def main() -> None:
    estilos = css()
    marcos = {v: marco(v, estilos) for v, _, _ in VARIANTES}
    pestañas = "".join(
        f'<button type="button" role="tab" data-v="{v}" aria-selected="{str(v == "D").lower()}">{v} · {html.escape(t)}</button>'
        for v, t, _ in VARIANTES)
    descripciones = json.dumps({v: d for v, _, d in VARIANTES}, ensure_ascii=False)
    pagina = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Aviso del martes</title>
<style>
:root {{ --fondo:#f4f5f8; --texto:#111215; --suave:#5b6070; --borde:#d9dce3; --acento:#c8102e; --tarjeta:#fff; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --fondo:#14151a; --texto:#f2f3f5; --suave:#a5aab8; --borde:#30333d; --tarjeta:#1c1e24; }} }}
:root[data-theme="dark"] {{ --fondo:#14151a; --texto:#f2f3f5; --suave:#a5aab8; --borde:#30333d; --tarjeta:#1c1e24; }}
body {{ margin:0; padding:24px 16px 48px; background:var(--fondo); color:var(--texto); font:16px/1.5 system-ui, sans-serif; }}
h1 {{ font-size:22px; margin:0 0 4px; }} p {{ margin:0 0 16px; color:var(--suave); max-width:70ch; }}
[role=tablist] {{ display:flex; flex-wrap:wrap; gap:8px; margin:0 0 12px; }}
[role=tab] {{ font:inherit; padding:8px 14px; border-radius:999px; border:1px solid var(--borde); background:var(--tarjeta); color:var(--texto); cursor:pointer; min-height:44px; }}
[role=tab][aria-selected=true] {{ background:var(--texto); color:var(--fondo); border-color:var(--texto); }}
.vistas {{ display:flex; flex-wrap:wrap; gap:24px; align-items:flex-start; }}
figure {{ margin:0; max-width:100%; }} figcaption {{ font-size:13px; color:var(--suave); margin-bottom:6px; }}
iframe {{ border:1px solid var(--borde); border-radius:12px; background:#fff; height:760px; max-width:100%; }}
#escritorio {{ width:1100px; }} #movil {{ width:390px; }}
</style></head><body>
<h1>Aviso del martes 15: tres formas</h1>
<p>La semana que se reserva es del 14 al 18; el martes 15 es normal y la UPV aún no enseña sus plazas. Pulsa las horas para meterlas en tu cola y, en móvil, cambia de día con las pastillas de arriba.</p>
<div role="tablist" aria-label="Variantes">{pestañas}</div>
<p id="desc"></p>
<div class="vistas">
  <figure><figcaption>Escritorio (1100 px)</figcaption><iframe id="escritorio" title="Escritorio"></iframe></figure>
  <figure><figcaption>Móvil (390 px)</figcaption><iframe id="movil" title="Móvil"></iframe></figure>
</div>
<script>
const MARCOS = {json.dumps(marcos, ensure_ascii=False).replace("</", "<" + chr(92) + "/")};
const DESC = {descripciones};
function ver(v) {{
  document.querySelectorAll('[role=tab]').forEach(b => b.setAttribute('aria-selected', b.dataset.v === v));
  document.getElementById('desc').textContent = DESC[v];
  document.getElementById('escritorio').srcdoc = MARCOS[v];
  document.getElementById('movil').srcdoc = MARCOS[v];
}}
document.querySelectorAll('[role=tab]').forEach(b => b.addEventListener('click', () => ver(b.dataset.v)));
ver('D');
</script>
</body></html>"""
    salida = RAIZ / "decisiones" / "variantes-habitual.html"
    salida.write_text(pagina, encoding="utf-8")
    print(salida)


if __name__ == "__main__":
    main()
