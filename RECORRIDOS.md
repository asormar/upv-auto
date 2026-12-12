# Recorridos de upv-auto (web)

Base: INVENTARIO.md (lo que existe hoy) y PRODUCT.md. Solo texto; el rediseño no añade funciones. Una sola página sin rutas: puerta de acceso → pantalla principal, con dos diálogos encima.

## Pantallas
1. **Puerta**: cargando · iniciar sesión / crear cuenta (un formulario con dos modos) · credenciales de la UPV obligatorias.
2. **Principal**: cabecera (marca, actualizar tabla, estado de la UPV, tema, amigos, credenciales, cerrar sesión) · título de la actividad · aviso de la ejecución del sábado · selector de semana (lunes-domingo, festivos) · franjas del día elegido · panel «Tus horas del sábado» (cuenta atrás, límites, horas elegidas con su plan B, semana de amigos) · barra inferior en móvil.
3. **Diálogo de credenciales UPV** (cambiar las guardadas).
4. **Diálogo de amigos**: pestaña «Amigos» (solicitudes, añadir con código, tu código, lista) y pestaña «Mi perfil» (foto y alias).

## Camino principal: «dejar mis horas de la semana listas» (móvil)
1. Abre la web; si ya tiene sesión, entra directo a la principal en el día que ya tiene alguna hora elegida (o el primero abierto).
2. Ve el aviso de cuándo se reserva (sábado 10:01, cuenta atrás) y la semana que se va a reservar.
3. Cambia de día en el selector de semana.
4. Toca «Reservar» en una franja: queda elegida al momento (guardado optimista, «Guardando…» y «✓ Guardado») y la burbuja del límite se llena.
5. Repite en otros días; al llegar al máximo, el resto de franjas se bloquean con su explicación.
6. Revisa sus horas en el panel (o en la barra inferior del móvil: «N de 6 elegidas» y cuenta atrás); quita una si se equivoca (con «Deshacer») o le añade un plan B. El sábado se intentan todas a la vez.
7. Se va. El sábado recibe un correo con lo que se consiguió.

## Caminos secundarios
- **Alta**: crear cuenta (correo y contraseña ≥ 6) → aviso de cuenta creada → credenciales de la UPV (se cifran en el navegador) → principal; el horario llega 1-2 min después por un refresco automático.
- **Entrar**: correo y contraseña → (si faltan credenciales UPV, pedirlas) → principal.
- **Actualizar la tabla**: botón → «Actualizando…» → el horario se recarga solo al terminar (o mensaje si está limitado o falla).
- **Cambiar la contraseña de la UPV**: llave de la cabecera → diálogo → guardar → refresco automático.
- **Amigos**: abrir → ver solicitudes recibidas (insignia en la cabecera) → aceptar o rechazar; añadir con un código de 8 caracteres; copiar o compartir el propio; quitar un amigo (con segunda pulsación); ver en el panel a qué horas van los amigos y dónde coincidís.
- **Perfil**: foto (recorte cuadrado) y alias (1-24 caracteres).
- **Tema** claro/oscuro; **cerrar sesión**.
- **Semana con festivo**: el día festivo de la semana reservada se ve pero no se puede añadir; un festivo que la UPV oculta en la semana actual no afecta a la reservada: ese día enseña sus horarios habituales («Plazas el sábado»), se puede elegir y no lleva aviso. Solo un día que no se puede reservar (festivo de la semana reservada, o sin grupos aún) lleva una «i» roja junto a su título, con el motivo en un globo (ratón, foco o toque).
- **Antes y durante el sábado**: desde 20 min antes, aviso de hasta cuándo cuentan los cambios; el minuto previo y hasta el cierre, «ya está en marcha».

## Estados que cada pantalla tiene que enseñar
- **Puerta**: cargando · error de acceso o de alta (traducido) · sin conexión · cuenta creada · guardando credenciales («Cifrando…»).
- **Franjas**: cargando (esqueleto) · día sin grupos · festivo / horarios habituales · reservable · elegida · plan B · inscrito esta semana («Reservar de nuevo») · llena · bloqueada por límite · «Inscribirse ya» (Próximamente) · guardando.
- **Cola**: cargando (esqueleto) · vacía · con reservas y alternativas que ya venían guardadas · al límite · entrando y saliendo una fila · error al guardar (revierte).
- **Cabecera**: conectado · actualizando · aviso de error o de refresco limitado.
- **Amigos**: sin amigos · cargando · solicitudes recibidas y enviadas · aviso en vivo (5 s) · error por sección · confirmación de quitar · código copiado.
- **Semana de amigos**: oculta sin amigos · plegada/abierta (se recuerda) · coincidencias.

## Decisiones abiertas para la parada 1 (salen del inventario)
- «Eliminar cuenta»: existe en la API sin pantalla. ¿Se le da un sitio (p. ej. en «Mi perfil»)?
- «Inscribirse ya / Próximamente»: ¿se mantiene visible deshabilitado o se quita?
- Alternativas: desde T53 se crean con «Añadir plan B» (una por hora).
- Textos duplicados o contradictorios (cola vacía dos veces, límite con dos frases, «Conectado a la UPV» antes de saber nada, «Cancelar» con tres sentidos): ¿se unifican en el rediseño?
