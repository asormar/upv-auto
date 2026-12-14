# Textos de la maqueta: qué cambia respecto a la web actual

Base: INVENTARIO.md §2. Todo lo que no aparece aquí se queda tal cual. Decisión D6 de la parada 1: una frase por idea y todo en español.

| # | Dónde | Hoy | En la maqueta | Por qué |
|---|---|---|---|---|
| 1 | Cabecera, estado | «Conectado a la UPV» (aunque no se sepa) | «Tabla de la UPV leída hoy a las 09:12» | Dice algo cierto: cuándo se leyó la tabla |
| 2 | Título | «Musculación · Campus Vera» | «Musculación · Campus de Vera» + «Semana del 14 al 18 de diciembre · se reserva el sábado 12 a las 10:01» | Qué semana se reserva, a la vista |
| 3 | Cola vacía | «Aún no hay nada en la cola.» y «La cola está vacía.» (dos veces) | «Aún no hay nada en tu cola. Toca una hora para añadirla.» (una vez) | Una frase por idea |
| 4 | Límite | «Has llegado al máximo de esta actividad: quita una para añadir otra.» y «Has llegado al límite de la UPV para esta actividad» | «Has llegado al máximo de 6 horas de Musculación: quita una para añadir otra.» (en el panel); al tocar una hora bloqueada, nota «Tienes 6 de 6 horas en tu cola: quita una para añadir otra.» con «Ver tu cola» (T44, 2026-12-12) | Una sola frase, con la cifra |
| 5 | Botón de la hora | «Reservar» / «Reservar de nuevo» / «Quitar» al lado de la hora | La hora entera es el botón; el lector oye «Añadir a tu cola: lunes 14 a las 18:30, 11 plazas» o «Quitar de tu cola…» | El azulejo es la pieza (dirección elegida) |
| 6 | Hora llena | «MUS012 · completo ahora mismo» | «Llena esta semana» en azulejo normal; leyenda «Llena esta semana (se puede pedir)» y «Festivo» (T43, 2026-12-12) | Sin código; el gris solo para lo que no se puede pedir |
| 7 | Inscrito | «Inscrito esta semana · MUS031» | «Ya la tienes esta semana» | Más claro |
| 8 | «Inscribirse ya» | Botón siempre desactivado con «Próximamente» | Se quita | D5 |
| 9 | Cola, resumen | «Se reservarán 4 sesiones» | «El sábado intentamos reservar estas 4 horas, en el orden de tu cola. Te avisamos por correo de cuáles consigues.» (T48, 2026-12-12) | Una palabra para lo mismo en toda la web (horas) |
| 10 | Barra móvil | «4 reservas» y «Actualizar» fijo | «4 horas en tu cola» y «Actualizar» / «Actualizando…» | Igual que en escritorio |
| 11 | Cuenta atrás | «Sábado 12 dic, 10:01 · faltan 70:45:53» | «Faltan para la reserva del sábado 12 a las 10:01» + «2 d 21:43:08» | Días en vez de 70 horas |
| 12 | Amigos, semana | Columnas «L, MA, MI, J, V» | «Lun, Mar, Mié, Jue, Vie» | Sin iniciales crípticas |
| 13 | Amigos, coincidir | «Coincides con …» | Horas en rojo + «En rojo, las horas en las que coincidís.» | Se ve en la tabla |
| 14 | Solicitud enviada | «Cancelar» | «Retirar» | «Cancelar» tenía tres sentidos |
| 15 | Copiar código | «Copiado» / «Mensaje copiado» | «Código copiado» / «Mensaje copiado para compartir» | Dice qué se copió |
| 16 | Código incompleto | (no había aviso) | «El código tiene 8 caracteres. Revisa que no falte ninguno.» | Error que nombra el problema y la salida |
| 17 | Eliminar cuenta | (sin pantalla) | En «Mi perfil»: «Eliminar mi cuenta» → «Se borrarán tu cuenta, tus credenciales de la UPV, tu cola y tus amigos. No se puede deshacer.» → «Sí, eliminar mi cuenta» | D4 |
| 18 | Credenciales, ayuda | «Se sellan en tu navegador con una clave pública antes de enviarse. Solo la clave privada guardada en GitHub Actions puede abrirlas…» | «Las usamos solo para leer tu tabla de la UPV y reservar por ti el sábado. Se cifran en tu navegador antes de enviarse y solo nuestros procesos automáticos pueden abrirlas. En un par de minutos comprobamos que funcionan; si la UPV las rechaza, te avisamos y no las volvemos a enviar hasta que las cambies.» (T47, 2026-12-12) | Sin jerga técnica |
| 19 | Actualizar muy pronto | «Has alcanzado el límite de actualizaciones manuales. Inténtalo de nuevo más tarde.» | «Ya has actualizado hace poco. Podrás volver a hacerlo en 5 minutos.» | Dice cuándo |
| 20 | Error al guardar | «No se pudo guardar la cola: ${mensaje en inglés}» | «No se ha podido guardar tu cola. Vuelve a intentarlo.» | Nunca inglés crudo (D6) |
| 21 | Otros errores crudos de Supabase (configuración, horario, perfil, foto) | Mensaje del servidor en inglés | Una frase en español por caso, con qué hacer | D6 |

