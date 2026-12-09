# Reglamento del sistema de diseño de upv-auto

Pensado para leerse una vez y aplicar el sistema en una sola pasada. Valores: `tokens.json` (generado por `generar-tokens.py`); el porqué: `../DESIGN.md`; marcado: `piezas.md`. Lo que se ve hoy y no puede perderse: `../INVENTARIO.md`.

Convenciones: ids `DS-<GRUPO>-NN`, que no cambian ni se reutilizan. Verificación `AUTO-*` = la mide `ds-verificar/verificar.py --perfil sistema/perfil.json`; «manual» = se revisa a mano. Gravedad: alta = se ve o impide usar; media = se nota poco o es accesibilidad; baja = detalle.

## 1. Precedencia
1. Regla de una pieza (§3). 2. Regla general (§2). 3. Decisión tomada (§5). 4. Criterio propio, apuntado en §4.
Con el sistema aprobado manda sobre cualquier skill de diseño. Los textos, estados y reglas de `INVENTARIO.md` mandan sobre la forma.

## 2. Generales

### DS-COLOR-01 · Solo colores de las variables
Ningún hex suelto en el CSS ni en estilos en línea. **AUTO-COLOR** · media.

### DS-COLOR-02 · Las cuatro tintas de estado no se reutilizan
Rojo = en tu cola o acción; verde hoja = plazas; gris de junta = pocas plazas y avisos; gris medio con texto blanco = lleno/cerrado/festivo. Ningún adorno usa esas tintas. **Manual** · alta.

### DS-COLOR-03 · El estado nunca va solo en color
Cada azulejo y aviso lleva su palabra o cifra. **Manual** · alta.

### DS-TIPO-01 · Cinco tallas y nada más
Solo `--uso-letra-t1`, `t2`, `t3`, `cuerpo` y `nota`. **AUTO-TIPO** · media.

### DS-TIPO-02 · Cifras tabulares en horas, cuentas y contadores
`font-variant-numeric: tabular-nums`. **Manual** · baja.

### DS-ESP-01 · Espacios de la escala
Márgenes, rellenos y huecos solo con `--base-espacio-1…7`. **AUTO-ESPACIO** · baja.

### DS-FORMA-01 · Radios por tipo de pieza
Azulejo 6 px, control y aviso 10 px, tarjeta 16 px, botón píldora. **AUTO-RADIO** · baja.

### DS-FORMA-02 · Una elevación por capa
Tarjetas: borde fino, sin sombra. Diálogos: sombra `--uso-sombra-dialogo`, sin borde. **Manual** · baja.

### DS-MOV-01 · El azulejo se asienta, no rebota
Añadir o quitar una hora: `transform` en `steps(2)` de 90 ms. Nada de muelles ni rebotes. Con `prefers-reduced-motion` no hay movimiento. **Manual** · media.

### DS-A11Y-01 · Foco visible siempre
Anillo de 2 px del color de foco con 2 px de separación; no se anula. **AUTO-FOCO** · alta.

### DS-A11Y-02 · Objetivo táctil mínimo de 44 px
Botones, azulejos y enlaces de acción miden al menos `--base-medida-tactil` de alto. **AUTO-TACTIL** · media.

### DS-A11Y-03 · Contraste AA en claro y en oscuro
Texto 4,5:1; texto grande y controles 3:1. Los pares de `uso` ya lo cumplen; un color nuevo se comprueba antes de usarlo. **AUTO-CONTRASTE** · alta.

### DS-TEXTO-01 · Un texto por idea, en español
Una sola frase para cada idea (cola vacía, límite, sesión caducada); ningún mensaje crudo de Supabase en inglés llega al usuario (decisión D6). **Manual** · media.

## 3. Piezas

### DS-AZULEJO-01 · La hora es un azulejo
Botón con la hora en `t3` y el estado en `nota`. Estados: libre, pocas, lleno (gris medio; se puede añadir igualmente, porque la tabla es la de esta semana y la cola reserva la siguiente), en tu cola (rojo, número de orden en la esquina), inscrito esta semana, festivo, guardando. **Manual** · alta.

### DS-AZULEJO-02 · El número de orden es el de la cola
El círculo de la esquina muestra la posición en la cola, no otra cosa. **Manual** · media.

### DS-MARCO-01 · Cabecera en friso rojo
Fondo `--componente-navegacion-fondo` a todo el ancho y borde inferior recto, sin adorno (parada 2, opción C). Sobre el friso el logo va en blanco entero (la cabeza roja no se vería sobre rojo); ver piezas.md §2. **Manual** · media.

### DS-BOTON-01 · Un primario por pantalla
**Manual** · media.

### DS-CAMPO-01 · Etiqueta siempre visible, error debajo del campo con `aria-describedby`
**Manual** · alta.

### DS-AVISO-01 · Avisos con `role="status"` (informativo) o `role="alert"` (error)
**Manual** · media.

## 4. Criterio propio (apuntado)
- 2026-12-09 · Sobre el friso rojo la cabeza roja del logo no se ve: en el friso el logo va en blanco entero. Alternativa: logo de color sobre una pastilla blanca. Pendiente de ver en la maqueta (parada 2).

## 5. Decisiones tomadas
- 2026-12-09 · «Lleno» y festivo pasan del barro beige a gris medio con texto blanco (opción E, decisiones/variantes-lleno.html).
- 2026-12-09 · El amarillo (azafrán) de avisos y «pocas plazas» pasa a gris de junta (opción E, decisiones/variantes-amarillo.html).
- 2026-12-09 · Lleno sigue siendo reservable (corrección de la maqueta, que lo dejaba desactivado): la tabla de la UPV es la semana en curso y la cola reserva la siguiente; así funcionaba la web anterior.
- 2026-12-09 · Parada 2: cabecera recta sin cenefa (opción C); el límite se queda como seis azulejos en fila (original), tras ver 18 alternativas.
- 2026-12-09 · Parada 1: dirección azulejo en rojo, móvil primero, eliminar cuenta en «Mi perfil», quitar «Inscribirse ya», unificar textos (LOG T18).
- 2026-12-09 · Logo «u que celebra», u #111111 y cabeza #c8102e (LOG T24).

## 6. Lista de comprobación antes de entregar
- [ ] Estados de INVENTARIO.md §3 presentes en cada pantalla.
- [ ] 390 y 1280 px, claro y oscuro, sin desbordes (`web-check.py`).
- [ ] Verificador a 0 altos y 0 medios.
- [ ] Teclado: todo alcanzable, foco visible, Escape cierra diálogos.
- [ ] `prefers-reduced-motion` respetado.
