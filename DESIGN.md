---
version: alpha
name: "upv-auto"
description: "Reserva sola tus horas de musculación de la UPV: la semana como un paño de azulejos, en rojo"
# Generado por tokens-design.py desde tokens.json. No editar a mano: cambia los tokens o el cuerpo y vuelve a generar.
colors:
  fondo: "#f4f6f9"
  superficie: "#ffffff"
  superficie-suave: "#e9edf3"
  texto: "#111111"
  texto-suave: "#4a5466"
  borde: "#d6dde7"
  borde-control: "#626d7e"
  marco: "#c8102e"
  marco-hover: "#a20c25"
  sobre-marco: "#ffffff"
  acento: "#c8102e"
  acento-hover: "#a20c25"
  sobre-acento: "#ffffff"
  foco: "#c8102e"
  en-cola: "#c8102e"
  sobre-en-cola: "#ffffff"
  plazas: "#2a7447"
  pocas: "#4a5466"
  lleno-fondo: "#626d7e"
  lleno-texto: "#ffffff"
  error: "#a20c25"
  error-fondo: "#fde8eb"
  exito: "#2a7447"
  exito-fondo: "#e3f2e8"
  aviso: "#4a5466"
  aviso-fondo: "#e9edf3"
  desactivado-fondo: "#e9edf3"
  desactivado-texto: "#626d7e"
  fondo-oscuro: "#0e1116"
  superficie-oscuro: "#151920"
  superficie-suave-oscuro: "#1b2029"
  texto-oscuro: "#e9edf3"
  texto-suave-oscuro: "#b7c1cf"
  borde-oscuro: "#353d4c"
  borde-control-oscuro: "#8a95a6"
  marco-oscuro: "#7a091c"
  marco-hover-oscuro: "#a20c25"
  sobre-marco-oscuro: "#ffffff"
  acento-oscuro: "#ff8fa0"
  acento-hover-oscuro: "#f9c4cc"
  sobre-acento-oscuro: "#3d0610"
  foco-oscuro: "#ff8fa0"
  en-cola-oscuro: "#c8102e"
  sobre-en-cola-oscuro: "#ffffff"
  plazas-oscuro: "#86d0a0"
  pocas-oscuro: "#b7c1cf"
  lleno-fondo-oscuro: "#353d4c"
  lleno-texto-oscuro: "#e9edf3"
  error-oscuro: "#ff8fa0"
  error-fondo-oscuro: "#3d0610"
  exito-oscuro: "#86d0a0"
  exito-fondo-oscuro: "#0e2a19"
  aviso-oscuro: "#b7c1cf"
  aviso-fondo-oscuro: "#1b2029"
  desactivado-fondo-oscuro: "#232933"
  desactivado-texto-oscuro: "#8a95a6"
typography:
  t1:
    fontFamily: "'Familjen Grotesk', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: 2.125rem
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: -0.6px
  t2:
    fontFamily: "'Familjen Grotesk', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: 1.375rem
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: -0.2px
  t3:
    fontFamily: "'Atkinson Hyperlegible Next', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: 1.0625rem
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: 0px
  cuerpo:
    fontFamily: "'Atkinson Hyperlegible Next', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: 0.9375rem
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: 0px
  nota:
    fontFamily: "'Atkinson Hyperlegible Next', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: 0.8125rem
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: 0px
  boton:
    fontFamily: "'Atkinson Hyperlegible Next', system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: 0.9375rem
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: 0px
spacing:
  "1": 0.25rem
  "2": 0.5rem
  "3": 0.75rem
  "4": 1rem
  "5": 1.25rem
  "6": 2rem
  "7": 2.5rem
rounded:
  azulejo: 6px
  control: 10px
  tarjeta: 16px
  total: 999px