Se mantienen literalmente: acceso y alta, etiquetas de campos, «Cifrando…» (antes «Sellando…», T47), «Cambiar tus credenciales», «Guardar y actualizar», avisos del sábado («Los cambios hasta las… cuentan para la reserva de hoy.», «La reserva de hoy ya está en marcha…»), festivos, solicitudes («Aceptar», «Rechazar»), «Eliminar» → «Sí, eliminar», perfil («Tu foto», «Tu alias», «Tus amigos ven tu foto y tu alias.») y los errores ya traducidos de la API.

## Sin cola (T53, 2026-12-12, aprobado por el usuario)
La web ya no habla de cola ni de orden: el sábado se intentan todas las horas elegidas a la vez (por dentro, en el orden en que se eligieron). Sustituye a las filas 3, 4 (nota), 5, 9, 10, 17 y 20 donde digan «cola».

| Dónde | Texto |
|---|---|
| Panel | «Tus horas del sábado»; vacío: «Aún no has elegido ninguna hora. Toca una para añadirla.» |
| Resumen | «El sábado intentamos reservar esta hora.» / «…estas N horas a la vez.» + «Te avisamos por correo de cuáles consigues.» |
| Cada hora | «Mar 22 · 13:30-14:30», «Si está llena: Mié 23 · 13:30» o «Añadir plan B», y «Quitar» |
| Elegir plan B | «Toca la hora que probamos si **Lun 21 · 07:35** está llena.» y «Cancelar»; azulejo «Plan B de las 07:35» (mismo día) o «Plan B de Lun 07:35» |
| Azulejo | «Elegida»; «Ya la tienes»; lector: «Elegir: …», «Plan B: …», «Quitar: …», «Quitar el plan B: …» |
| Quitar | «Has quitado **Mar 22 · 13:30**.» (un plan B: «Has quitado el plan B **Lun 21 · 07:35**.») con «Deshacer» (6 s) y ✕ |
| Límite | nota «Ya tienes 6 de 6 horas elegidas. Quita una para añadir otra.» con «Ver tus horas» y ✕ |
| Guardado | «Guardando…» y «✓ Guardado» (en la barra del móvil y junto al título del panel) |
| Barra móvil | «N de 6 elegidas ›» |
| Pastilla de día | «2 elegidas» |
| Leyenda | «Elegida» |
| Entrada | «Tú solo eliges tus horas durante la semana.» |
| Eliminar cuenta | «Se borrarán tu cuenta, tus credenciales de la UPV, tus horas y tus amigos. No se puede deshacer.» |

## Hora elegida en festivo (T54, 2026-12-12, aprobado por el usuario)
| Dónde | Texto |
|---|---|
| Panel, encima de la lista | «1 de tus horas cae en festivo y no se podrá reservar. Quítala y elige otra.» / «N de tus horas caen en festivo y no se podrán reservar. Quítalas y elige otras.» |
| Esa hora en la lista | «Festivo: no se puede reservar» (sin «Añadir plan B») |
| Resumen | Cuenta solo las horas que se pueden reservar; sin ninguna, no sale |

## Grupos con líder (T58, 2026-12-14, textos aprobados en T55)
La lista completa es `grupos-textos.md`. Aquí, solo lo que cambia en textos que ya existían y lo que la web añade a esa lista.

| Dónde | Texto |
|---|---|
| Error al guardar tus horas | «No se han podido guardar tus horas. Vuelve a intentarlo.» (antes, «…guardar tu cola…») |
| Hora repetida al guardar | «Hay una hora repetida en tu lista.» (antes, «Hay un grupo repetido en la cola.») |
| Mi perfil, alias | «Tus amigos y tu grupo ven tu foto y tu alias.» |
| Eliminar mi cuenta, si lideras | «Borra tu cuenta y todo lo que guardamos de ti. Lideras un grupo: también se elimina para todos.» |
| Botón «Amigos», lector | «Amigos, 2 solicitudes pendientes, 1 invitación a un grupo» |
| Invitación que llega con la web abierta, lector | «Marta te invita a «Los de la tarde»» |
| Aceptada, el grupo tiene 1 hora y no cabe | «Ya estás en «Los de la tarde». Su hora no ha entrado en tu lista: no hay más sitio en tus 6.» |
| Código de error sin texto propio | «No se ha podido guardar el cambio del grupo. Vuelve a intentarlo.» |
