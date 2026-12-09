"""Genera sistema/tokens.json (DTCG 2025.10) de upv-auto desde valores hex legibles.

Dirección: azulejo valenciano en rojo (parada 1, LOG T18) y logo «u que celebra» (LOG T24).
Uso: python sistema/generar-tokens.py
"""
import json, os

def c(h):
    h = h.lstrip("#")
    comps = [round(int(h[i:i+2], 16) / 255, 4) for i in (0, 2, 4)]
    return {"$value": {"colorSpace": "srgb", "components": comps, "hex": "#" + h.lower()}}

def ramp(d): return {k: c(v) for k, v in d.items()}
def dim(v, u): return {"$value": {"value": v, "unit": u}}
def ref(p, dark=None):
    o = {"$value": "{" + p + "}"}
    if dark: o["$extensions"] = {"ia-config.modos": {"oscuro": "{" + dark + "}"}}
    return o
def shadow(alpha, y, blur):
    return {"$value": {"color": {"colorSpace": "srgb", "components": [0.0667, 0.0706, 0.0824], "alpha": alpha, "hex": "#111215"},
            "offsetX": {"value": 0, "unit": "px"}, "offsetY": {"value": y, "unit": "px"}, "blur": {"value": blur, "unit": "px"}, "spread": {"value": 0, "unit": "px"}}}

base = {
  "color": {"$type": "color",
    # Esmalte blanco frío y grises de junta (no crema).
    "esmalte": ramp({"0": "#ffffff", "50": "#f4f6f9", "100": "#e9edf3", "200": "#d6dde7", "300": "#b7c1cf",
                     "400": "#8a95a6", "500": "#626d7e", "600": "#4a5466", "700": "#353d4c", "800": "#232933",
                     "850": "#1b2029", "900": "#151920", "950": "#0e1116"}),
    # Rojo de la marca: la cabeza del logo y el azulejo esmaltado de «en tu cola».
    "rojo": ramp({"100": "#fde8eb", "200": "#f9c4cc", "300": "#ff8fa0", "700": "#c8102e", "800": "#a20c25", "900": "#7a091c", "950": "#3d0610"}),
    # Verde hoja: hay plazas.
    "hoja": ramp({"100": "#e3f2e8", "300": "#86d0a0", "700": "#2a7447", "950": "#0e2a19"}),
    # Ocre azafrán: pocas plazas / avisos.
    "azafran": ramp({"100": "#fdf1d6", "300": "#f2c25c", "500": "#d99a1e", "700": "#7f5300", "950": "#33240a"}),
    # Barro sin esmaltar: lleno, cerrado, festivo.
    "barro": ramp({"100": "#efe8e0", "200": "#e2d7ca", "600": "#6b5d50", "700": "#55493e", "900": "#2b241e"}),
    "tinta": ramp({"900": "#111111"}),
  },
  "fuente": {"$type": "fontFamily",
    "texto": {"$value": ["Atkinson Hyperlegible Next", "system-ui", "-apple-system", "Segoe UI", "sans-serif"]},
    "titulos": {"$value": ["Familjen Grotesk", "system-ui", "-apple-system", "Segoe UI", "sans-serif"]},
    # Solo para fragmentos de código o comandos (p. ej. «--demo» en el aviso de datos de ejemplo).
    "codigo": {"$value": ["ui-monospace", "Cascadia Mono", "SFMono-Regular", "Consolas", "monospace"]},
  },
  "peso": {"$type": "fontWeight", "normal": {"$value": 400}, "medio": {"$value": 500}, "fuerte": {"$value": 700}},
  # Cinco tallas y nada entre medias (raise de la parada 1).
  "talla": {"$type": "dimension", "t5": dim(0.8125, "rem"), "t4": dim(0.9375, "rem"), "t3": dim(1.0625, "rem"), "t2": dim(1.375, "rem"), "t1": dim(2.125, "rem")},
  # Un tracking por talla de titular (DTCG no admite em).
  "tracking": {"$type": "dimension", "normal": dim(0, "px"), "t2": dim(-0.2, "px"), "t1": dim(-0.6, "px")},
  "interlineado": {"$type": "number", "titulo": {"$value": 1.15}, "texto": {"$value": 1.5}},
  "espacio": {"$type": "dimension", "1": dim(0.25, "rem"), "2": dim(0.5, "rem"), "3": dim(0.75, "rem"), "4": dim(1, "rem"), "5": dim(1.25, "rem"), "6": dim(2, "rem"), "7": dim(2.5, "rem")},
  "radio": {"$type": "dimension", "azulejo": dim(6, "px"), "control": dim(10, "px"), "tarjeta": dim(16, "px"), "total": dim(999, "px")},
  "grosor": {"$type": "dimension", "fino": dim(1, "px"), "grueso": dim(2, "px")},
  "medida": {"$type": "dimension", "tactil": dim(2.75, "rem"), "azulejo": dim(3.625, "rem"), "lectura": dim(40, "rem")},
  # El azulejo se asienta en dos pasos secos de 90 ms (raise de la parada 1); el resto, salida rápida.
  "duracion": {"$type": "duration", "asiento": dim(90, "ms"), "normal": dim(180, "ms")},
  "curva": {"$type": "cubicBezier", "salida": {"$value": [0.2, 0, 0, 1]}},
  "sombra": {"$type": "shadow", "baja": shadow(0.10, 1, 3), "baja-oscura": shadow(0.5, 1, 3), "media": shadow(0.14, 8, 24), "media-oscura": shadow(0.55, 8, 24)},
}