components:
  foco:
    color: "{colors.foco}"
    grosor: 2px
    separacion: 2px
  boton-primario:
    backgroundColor: "{colors.acento}"
    textColor: "{colors.sobre-acento}"
    borderColor: "{colors.acento}"
    rounded: "{rounded.total}"
    padding: "0.5rem 1.25rem"
    height: 2.75rem
  boton-primario-hover:
    backgroundColor: "{colors.acento-hover}"
    textColor: "{colors.sobre-acento}"
  boton-secundario:
    backgroundColor: "{colors.superficie}"
    textColor: "{colors.texto}"
    borderColor: "{colors.borde-control}"
    rounded: "{rounded.total}"
    padding: "0.5rem 1.25rem"
    height: 2.75rem
  boton-secundario-hover:
    backgroundColor: "{colors.superficie-suave}"
    textColor: "{colors.texto}"
  boton-desactivado:
    backgroundColor: "{colors.desactivado-fondo}"
    textColor: "{colors.desactivado-texto}"
    borderColor: "{colors.desactivado-fondo}"
    rounded: "{rounded.total}"
    padding: "0.5rem 1.25rem"
    height: 2.75rem
  campo:
    backgroundColor: "{colors.superficie}"
    textColor: "{colors.texto}"
    borderColor: "{colors.borde-control}"
    rounded: "{rounded.control}"
    padding: "0px 0.75rem"
    height: 2.75rem
  campo-error:
    backgroundColor: "{colors.superficie}"
    textColor: "{colors.error}"
    borderColor: "{colors.error}"
  campo-ayuda:
    backgroundColor: "{colors.superficie}"
    textColor: "{colors.texto-suave}"
  tarjeta:
    backgroundColor: "{colors.superficie}"
    textColor: "{colors.texto}"
    borderColor: "{colors.borde}"
    rounded: "{rounded.tarjeta}"
    padding: "{spacing.5}"
    shadow: "0px 1px 3px 0px rgb(17 18 21 / 0.1)"
  aviso-info:
    backgroundColor: "{colors.superficie-suave}"
    textColor: "{colors.texto}"
    rounded: "{rounded.control}"
    padding: "{spacing.4}"
    marca: "{colors.acento}"
  aviso-exito:
    backgroundColor: "{colors.exito-fondo}"
    textColor: "{colors.texto}"
    rounded: "{rounded.control}"
    padding: "{spacing.4}"
    marca: "{colors.exito}"
  aviso-atencion:
    backgroundColor: "{colors.aviso-fondo}"
    textColor: "{colors.texto}"
    rounded: "{rounded.control}"
    padding: "{spacing.4}"
    marca: "{colors.aviso}"
  aviso-error:
    backgroundColor: "{colors.error-fondo}"
    textColor: "{colors.texto}"
    rounded: "{rounded.control}"
    padding: "{spacing.4}"
    marca: "{colors.error}"
  navegacion:
    backgroundColor: "{colors.marco}"
    textColor: "{colors.sobre-marco}"
    borderColor: "{colors.marco}"
    height: 2.75rem
  navegacion-activo:
    backgroundColor: "{colors.marco}"
    textColor: "{colors.sobre-marco}"
  navegacion-hover:
    backgroundColor: "{colors.marco-hover}"
    textColor: "{colors.sobre-marco}"
  azulejo-libre:
    backgroundColor: "{colors.superficie}"
    textColor: "{colors.texto}"
    borderColor: "{colors.borde}"
    rounded: "{rounded.azulejo}"
    padding: "0px 0.75rem"
    height: 3.625rem
    duracion: 90ms
    marca: "{colors.plazas}"
  azulejo-pocas:
    rounded: "{rounded.azulejo}"
    padding: "0px 0.75rem"
    height: 3.625rem
    duracion: 90ms
    marca: "{colors.pocas}"
  azulejo-lleno:
    backgroundColor: "{colors.lleno-fondo}"
    textColor: "{colors.lleno-texto}"
    borderColor: "{colors.lleno-fondo}"
    rounded: "{rounded.azulejo}"
    padding: "0px 0.75rem"
    height: 3.625rem
    duracion: 90ms
  azulejo-en-cola:
    backgroundColor: "{colors.en-cola}"
    textColor: "{colors.sobre-en-cola}"
    borderColor: "{colors.en-cola}"
    rounded: "{rounded.azulejo}"
    padding: "0px 0.75rem"
    height: 3.625rem
    duracion: 90ms
---

## Mundo
Azulejo valenciano en rojo (parada 1, 2026-12-09). La semana es un paño de azulejos: cada hora es una pieza; las tuyas salen esmaltadas en rojo y numeradas por orden. El rojo viene de la cabeza del logo («la u que celebra»), no de la marca de la UPV, que no se usa.

## Color
Estrategia comprometida en el marco: la cabecera es un friso rojo a todo el ancho, con el borde recto (opción C de la parada 2); el resto es esmalte blanco frío (no crema). Dos tintas de estado (rojo y verde) y dos grises, siempre con el mismo significado y nunca decorativas:
- **rojo** = en tu cola (azulejo esmaltado) y acciones;
- **verde hoja** = hay plazas;
- **gris de junta** = pocas plazas y avisos (opción E de la parada 2: sin un color más);
- **gris medio con texto blanco** = lleno, cerrado o festivo (opción E: la pieza se ve ocupada).

Los textos de estado nunca dependen solo del color: el azulejo lleva su palabra («Lleno», «3 plazas», «En tu cola»).

## Tipografía
Familjen Grotesk para títulos (t1 y t2) y Atkinson Hyperlegible Next para todo lo demás: legible a tamaño pequeño en el móvil, cifras tabulares en horas y cuentas. Cinco tallas (34, 22, 17, 15 y 13 px) y nada entre medias. La monoespaciada del sistema solo se usa para fragmentos de código o comandos.

## Forma
Azulejo de 6 px de radio para las horas, 10 px para controles y avisos, 16 px para tarjetas, píldora para botones. Una sola elevación por capa: las tarjetas llevan borde fino; solo los diálogos llevan sombra.

## Movimiento
El azulejo se asienta en dos pasos secos de 90 ms al añadirlo o quitarlo (`steps(2)`), sin rebotes. Lo demás, transiciones de 180 ms con salida rápida. Con `prefers-reduced-motion`, nada se mueve.

## Móvil primero
A 390 px un día ocupa la pantalla y el siguiente está a un deslizamiento; la barra inferior lleva el número de reservas, la cuenta atrás y «Actualizar». A partir de 900 px se ve la semana entera (cinco columnas) con el panel de la cola a la derecha.
