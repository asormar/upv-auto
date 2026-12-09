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
