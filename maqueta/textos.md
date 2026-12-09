# Textos de la maqueta: qué cambia respecto a la web actual

Base: INVENTARIO.md §2. Todo lo que no aparece aquí se queda tal cual. Decisión D6 de la parada 1: una frase por idea y todo en español.

| # | Dónde | Hoy | En la maqueta | Por qué |
|---|---|---|---|---|
| 1 | Cabecera, estado | «Conectado a la UPV» (aunque no se sepa) | «Tabla de la UPV leída hoy a las 09:12» | Dice algo cierto: cuándo se leyó la tabla |
| 2 | Título | «Musculación · Campus Vera» | «Musculación · Campus de Vera» + «Semana del 14 al 18 de diciembre · se reserva el sábado 12 a las 10:01» | Qué semana se reserva, a la vista |
| 3 | Cola vacía | «Aún no hay nada en la cola.» y «La cola está vacía.» (dos veces) | «Aún no hay nada en tu cola. Toca una hora para añadirla.» (una vez) | Una frase por idea |
| 4 | Límite | «Has llegado al máximo de esta actividad: quita una para añadir otra.» y «Has llegado al límite de la UPV para esta actividad» | «Has llegado al máximo de 6 horas de Musculación: quita una para añadir otra.» (en el panel y en la hora bloqueada) | Una sola frase, con la cifra |
| 5 | Botón de la hora | «Reservar» / «Reservar de nuevo» / «Quitar» al lado de la hora | La hora entera es el botón; el lector oye «Añadir a tu cola: lunes 14 a las 18:30, 11 plazas» o «Quitar de tu cola…» | El azulejo es la pieza (dirección elegida) |
| 6 | Hora llena | «MUS012 · completo ahora mismo» | «Lleno ahora mismo» | Sin código: el código va en la cola |
| 7 | Inscrito | «Inscrito esta semana · MUS031» | «Ya la tienes esta semana» | Más claro |
| 8 | «Inscribirse ya» | Botón siempre desactivado con «Próximamente» | Se quita | D5 |
| 9 | Cola, resumen | «Se reservarán 4 sesiones» | «Se reservarán 4 horas.» | Una palabra para lo mismo en toda la web (horas) |
| 10 | Barra móvil | «4 reservas» y «Actualizar» fijo | «4 horas en tu cola» y «Actualizar» / «Actualizando…» | Igual que en escritorio |
| 11 | Cuenta atrás | «Sábado 12 dic, 10:01 · faltan 70:45:53» | «Faltan para la reserva del sábado 12 a las 10:01» + «2 d 21:43:08» | Días en vez de 70 horas |
| 12 | Amigos, semana | Columnas «L, MA, MI, J, V» | «Lun, Mar, Mié, Jue, Vie» | Sin iniciales crípticas |
| 13 | Amigos, coincidir | «Coincides con …» | Horas en rojo + «En rojo, las horas en las que coincidís.» | Se ve en la tabla |
| 14 | Solicitud enviada | «Cancelar» | «Retirar» | «Cancelar» tenía tres sentidos |
| 15 | Copiar código | «Copiado» / «Mensaje copiado» | «Código copiado» / «Mensaje copiado para compartir» | Dice qué se copió |
| 16 | Código incompleto | (no había aviso) | «El código tiene 8 caracteres. Revisa que no falte ninguno.» | Error que nombra el problema y la salida |
| 17 | Eliminar cuenta | (sin pantalla) | En «Mi perfil»: «Eliminar mi cuenta» → «Se borrarán tu cuenta, tus credenciales de la UPV, tu cola y tus amigos. No se puede deshacer.» → «Sí, eliminar mi cuenta» | D4 |
| 18 | Credenciales, ayuda | «Se sellan en tu navegador con una clave pública antes de enviarse. Solo la clave privada guardada en GitHub Actions puede abrirlas…» | «Las usamos para reservar por ti el sábado. Se sellan en tu navegador antes de enviarse: solo el proceso del sábado puede abrirlas.» | Sin jerga técnica |
| 19 | Actualizar muy pronto | «Has alcanzado el límite de actualizaciones manuales. Inténtalo de nuevo más tarde.» | «Ya has actualizado hace poco. Podrás volver a hacerlo en 5 minutos.» | Dice cuándo |
| 20 | Error al guardar | «No se pudo guardar la cola: ${mensaje en inglés}» | «No se ha podido guardar tu cola. Vuelve a intentarlo.» | Nunca inglés crudo (D6) |
| 21 | Otros errores crudos de Supabase (configuración, horario, perfil, foto) | Mensaje del servidor en inglés | Una frase en español por caso, con qué hacer | D6 |

Se mantienen literalmente: acceso y alta, etiquetas de campos, «Sellando…», «Cambiar tus credenciales», «Guardar y actualizar», avisos del sábado («Los cambios hasta las… cuentan para la reserva de hoy.», «La reserva de hoy ya está en marcha…»), festivos, solicitudes («Aceptar», «Rechazar»), «Eliminar» → «Sí, eliminar», perfil («Tu foto», «Tu alias», «Tus amigos ven tu foto y tu alias.») y los errores ya traducidos de la API.