E, R, H, A, B = "base.color.esmalte", "base.color.rojo", "base.color.hoja", "base.color.azafran", "base.color.barro"
uso = {
  "$description": "Semánticos. Única capa que cambia en modo oscuro.",
  "$type": "color",
  "fondo": ref(f"{E}.50", f"{E}.950"),
  "superficie": ref(f"{E}.0", f"{E}.900"),
  "superficie-suave": ref(f"{E}.100", f"{E}.850"),
  "texto": ref("base.color.tinta.900", f"{E}.100"),
  "texto-suave": ref(f"{E}.600", f"{E}.300"),
  "borde": ref(f"{E}.200", f"{E}.700"),
  "borde-control": ref(f"{E}.500", f"{E}.400"),
  "marco": ref(f"{R}.700", f"{R}.900"),
  "marco-hover": ref(f"{R}.800", f"{R}.800"),
  "sobre-marco": ref(f"{E}.0", f"{E}.0"),
  "acento": ref(f"{R}.700", f"{R}.300"),
  "acento-hover": ref(f"{R}.800", f"{R}.200"),
  "sobre-acento": ref(f"{E}.0", f"{R}.950"),
  "foco": ref(f"{R}.700", f"{R}.300"),
  "en-cola": ref(f"{R}.700", f"{R}.700"),
  "sobre-en-cola": ref(f"{E}.0", f"{E}.0"),
  "plazas": ref(f"{H}.700", f"{H}.300"),
  "pocas": ref(f"{A}.700", f"{A}.300"),
  "lleno-fondo": ref(f"{B}.100", f"{B}.900"),
  "lleno-texto": ref(f"{B}.700", f"{B}.200"),
  "error": ref(f"{R}.800", f"{R}.300"),
  "error-fondo": ref(f"{R}.100", f"{R}.950"),
  "exito": ref(f"{H}.700", f"{H}.300"),
  "exito-fondo": ref(f"{H}.100", f"{H}.950"),
  "aviso": ref(f"{A}.700", f"{A}.300"),
  "aviso-fondo": ref(f"{A}.100", f"{A}.950"),
  "desactivado-fondo": ref(f"{E}.100", f"{E}.800"),
  "desactivado-texto": ref(f"{E}.500", f"{E}.400"),
  "sombra": {"$type": "shadow",
    "tarjeta": ref("base.sombra.baja", "base.sombra.baja-oscura"),
    "dialogo": ref("base.sombra.media", "base.sombra.media-oscura")},
  "letra": {"$type": "typography",
    "t1": {"$value": {"fontFamily": "{base.fuente.titulos}", "fontSize": "{base.talla.t1}", "fontWeight": "{base.peso.fuerte}", "letterSpacing": "{base.tracking.t1}", "lineHeight": "{base.interlineado.titulo}"}},
    "t2": {"$value": {"fontFamily": "{base.fuente.titulos}", "fontSize": "{base.talla.t2}", "fontWeight": "{base.peso.fuerte}", "letterSpacing": "{base.tracking.t2}", "lineHeight": "{base.interlineado.titulo}"}},
    "t3": {"$value": {"fontFamily": "{base.fuente.texto}", "fontSize": "{base.talla.t3}", "fontWeight": "{base.peso.fuerte}", "letterSpacing": "{base.tracking.normal}", "lineHeight": "{base.interlineado.titulo}"}},
    "cuerpo": {"$value": {"fontFamily": "{base.fuente.texto}", "fontSize": "{base.talla.t4}", "fontWeight": "{base.peso.normal}", "letterSpacing": "{base.tracking.normal}", "lineHeight": "{base.interlineado.texto}"}},
    "nota": {"$value": {"fontFamily": "{base.fuente.texto}", "fontSize": "{base.talla.t5}", "fontWeight": "{base.peso.normal}", "letterSpacing": "{base.tracking.normal}", "lineHeight": "{base.interlineado.texto}"}},
    "boton": {"$value": {"fontFamily": "{base.fuente.texto}", "fontSize": "{base.talla.t4}", "fontWeight": "{base.peso.fuerte}", "letterSpacing": "{base.tracking.normal}", "lineHeight": "{base.interlineado.titulo}"}}},
}

