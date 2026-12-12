# upv-auto · Guía de uso de la marca

## La idea
La «u» de upv-auto es una persona con los brazos arriba: ya tiene su hora. La cabeza roja es el único color.

## Piezas
| Archivo | Uso |
|---|---|
| `upv-auto-simbolo.svg` | Símbolo, a partir de 48 px |
| `upv-auto-simbolo-pequeno.svg` | Símbolo por debajo de 48 px (más grueso, cabeza mayor) |
| `upv-auto-cabecera.svg` (y `-white`, `-oscuro`) | Cabecera de la web: la U de marca y «pv-auto» en Familjen Grotesk 700 a formas (`marca/cabecera.py`) |
| `upv-auto-horizontal.svg` | Firma de correo |
| `upv-auto-apilado.svg` | Espacios cuadrados (portada, pantalla de entrada) |
| `upv-auto-logotipo.svg` | Solo el nombre, cuando el símbolo ya está cerca |
| `upv-auto-icono-app.svg` y `web-icons/` | Icono de app, favicon, PWA (`head-snippet.html` trae las etiquetas) |
| `*-oscuro.svg` | Sobre fondos oscuros: u y nombre en blanco, cabeza roja |
| `*-black.svg`, `*-white.svg`, `*-mono-c8102e.svg` | Un solo color (impresión, sellos, bordados) |

## Color
| Nombre | HEX | RGB | Uso |
|---|---|---|---|
| Tinta | #111111 | 17 17 17 | La u y el nombre |
| Rojo | #c8102e | 200 16 46 | Solo la cabeza (y fondos de marca) |
| Blanco | #ffffff | 255 255 255 | Fondo y versión invertida |

El rojo sobre blanco tiene un contraste de 5,9:1. La cabeza nunca cambia a otro color salvo en las versiones de un solo color.

## Espacio libre y tamaño mínimo
- Alrededor del logo, deja como mínimo el ancho de un asta de la u por cada lado.
- Símbolo: mínimo 16 px (con la versión pequeña). Horizontal: mínimo 96 px de ancho.

## Construcción
Un solo grosor de trazo y remates redondos. La u mide 116 de asta a asta con trazo 40 en un lienzo de 256; la cabeza tiene radio 26 y 12 de aire con cada asta. El logotipo usa la misma geometría (minúsculas monolínea, trazo 22, altura x 100). Todo son formas rellenas: no hace falta ninguna fuente.

## No hacer
- No girar, inclinar ni deformar la u.
- No cambiar el color de la cabeza ni añadir más colores.
- No poner el símbolo de color sobre fotos con poco contraste: usa la versión de un color.
- No usar el icono de app (azulejo negro) en versión de un solo color: es para pantallas.
- No usar marcas, escudos ni tipografías de la UPV junto al logo.

## Pendiente
- Búsqueda de marcas registradas antes de usarlo fuera de este proyecto (no se ha hecho).
- Las tarjetas de visita del tablero son una maqueta con datos de ejemplo.