def r(p): return {"$value": "{" + p + "}"}
componente = {
  "foco": {"color": r("uso.foco"), "grosor": r("base.grosor.grueso"), "separacion": r("base.grosor.grueso")},
  "boton": {"radio": r("base.radio.total"), "alto-minimo": r("base.medida.tactil"), "relleno-x": r("base.espacio.5"), "relleno-y": r("base.espacio.2"),
    "primario": {"fondo": r("uso.acento"), "fondo-hover": r("uso.acento-hover"), "texto": r("uso.sobre-acento"), "borde": r("uso.acento")},
    "secundario": {"fondo": r("uso.superficie"), "fondo-hover": r("uso.superficie-suave"), "texto": r("uso.texto"), "borde": r("uso.borde-control")},
    "desactivado": {"fondo": r("uso.desactivado-fondo"), "texto": r("uso.desactivado-texto"), "borde": r("uso.desactivado-fondo")}},
  "campo": {"fondo": r("uso.superficie"), "texto": r("uso.texto"), "borde": r("uso.borde-control"), "borde-error": r("uso.error"), "texto-error": r("uso.error"),
    "texto-ayuda": r("uso.texto-suave"), "radio": r("base.radio.control"), "alto-minimo": r("base.medida.tactil"), "relleno-x": r("base.espacio.3")},
  "tarjeta": {"fondo": r("uso.superficie"), "texto": r("uso.texto"), "borde": r("uso.borde"), "radio": r("base.radio.tarjeta"), "relleno": r("base.espacio.5"), "sombra": r("uso.sombra.tarjeta")},
  "aviso": {"texto": r("uso.texto"), "radio": r("base.radio.control"), "relleno": r("base.espacio.4"),
    "info": {"fondo": r("uso.superficie-suave"), "marca": r("uso.acento")},
    "exito": {"fondo": r("uso.exito-fondo"), "marca": r("uso.exito")},
    "atencion": {"fondo": r("uso.aviso-fondo"), "marca": r("uso.aviso")},
    "error": {"fondo": r("uso.error-fondo"), "marca": r("uso.error")}},
  "navegacion": {"fondo": r("uso.marco"), "texto": r("uso.sobre-marco"), "texto-activo": r("uso.sobre-marco"), "fondo-hover": r("uso.marco-hover"), "borde": r("uso.marco"), "alto-minimo": r("base.medida.tactil")},
  "azulejo": {"radio": r("base.radio.azulejo"), "alto": r("base.medida.azulejo"), "relleno-x": r("base.espacio.3"),
    "libre": {"fondo": r("uso.superficie"), "borde": r("uso.borde"), "texto": r("uso.texto"), "marca": r("uso.plazas")},
    "pocas": {"marca": r("uso.pocas")},
    "lleno": {"fondo": r("uso.lleno-fondo"), "borde": r("uso.lleno-fondo"), "texto": r("uso.lleno-texto")},
    "en-cola": {"fondo": r("uso.en-cola"), "borde": r("uso.en-cola"), "texto": r("uso.sobre-en-cola")},
    "duracion": r("base.duracion.asiento")},
}

doc = {"$description": "upv-auto · tokens DTCG 2025.10 en tres capas (base -> uso -> componente). Generado por sistema/generar-tokens.py; no se edita a mano.",
       "base": base, "uso": uso, "componente": componente}
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tokens.json")
json.dump(doc, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("escrito", out)
