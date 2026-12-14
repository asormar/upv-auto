# Inventario de la web existente — upv-auto (`web/`)

Alcance: `web/` tal como está en este worktree (React 18 + Vite + TypeScript). Es un inventario descriptivo para el rediseño (T16): no propone la cara nueva ni cambia nada. Cada texto va copiado tal cual, entre comillas, con su `ruta:línea`. Las rutas son relativas a la raíz del repo.

**Cómo se obtuvo:** lectura de los 25 archivos de `web/src/components/` (24 componentes + `icons.tsx`, que es la librería de iconos), de `web/src/App.tsx`, `main.tsx`, el resto de módulos de `web/src` que producen textos o reglas visibles y de `web/src/styles.css` (1830 líneas). Las frecuencias del CSS y la comprobación de textos salen de scripts de regex en Python (temporal, fuera del repo), no de conteos a ojo; el comando exacto va en el informe de entrega y el método queda resumido en el §9.

## 1. Pantallas y vistas

No hay rutas ni router: `web/src/main.tsx:7-12` monta una sola página, `AuthGate` envolviendo a `App`. Todo lo demás son fases de esa puerta o paneles/diálogos sobre la misma página.

| # | Pantalla / vista | Qué la pinta (`ruta:línea`) | Cómo se llega |
|---|---|---|---|
| 1 | Puerta de autenticación (contenedor) | `web/src/components/AuthGate.tsx:67-97` (`AuthGate`) | Al cargar, con backend Supabase (`VITE_BACKEND` ≠ `local`, ver `web/src/api.ts:28-31`). Con `local` se salta entera (`AuthGate.tsx:65`). |
| 2 | Cargando de la puerta | `web/src/components/AuthGate.tsx:79-86` | Mientras no se sabe si hay sesión (`loading`) y mientras se comprueba si hay credenciales UPV guardadas. |
| 3 | Inicio de sesión / alta (un solo formulario con dos modos, sin pantalla separada) | `web/src/components/SignIn.tsx:30-138` | Fase `signed-out` de `AuthGate` (`AuthGate.tsx:87`). El modo alterna con el botón inferior del formulario (`SignIn.tsx:133-135`). |
| 4 | Credenciales UPV obligatorias tras el alta/el acceso | `web/src/components/CredentialsForm.tsx:30-145`, montado por `web/src/components/AuthGate.tsx:88-90` | Fase `needs-credentials`: hay sesión pero no hay credenciales UPV guardadas (o falló su lectura, `AuthGate.tsx:49-59`). |
| 5 | Pantalla principal: cabecera (topbar) | `web/src/App.tsx:226-278` | Tras la puerta (`ready`), o siempre con backend local. |
| 6 | Pantalla principal: título de la actividad + aviso de ejecución + selector de semana | `web/src/App.tsx:280-289`; título `web/src/activity.ts:22-26`; aviso `web/src/components/RunNotice.tsx:9-30`; selector `web/src/components/WeekBar.tsx:40-122` | Debajo de la cabecera, en la columna principal. |
| 7 | Horario/semana: lista de franjas del día elegido | `web/src/components/DayRail.tsx:31-133` | Dentro de la columna principal; el día se elige en `WeekBar`. |
| 8 | Panel lateral: próxima ejecución, amigos (semana), límites y cola | `web/src/components/QueuePanel.tsx:78-210` (con `web/src/components/NextRun.tsx:24-54` y `web/src/components/LimitBubbles.tsx:13-40`) | Columna lateral en escritorio; debajo del horario en móvil. Solo con `config` cargada; si no, esqueleto (§3). |
| 9 | Diálogo de credenciales UPV (reemplazar las guardadas) | `web/src/components/CredentialsDialog.tsx:11-67`, que reutiliza `CredentialsForm` | Botón de la llave de la cabecera (`App.tsx:257-265`), solo con backend Supabase. |
| 10 | Diálogo de amigos (marco + pestañas) | `web/src/components/FriendsDialog.tsx:20-153`; pestañas `web/src/components/FriendsTabs.tsx:20-91` | Botón de personas de la cabecera (`web/src/components/FriendsButton.tsx:27-47`, montado en `web/src/App.tsx:252-256`), solo con backend Supabase. |
| 11 | Amigos → pestaña «Amigos» (solicitudes, añadir, tu código, listas) | `web/src/components/FriendsPanel.tsx:43-165`, con `web/src/components/AddFriend.tsx:13-120`, `web/src/components/YourCode.tsx:28-85` y filas `web/src/components/FriendRow.tsx:14-138` | Pestaña por defecto del diálogo de amigos. |
| 12 | Amigos → pestaña «Mi perfil» (foto y alias propios) | `web/src/components/FriendsProfile.tsx:21-182`, con `web/src/components/Avatar.tsx:16-74` | Segunda pestaña del diálogo de amigos. |
| 13 | Semana de los amigos (solo lectura, en el panel lateral) | `web/src/components/FriendsWeek.tsx:54-171` | Dentro de `QueuePanel` (`App.tsx:314-318`), solo Supabase y solo si hay al menos un amigo aceptado. |
| 14 | Barra inferior móvil (contador + próxima ejecución + actualizar) | `web/src/App.tsx:329-344` (clase `mobilebar`) | Visible solo a ≤900 px (`web/src/styles.css:1517`); en escritorio está `display:none` (`styles.css:1513-1515`). |
| 15 | Barra de demostración (modo demo local) | `web/src/App.tsx:217-225` | Solo si `schedule.demo` (servidor local con `--demo`). |
| 16 | Aviso de la próxima ejecución (no es pantalla: vive en tres sitios) | `web/src/components/NextRun.tsx:24-54` | En la tarjeta superior de la cola (`QueuePanel.tsx:106`), en la barra móvil (`App.tsx:336`); el aviso de corte de cambios es `RunNotice` sobre el horario. |
| 17 | Borrar cuenta | **No tiene pantalla.** La función existe en la API: `web/src/api/supabase.ts:110-114` (`deleteAccount`, invoca la Edge Function `delete-account` y cierra sesión), expuesta en `web/src/api.ts:39`; en local lanza un error (`web/src/api/local.ts:46-48`). Ningún componente la llama. | No hay botón ni diálogo que la invoque en toda `web/src`. |

Flujo de entrada (Supabase): cargando → sin sesión (`SignIn`) → con sesión sin credenciales UPV (`CredentialsForm`) → aplicación (`App`). Con `VITE_BACKEND=local` se entra directos a `App`, sin puerta, sin botones de amigos/credenciales/cierre de sesión y con refresco síncrono (§4).

## 2. Textos literales

Salvo que se indique lo contrario, los textos van entre comillas tal cual. Cuando un texto se construye por partes (`${...}`), se transcribe la plantilla y, además, los fragmentos literales quedan entre comillas para que la comprobación automática (§9) los encuentre. Los nombres devueltos por la UPV o por otros usuarios (días, alias, códigos de grupo, horas) son datos, no literales: se inventarían aparte como «datos variables» donde aparecen.

### 2.1 `web/index.html`

- Título de la pestaña del navegador: "upv-auto" (`web/index.html:12`); `<html lang="es">` (`web/index.html:2`).
- Sin textos visibles más (el `meta theme-color` inicial es "#eef1f6", `web/index.html:11`).

### 2.2 Puerta de autenticación (`AuthGate`)

- Marca: "upv-auto" (`web/src/components/AuthGate.tsx:74`).
- Cargando: "Cargando…" (`web/src/components/AuthGate.tsx:84`).

### 2.3 Inicio de sesión / alta (`SignIn`)

- Título según modo: "Inicia sesión" / "Crea tu cuenta" (`web/src/components/SignIn.tsx:69`).
- Ayuda según modo: "Usa el correo con el que te registraste." (`web/src/components/SignIn.tsx:72`); "Solo hacen falta un correo y una contraseña. No hay correo de confirmación: podrás continuar enseguida." (`web/src/components/SignIn.tsx:73`).
- Etiquetas: "Correo" (`web/src/components/SignIn.tsx:77`); "Contraseña" (`web/src/components/SignIn.tsx:87`).
- `aria-label` del botón de mostrar/ocultar: "Mostrar contraseña" / "Ocultar contraseña" (`web/src/components/SignIn.tsx:102`).
- Botón de envío: "Entrar" / "Crear cuenta"; en curso: "Entrando…" / "Creando cuenta…" (`web/src/components/SignIn.tsx:125-131`).
- Conmutador entre modos: "¿No tienes cuenta? Regístrate" / "¿Ya tienes cuenta? Inicia sesión" (`web/src/components/SignIn.tsx:134`).
- Éxito de alta: "Cuenta creada. Ya tienes la sesión iniciada." (`web/src/components/SignIn.tsx:53`).
- Errores por red/tiempo (traducen los del navegador antes de pintarlos): "No hay conexión con el servidor. Revisa tu internet e inténtalo de nuevo." (`web/src/components/SignIn.tsx:20`); "La operación ha tardado demasiado. Inténtalo de nuevo." (`web/src/components/SignIn.tsx:23`). Cualquier otro error de `signIn`/`signUp` llega ya traducido desde la API (§2.12) o crudo si la API no lo reconoce.
- Placeholders: no hay ninguno en este formulario (ni en ningún otro de `web/src`; búsqueda de `placeholder` sin resultados).

### 2.4 Credenciales UPV (`CredentialsForm` y `CredentialsDialog`)

- Valores por defecto del formulario: título "Tus credenciales de la UPV" (`web/src/components/CredentialsForm.tsx:33`); botón "Guardar credenciales" (`web/src/components/CredentialsForm.tsx:34`).
- Ayuda de sellado (siempre presente): "Se sellan en tu navegador con una clave pública antes de enviarse. Solo la clave privada guardada en GitHub Actions puede abrirlas, el sábado, para reservarte la plaza." (`web/src/components/CredentialsForm.tsx:80-81`).
- Etiquetas: "Usuario UPV" (`web/src/components/CredentialsForm.tsx:84`); "Contraseña UPV" (`web/src/components/CredentialsForm.tsx:104`).
- `aria-label` mostrar/ocultar: "Mostrar contraseña" / "Ocultar contraseña" (`web/src/components/CredentialsForm.tsx:118`).
- Botón de envío: el `submitLabel` que reciba; en curso "Sellando…" (`web/src/components/CredentialsForm.tsx:136`).
- Botón secundario (solo cuando hay `onCancel`): "Cancelar" (`web/src/components/CredentialsForm.tsx:140`).
- Mismos errores de red/tiempo que en SignIn, duplicados: "No hay conexión con el servidor. Revisa tu internet e inténtalo de nuevo." (`web/src/components/CredentialsForm.tsx:18`); "La operación ha tardado demasiado. Inténtalo de nuevo." (`web/src/components/CredentialsForm.tsx:21`).
- Diálogo de reemplazo: título "Cambiar tus credenciales" (`web/src/components/CredentialsDialog.tsx:57`); botón "Guardar y actualizar" (`web/src/components/CredentialsDialog.tsx:58`).

### 2.5 Cabecera y barra móvil (`App.tsx`)

- Marca: "upv-auto" (`web/src/App.tsx:231`).
- Botón de refresco (escritorio): "Actualizar tabla" / en curso "Actualizando…" (`web/src/App.tsx:238`).
- Estado sin error: "Conectado a la UPV" (`web/src/App.tsx:246`). Con error manda el mensaje de error o de refresco (§2.12, §2.13) junto al icono de alerta (`web/src/App.tsx:240-243`).
- `title` y `aria-label` del botón de credenciales: "Cambiar mis credenciales de la UPV" (`web/src/App.tsx:261-262`).
- `title` y `aria-label` del botón de cerrar sesión: "Cerrar sesión" (`web/src/App.tsx:270-271`).
- Título de la página mientras carga el horario: "Cargando…" (`web/src/App.tsx:201`, `web/src/App.tsx:283`).
- Barra de demostración: "Datos de ejemplo." + "Esto es la tabla de prueba del proyecto, no tu cuenta de la UPV. Arranca sin" + código "--demo" + "para ver tus grupos reales." (`web/src/App.tsx:221-222`).
- Barra móvil: contador con "reserva" / "reservas" (`web/src/App.tsx:334`) precedido del número, y botón "Actualizar" (`web/src/App.tsx:342`), cuyo texto no cambia mientras refresca (solo gira el icono).

### 2.6 Selector de semana (`WeekBar`) y nombres de día

- Nota bajo cada día, una de: "Festivo" (`web/src/components/WeekBar.tsx:22`); "Habitual" (`web/src/components/WeekBar.tsx:23`); "Sin datos" (`web/src/components/WeekBar.tsx:24`); plantilla `${n} reserva` / `${n} reservas` (`web/src/components/WeekBar.tsx:26`); plantilla `${n} hueco` / `${n} huecos` (`web/src/components/WeekBar.tsx:28`). Los fragmentos literales son "reserva", "reservas", "hueco" y "huecos".
- El nombre del día (`day.name`) viene de la tabla de la UPV; rellenado por calendario: "Lunes", "Martes", "Miércoles", "Jueves", "Viernes" (`web/src/week.ts:12`). Si un grupo no trae día, se muestra "Sin día" (`web/src/scheduleView.ts:32`).

### 2.7 Horario del día (`DayRail`)

- Detalle de cada franja según su estado (`describe`, `web/src/components/DayRail.tsx:13-29`):
  - en cola y alternativa: plantilla "Alternativa de la reserva ${prioridad} · ${código}" (`web/src/components/DayRail.tsx:16`);
  - en cola: plantilla "En la cola del sábado · ${código}" (`web/src/components/DayRail.tsx:17`);
  - sufijo si además está inscrito esta semana: "· ya la tienes esta semana" (`web/src/components/DayRail.tsx:20`);
  - inscrito sin estar en cola: plantilla "Inscrito esta semana · ${código}" (`web/src/components/DayRail.tsx:22`);
  - disponible: plantilla "${código} · ${n} plaza libre" / "${código} · ${n} plazas libres" (`web/src/components/DayRail.tsx:25`);
  - completo: plantilla "${código} · completo ahora mismo" (`web/src/components/DayRail.tsx:27`);
  - sin plazo: plantilla "${código} · sin plazo abierto" (`web/src/components/DayRail.tsx:28`).
- Etiqueta de la fila: la hora tal cual trae la UPV (`slot.time`, `web/src/components/DayRail.tsx:85`) y su inicio a la izquierda (`web/src/components/DayRail.tsx:81`).
- Vacío sin aviso: "Este día no tiene grupos en la tabla de la UPV." (`web/src/components/DayRail.tsx:56`).
- Aviso del día (festivo/habitual, textos generados en `web/src/week.ts`, ver §2.11), si existe se pinta sobre las franjas (`web/src/components/DayRail.tsx:32-50`).
- Etiqueta "Inscrito esta semana" (`web/src/components/DayRail.tsx:94`), con `title`: "Es tu plaza de la semana en curso: la UPV no distingue semanas" (`web/src/components/DayRail.tsx:92`).
- Botón deshabilitado sin construir: "Inscribirse ya" (`web/src/components/DayRail.tsx:103`), con `title` "Próximamente" (`web/src/components/DayRail.tsx:102`).
- Botón de la cola: verbo "Reservar" / "Reservar de nuevo" (si está inscrito) / "Quitar" (si ya está) (`web/src/components/DayRail.tsx:77`); su `aria-label` es el verbo + la hora con guion en– ("Reservar 12:30–13:30"), construido en `web/src/components/DayRail.tsx:111`.
- `title` del botón cuando está bloqueado: "Es festivo: no hay sesiones este día" (`web/src/components/DayRail.tsx:118`) o "Has llegado al límite de la UPV para esta actividad" (`web/src/components/DayRail.tsx:119`).

### 2.8 Cola, límites y próxima ejecución (`QueuePanel`, `LimitBubbles`, `NextRun`, `RunNotice`)

- Estado de la cola en la tarjeta de acceso (`web/src/components/QueuePanel.tsx:109-114`): vacío "Aún no hay nada en la cola." (`web/src/components/QueuePanel.tsx:110`); una: "Se reservará 1 sesión" (`web/src/components/QueuePanel.tsx:112`); varias: plantilla "Se reservarán ${n} sesiones" (`web/src/components/QueuePanel.tsx:113`); si las notificaciones por correo están activas se añade el fragmento "Te avisamos por correo del resultado." (`web/src/components/QueuePanel.tsx:114`).
- Encabezado de límites: "Límite UPV" (`web/src/components/QueuePanel.tsx:121`).
- Etiquetas de las burbujas: "Musculación" si el máximo por actividad es 6, si no "Esta actividad" (`web/src/components/QueuePanel.tsx:123`); "Todas las actividades" (`web/src/components/QueuePanel.tsx:130`).
- Contador visible de cada grupo de burbujas: plantilla "${usadas} de ${máx}" (`web/src/components/LimitBubbles.tsx:22`); fragmento literal "de".
- `aria-label` de las burbujas: plantilla "${etiqueta}: ${usadas} de ${máx} plazas en la cola del sábado, quedan ${restan}" (`web/src/components/LimitBubbles.tsx:28`); fragmentos "plazas en la cola del sábado, quedan", "de".
- Límite alcanzado: "Has llegado al máximo de esta actividad: quita una para añadir otra." (`web/src/components/QueuePanel.tsx:138`).
- Ya inscrito esta semana (banner): plantilla "Esta semana ya estás inscrito en ${n} sesión" / "sesiones" (`web/src/components/QueuePanel.tsx:157-158`); fragmentos "Esta semana ya estás inscrito en", "sesión", "sesiones".
- Título de la lista: "Tu cola" (`web/src/components/QueuePanel.tsx:164`).
- Fila de la cola: ubicación "Día · hora" si el grupo está en la tabla (`web/src/components/QueuePanel.tsx:73`), si no el propio código; alternativas con el fragmento "· si está completo:" seguido de las ubicaciones separadas por comas (`web/src/components/QueuePanel.tsx:183`).
- `aria-label` de quitar: plantilla "Quitar ${código} de la cola" (`web/src/components/QueuePanel.tsx:193`); fragmento "de la cola".
- Vacío de la lista: "La cola está vacía." (`web/src/components/QueuePanel.tsx:203`).
- Próxima ejecución con cuenta atrás: formato "Sábado 19 sep, 10:01" (`web/src/nextRun.ts:91-94`) + fragmento "· faltan" (`web/src/components/NextRun.tsx:39`); `aria-label` del temporizador: plantilla "${h} horas, ${m} minutos y ${s} segundos" (`web/src/components/NextRun.tsx:43`); fragmentos "horas,", "minutos y", "segundos".
- Próxima ejecución sin fecha calculable: plantilla "Próxima ejecución: ${día} ${hora}" (`web/src/components/NextRun.tsx:33`); fragmento "Próxima ejecución:".
- Nombres de día/mes del formato anterior: "Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado" (`web/src/nextRun.ts:13`); meses abreviados "ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic" (`web/src/nextRun.ts:14`).
- Aviso de corte, fase «faltan 20 min»: plantilla "Los cambios hasta las ${HH:MM} cuentan para la reserva de hoy." (`web/src/components/RunNotice.tsx:27`); fragmentos "Los cambios hasta las", "cuentan para la reserva de hoy.".
- Aviso de corte, fase «ya en marcha»: "La reserva de hoy ya está en marcha: los cambios que hagas ahora cuentan para la semana que viene." (`web/src/components/RunNotice.tsx:17-18`).
- Esqueleto del panel: `aria-label` "Cargando tu cola" (`web/src/components/QueuePanelSkeleton.tsx:12`).

### 2.9 Amigos: botón, diálogo y pestañas

- Botón de la cabecera: `title` "Amigos" (`web/src/components/FriendsButton.tsx:32`); `aria-label` "Amigos" o plantilla "Amigos, ${n} solicitud pendiente" / "solicitudes pendientes" (`web/src/components/FriendsButton.tsx:33-36`); fragmentos "solicitud pendiente", "solicitudes pendientes". La insignia muestra el número.
- Título del diálogo: "Amigos" (`web/src/components/FriendsDialog.tsx:94`).
- Cerrar: `aria-label` "Cerrar" (`web/src/components/FriendsDialog.tsx:96`).
- `aria-label` de la lista de pestañas: "Secciones de amigos" (`web/src/components/FriendsDialog.tsx:101`, aplicado en `web/src/components/FriendsTabs.tsx:57`).
- Pestañas: "Amigos" (`web/src/components/FriendsDialog.tsx:108`) y "Mi perfil" (`web/src/components/FriendsDialog.tsx:112`).
- Insignia de la pestaña para lector de pantalla: plantilla "${n} solicitud pendiente" / "solicitudes pendientes" (`web/src/components/FriendsDialog.tsx:110`), precedida de ", " (`web/src/components/FriendsTabs.tsx:84`).

### 2.10 Amigos: pestaña «Amigos» (`FriendsPanel`, `AddFriend`, `YourCode`, `FriendRow`)

- Secciones (solo aparecen si tienen contenido, salvo «Añadir amigo» que siempre): "Solicitudes" con contador "· ${n}" (`web/src/components/FriendsPanel.tsx:98`, `web/src/components/FriendsPanel.tsx:29`); "Añadir amigo" (`web/src/components/FriendsPanel.tsx:117`); "Tus amigos" (`web/src/components/FriendsPanel.tsx:131`); "Enviadas" (`web/src/components/FriendsPanel.tsx:148`).
- Texto de introducción con la lista vacía y ya cargada: "Añade a un amigo con su código y verás qué días reserva la semana que viene." (`web/src/components/FriendsPanel.tsx:123`).
- Añadir: etiqueta "Código de tu amigo" (`web/src/components/AddFriend.tsx:61`); botón "Enviar solicitud" (`web/src/components/AddFriend.tsx:99`).
- Tu código: etiqueta "Tu código" (`web/src/components/YourCode.tsx:55`); código mostrado agrupado cada 4 caracteres (p. ej. "K7M2 QXAB", `web/src/friendsMessages.ts:27-29`); sin código y sin cargar: "No disponible por ahora" (`web/src/components/YourCode.tsx:73`); botones "Copiar" (`web/src/components/YourCode.tsx:77`) y "Compartir" (`web/src/components/YourCode.tsx:80`).
- Mensaje que copia «Compartir»: plantilla "¿Quieres ser mi amigo? Este es mi código: ${código agrupado}\n${origen}${ruta}" (`web/src/components/YourCode.tsx:47`); fragmento "¿Quieres ser mi amigo? Este es mi código:".
- Retroalimentación al copiar: "Copiado", "Mensaje copiado", "No se pudo copiar" (`web/src/components/YourCode.tsx:10-12`).
- Filas: alias visible y como `title` (`web/src/components/FriendRow.tsx:32`).
- Acciones de solicitud recibida: botones "Aceptar" (`web/src/components/FriendRow.tsx:61`) y "Rechazar" (`web/src/components/FriendRow.tsx:70`); `aria-label` plantilla "Aceptar a ${alias}" (`web/src/components/FriendRow.tsx:59`) y "Rechazar a ${alias}" (`web/src/components/FriendRow.tsx:68`).
- Cancelar enviada: botón "Cancelar" (`web/src/components/FriendRow.tsx:94`); `aria-label` plantilla "Cancelar la solicitud a ${alias}" (`web/src/components/FriendRow.tsx:92`).
- Eliminar amigo (confirmación en dos pulsaciones): botón "Eliminar" → "Sí, eliminar" (`web/src/components/FriendRow.tsx:131`); `aria-label` "Eliminar a ${alias}" / "Confirmar: eliminar a ${alias}" (`web/src/components/FriendRow.tsx:129`); estado solo-lector: plantilla "¿Seguro? Pulsa de nuevo para eliminar a ${alias}." (`web/src/components/FriendRow.tsx:134`).
- Éxito de envío: "Ya sois amigos" / plantilla "Ya sois amigos: ${alias}" (`web/src/friendsMessages.ts:23`); "Solicitud enviada" / plantilla "Solicitud enviada a ${alias}" (`web/src/friendsMessages.ts:24`).
- Error de código propio, al instante sin petición: "Ese es tu propio código." (`web/src/friendsMessages.ts:8`).
- Ayuda bajo ese error de código inexistente: "Revisa que no falte ninguna letra o pídele el código otra vez." (`web/src/friendsMessages.ts:17`).
- Anuncios del tiempo real (los lee el aviso y la región `role="status"`; generados en `web/src/friendsChanges.ts`): plantilla "${alias} te ha enviado una solicitud de amistad" (`web/src/friendsChanges.ts:25`); plantilla "${n} solicitudes de amistad nuevas" (`web/src/friendsChanges.ts:26`); plantilla "${alias} ha aceptado tu solicitud" (`web/src/friendsChanges.ts:27`); plantilla "${n} personas han aceptado tus solicitudes" (`web/src/friendsChanges.ts:28`); fragmentos "te ha enviado una solicitud de amistad", "solicitudes de amistad nuevas", "ha aceptado tu solicitud", "personas han aceptado tus solicitudes". Se unen con ". " (`web/src/friendsChanges.ts:31`).

### 2.11 Amigos: semana de los amigos y perfil

- Resumen cerrado: "Tus amigos aún no tienen reservas" (`web/src/components/FriendsWeek.tsx:102`); plantilla "${n} amigo" / "amigos" + "con reservas la semana que viene" (`web/src/components/FriendsWeek.tsx:103`); fragmentos "amigo", "con reservas la semana que viene".
- Subtítulo de coincidencia: plantilla "Coincides con ${nombres}" (`web/src/components/FriendsWeek.tsx:106`); fragmento "Coincides con". Lista de nombres: unión con " y " (`web/src/components/FriendsWeek.tsx:44`) o plantilla "${a}, ${b} y ${resto} más" (`web/src/components/FriendsWeek.tsx:46`); fragmentos "y", "más".
- Cabeceras de columna visibles: "L", "MA", "MI", "J", "V" (`web/src/components/FriendsWeek.tsx:18-22`); sus `aria-label` completos: "lunes", "martes", "miércoles", "jueves", "viernes" (`web/src/components/FriendsWeek.tsx:18-22`).
- Columna de nombre, solo para lector: "Amigo" (`web/src/components/FriendsWeek.tsx:124`).
- Tabla, `aria-label`: "Reservas de tus amigos la semana que viene" (`web/src/components/FriendsWeek.tsx:119`).
- Burbuja de horario, `aria-label`: plantilla "${alias}, ${día}, de ${inicio} a ${fin}" (`web/src/components/FriendsWeek.tsx:153`); fragmentos "de", "a". Visible dentro: hora de inicio y de fin.
- Leyenda: "Cada cuadro es un tramo: de la hora de arriba a la de abajo." (`web/src/components/FriendsWeek.tsx:166`).
- Contador «+n» de amigos ocultos (`web/src/components/FriendsWeek.tsx:94-96`).
- Perfil: sección "Tu foto" (`web/src/components/FriendsProfile.tsx:93`); botón "Cambiar foto" (`web/src/components/FriendsProfile.tsx:109`) con `aria-label` "Cambiar foto de perfil" (`web/src/components/FriendsProfile.tsx:105`); botón "Eliminar foto" (`web/src/components/FriendsProfile.tsx:127`); notas "Foto guardada" / "Foto eliminada" (`web/src/components/FriendsProfile.tsx:134`).
- Alias: etiqueta "Tu alias" (`web/src/components/FriendsProfile.tsx:144`); botón "Guardar" (`web/src/components/FriendsProfile.tsx:166`); nota "Alias guardado" (`web/src/components/FriendsProfile.tsx:172`); pie "Tus amigos ven tu foto y tu alias." (`web/src/components/FriendsProfile.tsx:179`).
- `Avatar` sin texto: si el nombre viene vacío muestra "?" (`web/src/components/Avatar.tsx:45`); las fotos llevan `alt=""` (decorativas, `web/src/components/Avatar.tsx:54-60`).

### 2.12 Festivos, actividad y avisos de día (`week.ts`, `activity.ts`)

- Título de la actividad: plantilla "${nombre} · Campus ${campus}" (`web/src/activity.ts:25`); fragmentos "· Campus". Nombres: "Musculación" (`web/src/activity.ts:9`); campus "Vera", "Gandia", "Alcoy" (`web/src/activity.ts:13-15`).
- Festivos que cierran el servicio (aparecen dentro de los avisos): "Día de la Comunitat Valenciana" (`web/src/week.ts:21`), "Fiesta Nacional de España" (`web/src/week.ts:22`), "Inmaculada Concepción" (`web/src/week.ts:23`), "Navidad" (`web/src/week.ts:24`), "Año Nuevo" (`web/src/week.ts:25`), "Epifanía del Señor" (`web/src/week.ts:26`).
- Aviso de día festivo en la semana reservada: plantilla "El ${día} ${fecha} es festivo (${festivo}): no hay sesiones y no se puede reservar." (`web/src/week.ts:99`); fragmentos "El", "es festivo (", "): no hay sesiones y no se puede reservar.".
- Motivo de día oculto por la UPV: plantilla "la UPV oculta este ${día} por el festivo (${festivo})" (`web/src/week.ts:106`); fragmento "la UPV oculta este", "por el festivo (".
- Día habitual con grupos típicos: plantilla "Horarios habituales del ${día}: ${motivo}. Las plazas se abren el sábado, así que aún no se puede ver su disponibilidad." (`web/src/week.ts:114`); fragmentos "Horarios habituales del", "Las plazas se abren el sábado, así que aún no se puede ver su disponibilidad.".
- Día habitual sin grupos típicos: plantilla "Aún no hay grupos del ${día}: ${motivo} y no vuelven a su tabla hasta que cambie de semana." (`web/src/week.ts:115`); fragmentos "Aún no hay grupos del", "y no vuelven a su tabla hasta que cambie de semana.".
- La fecha larga de los avisos se formatea en español con `Intl.DateTimeFormat("es-ES", …)` (`web/src/week.ts:33`): p. ej. "9 de octubre".

### 2.13 Mensajes de error y de estado que vienen de la API / hooks

Estos textos no los pinta un componente propio: se muestran en el banner de error de cada sitio (cabecera en `App`, banner del diálogo de amigos `web/src/components/ErrorBanner.tsx:4-11`, banners de los formularios) o se anuncian por `role="status"`. Se listan con su origen.

**Supabase — configuración y sesión**
- "Faltan las variables VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY. Configúralas en web/.env (ver web/.env.example) o usa VITE_BACKEND=local." (`web/src/api/supabase.ts:34-35`, dos fragmentos concatenados).
- "Sesión no iniciada." (`web/src/api/supabase.ts:102`, `web/src/api/supabase.ts:262`, `web/src/api/supabase.ts:342`).
- "Falta configurar la clave pública de sellado (VITE_SEAL_PUBLIC_KEY / VITE_SEAL_KEY_ID)." (`web/src/seal.ts:32`).

**Supabase — autenticación** (`translateAuthError`, `web/src/api/supabase.ts:44-55`)
- "Correo o contraseña incorrectos." (de "Invalid login credentials").
- "Tu cuenta aún no está confirmada. Avisa a quien administra la web." (de "Email not confirmed").
- "Ya existe una cuenta con ese correo." (de "User already registered").
- "La contraseña debe tener al menos 6 caracteres." (de "Password should be at least 6 characters").
- "El correo no tiene un formato válido." (de "Unable to validate email address: invalid format").
- Todo lo demás: plantilla "No se pudo completar la operación: ${mensaje original}" (`web/src/api/supabase.ts:54`; la misma plantilla se usa para amigos en `web/src/api/supabase.ts:326`).

**Supabase — refresco manual** (`KNOWN_REFRESH_ERRORS`, `web/src/api/supabase.ts:120-127`)
- "Has alcanzado el límite de actualizaciones manuales. Inténtalo de nuevo más tarde."
- "Tu sesión ha caducado. Vuelve a iniciar sesión."
- "No se pudo iniciar la actualización. Inténtalo de nuevo en unos minutos."
- "La actualización no está disponible ahora mismo."
- "No se pudo procesar la solicitud de actualización." (para `claim_failed` y para `invalid_trigger`).
- Todo lo demás: plantilla "No se pudo actualizar el horario: ${mensaje original}" (`web/src/api/supabase.ts:144`).

**Supabase — guardar la cola** (`translateQueueError`, `web/src/api/supabase.ts:245-256`)
- Plantilla "La UPV permite ${máx} sesiones de esta actividad a la vez."; fragmentos "La UPV permite", "sesiones de esta actividad a la vez.".
- "Hay un grupo repetido en la cola."
- "Uno de los códigos de grupo no es válido."
- Todo lo demás: plantilla "No se pudo guardar la cola: ${mensaje original}".

**Supabase — amigos** (`FRIEND_ERRORS`, `web/src/api/supabase.ts:313-322`)
- "No existe ningún usuario con ese código."
- "Ese es tu propio código."
- "Ya sois amigos."
- "Ya le enviaste una solicitud. Falta que la acepte."
- "Has enviado demasiadas solicitudes seguidas. Inténtalo de nuevo dentro de un rato."
- "No puedes volver a enviar esta solicitud todavía. Inténtalo de nuevo más tarde."
- "Esa solicitud ya no existe."
- "Tu sesión ha caducado. Vuelve a iniciar sesión."

**Supabase — perfil y foto**
- "No se pudo guardar la foto: es demasiado grande o no es una imagen válida." (`web/src/api/supabase.ts:354`).
- "El alias debe tener entre 1 y 24 caracteres." (`web/src/api/supabase.ts:364`).

**Refresco terminado con error** (`DONE_ERRORS`, `web/src/api/useRefreshStatus.ts:39-47`; se pinta en la cabecera)
- "La UPV ha rechazado tu usuario o contraseña. Cámbialos con el botón de la llave."
- "No se pudieron leer tus credenciales guardadas. Vuelve a introducirlas."
- "No se pudo obtener tu horario de la UPV. Se volverá a intentar más tarde."
- "Ha ocurrido un error inesperado al actualizar tu horario."
- "La solicitud de actualización caducó. Pulsa Actualizar de nuevo."
- "No se pudo iniciar la actualización. Inténtalo de nuevo en unos minutos."
- Otro código: "No se pudo actualizar tu horario." (`web/src/api/useRefreshStatus.ts:67`).

**Backend local** (`web/src/api/local.ts`)
- Plantilla "Error ${estado} al hablar con el servidor" (`web/src/api/local.ts:18`); fragmento "al hablar con el servidor". Si el servidor devuelve detalle, se muestra su `detail` en crudo.
- "El refresco desde la nube no está disponible en modo local." (`web/src/api/local.ts:39`).
- "Guardar credenciales no está disponible en modo local." (`web/src/api/local.ts:43`).
- "Eliminar la cuenta no está disponible en modo local." (`web/src/api/local.ts:47`).

**Foto de perfil** (`web/src/avatarImage.ts`)
- "No se pudo leer esa imagen." (`web/src/avatarImage.ts:36`, `web/src/avatarImage.ts:59`).
- "Elige un archivo de imagen." (`web/src/avatarImage.ts:54`).
- "La imagen pesa demasiado. Prueba con una de menos de 10 MB." (`web/src/avatarImage.ts:55`).
- "No se pudo procesar la foto en este navegador." (`web/src/avatarImage.ts:64`).
- "No se pudo reducir la foto lo bastante. Prueba con otra." (`web/src/avatarImage.ts:88`).

**Errores que pueden llegar en crudo (en inglés)**: varias funciones lanzan `error.message` de Supabase sin traducir (configuración `web/src/api/supabase.ts:227-228`, horario `web/src/api/supabase.ts:290`, perfil `web/src/api/supabase.ts:334`, guardar foto con otro fallo `web/src/api/supabase.ts:356`, último refresco `web/src/api/supabase.ts:200`). Lo que ve el usuario depende del mensaje del servidor.

**Tema claro/oscuro** (`ThemeToggle`)
- `aria-label` y `title`: "Cambiar a modo oscuro" (cuando está en claro) / "Cambiar a modo claro" (cuando está en oscuro) (`web/src/components/ThemeToggle.tsx:45`, `web/src/components/ThemeToggle.tsx:48`).

## 3. Estados por pantalla

| Pantalla | Vacío | Cargando | Error | Éxito | Deshabilitado / bloqueado | Sin conexión |
|---|---|---|---|---|---|---|
| Puerta (`AuthGate`) | — | "Cargando…" con icono girando (`AuthGate.tsx:79-86`) | Si falla leer credenciales, va a «necesita credenciales» sin mostrar error (`AuthGate.tsx:53-59`) | Pasa a la app | — | — |
| Acceso/alta (`SignIn`) | Campos vacíos (obligatorios del navegador) | Botón deshabilitado + giro + "Entrando…"/"Creando cuenta…" (`SignIn.tsx:119-131`) | Banner `role="alert"` con el mensaje traducido (`SignIn.tsx:108-113`) | Alta: banner `role="status"` "Cuenta creada…" (`SignIn.tsx:53,114-118`); acceso: la puerta avanza sola | Envío deshabilitado en curso | Traducidos a "No hay conexión…" (`SignIn.tsx:20`) |
| Credenciales (`CredentialsForm`) | Campos vacíos (obligatorios) | Botón deshabilitado + giro + "Sellando…" (`CredentialsForm.tsx:130-137`) | Banner `role="alert"` (`CredentialsForm.tsx:124-129`) | Al guardar, la puerta o el diálogo se cierran y, en el diálogo, se dispara un refresco (§4) | Envío en curso; «Cancelar» también en curso | "No hay conexión…" (`CredentialsForm.tsx:18`) |
| Principal: horario | Día sin grupos: "Este día no tiene grupos en la tabla de la UPV." (`DayRail.tsx:56`); día festivo/habitual: aviso (`week.ts`) en vez de ese texto | Sin horario: 6 filas esqueleto (`App.tsx:300-304`) y título "Cargando…" (`App.tsx:283`) | La cabecera pasa a estado de aviso con el mensaje (`App.tsx:240-243`) y el esqueleto se queda (el horario sigue `null`) | "Conectado a la UPV" (`App.tsx:246`) | Botón «Reservar» deshabilitado si hay guardado en curso, límite alcanzado o festivo (`DayRail.tsx:76,113`); "Inscribirse ya" siempre deshabilitado | Se ve como error de carga en la cabecera; el horario en caché se sigue mostrando si ya había cargado |
| Principal: refresco | — | Botón de escritorio deshabilitado "Actualizando…" + giro; móvil: giro pero texto fijo "Actualizar" (`App.tsx:234-239,338-343`) | Mensaje en la cabecera (refresco fallido/limitado, §2.13) | Al terminar, recarga horario y cola (`useRefreshStatus.ts:70-71`) | Botón deshabilitado mientras hay refresco pendiente | El disparo falla y el mensaje llega a la cabecera (`useRefreshStatus.ts:152-155`) |
| Principal: cola | "La cola está vacía." + tarjeta "Aún no hay nada en la cola." (`QueuePanel.tsx:110,203`) | Esqueleto de 3 tarjetas (`QueuePanelSkeleton.tsx:8-15`, altos 106/220/228) | Al guardar falla: revierte el cambio optimista y muestra el error (`App.tsx:146-148`) | Burbuja que se llena/un anillo (`LimitBubbles`) y fila que entra; al quitar, fila que sale 260 ms (`QueuePanel.tsx:20,57-64`) | Quitar deshabilitado con guardado en curso o fila saliendo (`QueuePanel.tsx:192`) | El guardado revierte y avisa |
| Diálogo de amigos | Sin amigos: solo «Añadir amigo» + intro (`FriendsPanel.tsx:118-127`); secciones vacías se ocultan | Sin lista y cargando: esqueleto de la intro (`FriendsPanel.tsx:119-120`); código: esqueleto (`YourCode.tsx:70-71`) | Banner general del diálogo + banner bajo la sección del fallo (`FriendsDialog.tsx:118`; `FriendsPanel.tsx:32`) | Envío: nota con ✓ 6 s (`AddFriend.tsx:6,28-32`); alias/foto: nota 1,5 s (`FriendsProfile.tsx:9,36-46`) | Enviar hasta completar 8 caracteres o si es tu código (`AddFriend.tsx:91`); acciones de una fila mientras esa fila actúa; «Guardar» alias sin cambios o vacío (`FriendsProfile.tsx:162`); foto/alias sin perfil (`FriendsProfile.tsx:103,152`) | Errores de la API bajo el control; la lista conserva el último dato bueno (`useFriends.ts:41-42`) |
| Semana de amigos | Sin amigos aceptados: no se pinta (`FriendsWeek.tsx:69`); amigos sin reservas: solo resumen | Sin estado propio (usa los datos ya cargados) | — | — | — | — |
| Tema | — | — | — | El tema se guarda en `localStorage` y tiñe en 300 ms (`ThemeToggle.tsx:37-43`; `styles.css:82-86`) | — | — |

Notas de estado que hoy existen y conviene no perder:
- El horario esqueleto es de 6 bloques (`web/src/App.tsx:301`) y el del panel de 3 tarjetas con alturas fijas (`web/src/components/QueuePanel.tsx` no; `web/src/components/QueuePanelSkeleton.tsx:8`).
- Las filas de la cola que se están quitando siguen pintadas 260 ms con `aria-hidden` (`web/src/components/QueuePanel.tsx:20,169`).
- Al responder, rechazar o eliminar, si el botón que tenía el foco desaparece, el foco vuelve al cuerpo del diálogo a los 100 ms (`web/src/components/FriendsPanel.tsx:71-73`).
- Tras enviar una solicitud por ordenador, el foco vuelve al campo del código; en móvil no (evita abrir el teclado) (`web/src/components/AddFriend.tsx:48-51`).
- La pestaña de amigos conserva el panel oculto en el DOM (`hidden`), no lo desmonta (`web/src/components/FriendsDialog.tsx:131-148`).

### 3.1 Grupos con líder (T58, 2026-12-14)

| Sitio | Estados |
|---|---|
| Pestaña «Grupo» (`GroupPanel.tsx`) | sin amigos, sin grupo, invitación recibida (una o varias), líder, miembro, confirmando expulsar / salir / eliminar, petición en marcha, error bajo su sección |
| Tarjeta del grupo (`GroupCard.tsx`) | sin horas, con horas, hora en festivo, 6 horas; tú: vas, te has quitado, sin sitio, no podrás reservar |
| Semana (`Azulejo.tsx`) | «Del grupo», «No vas», «Sin sitio», «Plan B · 18:30»; eligiendo hora o plan B para el grupo |
| «Tus horas del sábado» (`QueuePanel.tsx`) | «Del grupo», «Del grupo y tuya», sin sitio, grupo en festivo, ya no estás en el grupo |
| Sin migración o lectura fallida (`useGroup.ts`) | la web de siempre: sin pestaña, sin tarjeta y sin avisos |

`booking_queue` guarda solo las horas propias; las del grupo se juntan en pantalla (`group.ts`) y nunca se escriben ahí.

## 4. Reglas de comportamiento visibles

**Cuenta y acceso**
- Dos modos de sesión: Supabase (por defecto) y `local` (`VITE_BACKEND=local`), que salta la puerta, los botones de cuenta y el tiempo real (`web/src/components/AuthGate.tsx:65`; `web/src/App.tsx:215,250`).
- La contraseña de la cuenta exige mínimo 6 caracteres (`web/src/components/SignIn.tsx:92`) y hay traducción si Supabase la rechaza (§2.13).
- El campo de correo usa `autocomplete="email"`; la contraseña de cuenta `current-password`/`new-password`; los campos UPV usan `off`/`new-password` a propósito para que el gestor no los confunda con el acceso (`web/src/components/CredentialsForm.tsx:85-91`).
- La contraseña UPV se muestra/oculta con el mismo botón de ojo en ambos formularios.
- El usuario UPV se recorta (espacios fuera) antes de guardar; la contraseña UPV se guarda tal cual (`web/src/components/CredentialsForm.tsx:64`).
- Las credenciales UPV se sellan en el navegador (libsodium, carga perezosa al enviar) y solo se abren en GitHub Actions (`web/src/seal.ts:1-4`); sin clave pública configurada, error (§2.13).
- Cerrar sesión solo existe con Supabase y está en la cabecera (`web/src/App.tsx:266-274`).

**Cola, límites y reserva**
- Límites por defecto: 10 sesiones en total y 6 por actividad (`web/src/api/supabase.ts:219`), pueden venir de la configuración remota (`web/src/api/supabase.ts:221-240`).
- «En la cola» cuenta 1 por reserva: las alternativas no suman (`web/src/scheduleView.ts:101-103`; `web/src/api/supabase.ts:298-299`).
- Al llegar al máximo por actividad, las franjas que no están en la cola se deshabilitan; quitar siempre se puede (`web/src/components/DayRail.tsx:76`).
- La etiqueta de la primera fila de burbujas es literalmente "Musculación" cuando el máximo es 6 y "Esta actividad" en cualquier otro caso (`web/src/components/QueuePanel.tsx:123`).
- Guardar es optimista: la pantalla cambia primero y revierte si el servidor rechaza (`web/src/App.tsx:129-152`). Mientras guarda, botones de franja y de quitar deshabilitados.
- Desde la web solo se añaden grupos preferidos sin alternativas (`web/src/App.tsx:167`); las alternativas se muestran si ya venían guardadas (en la cola y en el detalle "Alternativa de la reserva N") y al quitar un grupo se limpia también de las alternativas de las demás reservas (`web/src/App.tsx:161-162`).
- El orden de la cola es el orden en que se añadió; el rango se pinta en cada fila (`web/src/components/QueuePanel.tsx:165-173`).
- Programación de ejemplo/local tiene el mismo comportamiento salvo el refresco síncrono y la barra demo.
- Las notificaciones por correo solo cambian el sufijo de un texto; no hay interruptor en la web (el valor viene de la configuración, `web/src/components/QueuePanel.tsx:114`).
- Inscrito esta semana (en la tabla de la UPV) no cuenta para la reserva del sábado: se muestra como etiqueta y como aviso en la cola, pero la franja se puede volver a reservar («Reservar de nuevo») (`web/src/scheduleView.ts:110-112`; `web/src/components/DayRail.tsx:77,89-95`).
- «Inscribirse ya» (plazas de la semana en curso) está deshabilitado siempre, con "Próximamente" (`web/src/components/DayRail.tsx:97-105`).

**Horario, festivos y semana reservada**
- La tabla de la UPV es la semana en curso; la cola reserva la siguiente. Los festivos que la tabla oculta se rellenan por calendario (`web/src/week.ts:75-122` `completeWeek`).
- La semana empieza en lunes; un sábado de ejecución reserva el lunes siguiente (`web/src/week.ts:58-62`).
- Solo hay 6 festivos cargados, del 2026-10-09 al 2027-01-06 (`web/src/week.ts:20-27`). Fuera de ese rango no hay cierre por festivo en la web.
- Día festivo de la semana reservada: se pinta con sus grupos si los hay, pero no se puede añadir (`blocked` por `closed`); nota "Festivo" en el selector.
- Día festivo de la semana actual ocultado por la UPV: se muestran los grupos habituales de esa actividad (plantilla capturada: 15 franjas de 07:35 a 21:30−22:30, solo para Musculación Vera `codacti 21948`, `web/src/typicalWeek.ts:11-32`) marcados como no disponibles, con el aviso «Horarios habituales…». Si no hay plantilla, día vacío con el aviso «Aún no hay grupos…».
- Al cargar, el día seleccionado es el primero que ya tiene algo tuyo en la cola o, si no, el primero abierto (`web/src/App.tsx:117-122`).
- Los días se ordenan lunes→domingo aceptando nombres en castellano y valenciano y con/sin tilde; un día desconocido va el último y sin día se llama "Sin día" (`web/src/scheduleView.ts:13-32`).

**Zona horaria y cuenta atrás**
- Todo «hoy», «sábado 10:01» y el día de la semana se leen en la zona de la UPV, por defecto "Europe/Madrid" (`web/src/zone.ts:8`), no en la del navegador; la configuración puede traer otra (`web/src/api/supabase.ts:234`).
- Ventana por defecto: sábado, abre 10:01, cierra 10:04, reintento 5 s (`web/src/api/supabase.ts:213-218`).
- Los cambios dejan de contar para la ejecución de hoy 60 s antes de la apertura (se vuelve a leer la cola un minuto antes); desde 20 min antes se muestra el aviso «Los cambios hasta las HH:MM…»; en el minuto previo y hasta el cierre, el aviso «ya está en marcha…». Editar sigue siendo posible en todo momento (`web/src/nextRun.ts:45-82`; `web/src/components/RunNotice.tsx:4-8`).
- La cuenta atrás se actualiza cada segundo mostrando horas totales (no días): "70:45:53" (`web/src/components/NextRun.tsx:27-30`; `web/src/nextRun.ts:103-111`).
- El reloj de la página se refresca al cambiar el minuto y al volver la pestaña a visible (`web/src/useClock.ts:11-31`); el día «hoy» se recalcula en la zona UPV.

**Refresco del horario**
- Local: petición síncrona con `?refresh=true` al pulsar actualizar (`web/src/App.tsx:177-184`).
- Supabase: el botón dispara la Edge Function; el resultado llega por tiempo real 1−2 min después y entonces se recarga (`web/src/App.tsx:185-189`; `web/src/api/useRefreshStatus.ts:144-156`). Al guardar credenciales se dispara con el disparador exento del límite manual.
- El refresco manual está limitado en el servidor (5 min según el comentario `web/src/api/useRefreshStatus.ts:29-31`); el de inicio de sesión se dispara una sola vez por sesión y su limitación (6 h) es silenciosa: si no se despacha, se deja de mostrar la carga (`web/src/api/useRefreshStatus.ts:113-134`).
- Si un refresco ya estaba pendiente al abrir la web, se consulta y se refleja (`web/src/api/useRefreshStatus.ts:100-111`).
- Solo la última carga puede escribir en pantalla: una respuesta lenta no pisa a una más nueva (`web/src/App.tsx:57-73`).

**Amigos y tiempo real**
- El código de amigo tiene 8 caracteres; se pasa a mayúsculas, se le quitan los espacios y se corta a 8 (`web/src/friendsMessages.ts:7`; `web/src/components/AddFriend.tsx:81`). Se muestra agrupado en bloques de 4 (`web/src/friendsMessages.ts:28-29`).
- Escribir tu propio código completo lo rechaza al momento, sin petición (`web/src/components/AddFriend.tsx:34-36`).
- El botón de enviar se despierta solo con el código completo y no se deshabilita durante el envío (el gestor ignora el segundo toque) (`web/src/components/AddFriend.tsx:86-93`).
- Un amigo solo se ve en la semana de amigos si la amistad está aceptada; las solicitudes enviadas y recibidas no enseñan su cola (solo códigos preferidos: `web/src/api/supabase.ts:374-394`, `web/src/friendsWeek.ts:82-92`).
- La «coincidencia» ignora las alternativas: compara solo los grupos preferidos propios y del amigo que se solapan en día y hora (`web/src/friendsWeek.ts:103-113`).
- En la semana de amigos, los tramos que se tocan o solapan se unen en una sola burbuja (`web/src/friendsWeek.ts:61-70`); solo se ven lunes a viernes.
- La insignia de la cabecera cuenta solicitudes recibidas y «salta» cuando suben (`web/src/components/FriendsButton.tsx:20-25`).
- Tiempo real: suscripción a `friendships` con relectura agrupada (250 ms), relectura cada 90 s con la pestaña visible y al volver al primer plano; reconectar la suscripción fuerza una relectura (`web/src/api/useFriends.ts:60-65,145-173`).
- Los avisos (solo solicitud recibida o aceptada por otro) duran 5 s y resaltan la fila 2 s (`web/src/api/useFriends.ts:64-65,86-94`); con el diálogo abierto, el aviso global enmudece y lo muestra el diálogo (`web/src/components/FriendsLive.tsx:7-13`; `web/src/App.tsx:215`).
- Eliminar a un amigo pide confirmación con segunda pulsación; se cancela a los 4 s o al perder el foco (`web/src/components/FriendRow.tsx:5,113-131`).
- La semana de amigos se puede cerrar y el estado se recuerda (`upv-auto-friends-open`, abierto por defecto) (`web/src/components/FriendsWeek.tsx:13,25-39`). Se enseñan como máximo 3 avatares y el resto como "+n" (`web/src/components/FriendsWeek.tsx:14,71-73`).
- Foto: se acepta cualquier imagen, máximo 10 MB; recorte centrado a cuadrado de 128 px, fondo blanco, salida WebP (o JPEG) ≤20000 caracteres en la URL de datos, probando calidades 0.82/0.6/0.4 (`web/src/avatarImage.ts:5-11,53-88`). El alias admite 1−24 caracteres tras recortar (`web/src/api/supabase.ts:361-367`; `FriendsProfile.tsx:10,149`).
- Copiar/compartir usa el portapapeles; el mensaje compartido incluye el enlace de la web (`web/src/components/YourCode.tsx:43-49`).

**Tema**
- Tema claro/oscuro guardado en `localStorage` (`upv-auto-theme`); si no hay, se sigue `prefers-color-scheme` (`web/src/components/ThemeToggle.tsx:11-19`). El `meta theme-color` inicial de la página (claro) se sincroniza al tema activo (`web/src/components/ThemeToggle.tsx:31-35`).
- Solo durante el cambio (clase `theming`, 360 ms) los colores hacen fundido; en reposo las transiciones son instantáneas para que el hover no se arrastre (`web/src/components/ThemeToggle.tsx:38-41`; `web/src/styles.css:1-3`).

**Accesibilidad que ya existe**
- Foco visible global: contorno 2 px del color de acento con 2 px de separación (`web/src/styles.css:118-121`); excepción expresa: el diálogo de amigos enfocado por programa no muestra contorno (`web/src/styles.css:307-310`). Los campos tienen su propio `:focus-visible` (`web/src/styles.css:1418`).
- Diálogos (`CredentialsDialog` y `FriendsDialog`): al abrir, el foco entra en la tarjeta; al cerrar, vuelve al botón que lo abrió; `Tab`/`Shift+Tab` quedan dentro (trampa de foco); `Escape` cierra (`web/src/components/CredentialsDialog.tsx:15-43`; `web/src/components/FriendsDialog.tsx:33-65`).
- Cerrar pulsando el fondo: solo el diálogo de amigos (también exige que la pulsación empezara en el fondo); el de credenciales solo cierra con Escape o «Cancelar» (`web/src/components/FriendsDialog.tsx:73-81`; `web/src/components/CredentialsDialog.tsx:45-66`).
- Pestañas de amigos: patrón `tablist`/`tab`/`tabpanel` con `aria-selected`, `aria-controls` y `aria-labelledby`; un solo paso de Tab para todo el control y flechas ←/→, Inicio y Fin mueven y seleccionan (`web/src/components/FriendsTabs.tsx:40-51,53-88`).
- Aviso al lector de pantalla: errores de formulario con `role="alert"` `aria-live="assertive"` (`web/src/components/SignIn.tsx:109`; `web/src/components/CredentialsForm.tsx:125`); éxitos y avisos con `role="status"` (`web/src/components/SignIn.tsx:115`; `web/src/components/RunNotice.tsx:14,25`); región viva de amigos con `aria-live="polite"` `aria-atomic` (`web/src/components/FriendsLive.tsx:9`); `role="timer"` en la cuenta atrás (`web/src/components/NextRun.tsx:42`); `role="img"` con `aria-label` en burbujas de límite y de la semana de amigos (`web/src/components/LimitBubbles.tsx:27-28`; `web/src/components/FriendsWeek.tsx:151-153`); tabla completa con `role="table/row/columnheader/rowheader/cell"` en la semana de amigos (`web/src/components/FriendsWeek.tsx:116-164`); `role="note"` en el aviso de día festivo/habitual (`web/src/components/DayRail.tsx:34`).
- Los botones de franja llevan `aria-label` con verbo + hora para que el lector oiga qué franja (`web/src/components/DayRail.tsx:110-111`); los iconos son decorativos (`aria-hidden`, `web/src/components/icons.tsx:14`) y los avatares también (el nombre va al lado) (`web/src/components/Avatar.tsx:47-52`); las copias duplicadas del selector de semana y de la cola al salir se ocultan al lector (`web/src/components/WeekBar.tsx:105-110`; `web/src/components/QueuePanel.tsx:169`).
- Clase `visually-hidden` para texto solo-lector (`web/src/styles.css:970`).
- Altura táctil: con puntero grueso, los controles del diálogo miden al menos 44 px (`web/src/styles.css:650-659`); en escritorio no.
- `prefers-reduced-motion`: 4 bloques que anulan viajes, giros y filas animadas dejando fundidos de 150 ms (`web/src/styles.css:290,682,1607,1799`); `prefers-reduced-transparency`: la barra móvil pierde el desenfoque (`web/src/styles.css:1587-1592`); el avatar comprueba `prefers-reduced-motion` en JS antes de fundir la foto nueva (`web/src/components/Avatar.tsx:4-6,40`).
- Los números usan cifras tabulares (`.num`, `web/src/styles.css:108-110`).

## 5. Valores reales del CSS

Fuente: `web/src/styles.css` (1830 líneas) + estilos en línea de los `.tsx`. Frecuencias contadas con regex (Python): declaraciones por propiedad (`prop: valor;`), valores literales y usos `var(--x)`. Totales por propiedad (script): `display` ×74, `color` ×65, `background` ×59, `gap` ×51, `padding` ×42, `align-items` ×41, `font-size` ×41, `border-radius` ×39, `transform` ×33, `transition` ×31, `position` ×29, `font-weight` ×25, `width` ×25, `opacity` ×25, `justify-content` ×23, `box-shadow` ×23, `flex` ×21, `animation` ×20, `height` ×18, `flex-direction` ×18, `min-height` ×18, `min-width` ×16, `margin` ×12, `border` ×12, `line-height` ×11.

### 5.1 Variables de tema (claro / oscuro) y usos

Definidas en `web/src/styles.css:4-32` (claro, `:root`) y `web/src/styles.css:34-57` (oscuro, `:root[data-theme="dark"]`). «Usos» = apariciones de `var(--x)` en todo el CSS.

| Variable | Claro | Oscuro | Usos `var()` |
|---|---|---|---|
| `--bg` | `#eef1f6` | `#1c202b` | 3 |
| `--card` | `#ffffff` | `#262b38` | 14 |
| `--ink` | `#1e2330` | `#eef0f5` | 9 |
| `--body` | `#454b59` | `#c5cad6` | 5 |
| `--muted` | `#5c6371` | `#a3a9b7` | 21 |
| `--accent` | `#c23f5a` | `#f08a9b` | 12 |
| `--accent-ink` | `#b3374f` | `#f4a0ae` | 13 |
| `--accent-soft` | `#fce9ee` | `#3a2c37` | 14 |
| `--accent-line` | `#f0c2cc` | `#5e3e4a` | 4 |
| `--ok` | `#2e7552` | `#86d3a9` | 9 |
| `--ok-bg` | `#e3f2ea` | `#23372f` | 5 |
| `--ok-line` | `#bcdfcb` | `#3c6450` | 2 |
| `--warn-bg` | `#fff3e6` | `#3a3326` | 3 |
| `--warn-ink` | `#8a4b12` | `#e8c79a` | 3 |
| `--line` | `#dfe3ea` | `#333948` | 7 |
| `--dot-empty` | `#9aa2b0` | `#6b7386` | 1 |
| `--shadow` | `0 1px 2px rgba(30, 35, 48, 0.06), 0 8px 24px rgba(30, 35, 48, 0.05)` | `0 1px 0 rgba(255, 255, 255, 0.03)` | 7 |
| `--knob` | `#ffffff` | `#262b38` | 1 |
| `--knob-ink` | `#c23f5a` | `#f4a0ae` | 1 |
| `--switch` | `#e2e6ee` | `#333948` | 4 |
| `--spring` | `cubic-bezier(0.32, 0.72, 0, 1)` | — (solo claro) | 1 |
| `--ease-out` | `cubic-bezier(0.22, 1, 0.36, 1)` | — | 46 |
| `--ease-in-out` | `cubic-bezier(0.65, 0, 0.35, 1)` | — | 2 |

Variables locales (no son de tema): `--fd-pad: 24px` en el diálogo de amigos (`web/src/styles.css:300`), 18px a ≤380px (`web/src/styles.css:670`), usada 3 veces; `--hl: var(--accent-line)` (`web/src/styles.css:451`), usada 2; `--knob-x: 0px`/`36px` según tema (`web/src/styles.css:720,737`), usada 2; `--size` la pone `Avatar` en línea (28 px por defecto, `web/src/components/Avatar.tsx:19,50`), usada 3; `--n`/`--i` las pone `FriendsTabs` (usadas 2 c/u); `--i` en `FriendsWeek` para escalonar filas; `--clip-left`/`--clip-right` registradas con `@property` para la píldora del selector de semana (`web/src/styles.css:1723-1732`); `--shadow-lg` se referencia una vez como `var(--shadow-lg, var(--shadow))` (`web/src/styles.css:224`) pero no está definida en ningún sitio (siempre manda el respaldo).

`color-scheme: light|dark` acompaña a cada tema (`web/src/styles.css:31,56`).

### 5.2 Colores literales (fuera de variables)

Hex en todo el CSS (script): `#fff` ×4 (texto sobre acento/insignia), `#ffffff` ×2 (definiciones de `--card`/`--knob` en claro), `#c23f5a` ×2 (`--accent` y `--knob-ink` en claro), `#262b38` ×2 (`--card` y `--knob` en oscuro), `#f4a0ae` ×2 (`--accent-ink` y `--knob-ink` en oscuro), `#333948` ×2 (`--line` y `--switch` en oscuro), y ×1 cada uno: `#eef1f6`, `#1e2330`, `#454b59`, `#5c6371`, `#b3374f`, `#fce9ee`, `#f0c2cc`, `#2e7552`, `#e3f2ea`, `#bcdfcb`, `#fff3e6`, `#8a4b12`, `#dfe3ea`, `#9aa2b0`, `#e2e6ee`, `#1c202b`, `#eef0f5`, `#c5cad6`, `#a3a9b7`, `#f08a9b`, `#3a2c37`, `#5e3e4a`, `#86d3a9`, `#23372f`, `#3c6450`, `#3a3326`, `#e8c79a`, `#6b7386`. Es decir: casi todos los hex del archivo son las definiciones de variables de §5.1; fuera de ahí solo `#fff` ×4 se usa como valor directo.

Mismo color, dos notaciones: `#fff` (×4, en `color:`) y `#ffffff` (×2, en definiciones). Fuera del CSS, el mismo `#eef1f6`/`#1c202b` se repite en `ThemeToggle` (`web/src/components/ThemeToggle.tsx:9`) y `#fff` en el lienzo de la foto (`web/src/avatarImage.ts:67`), y `#eef1f6` como `theme-color` inicial (`web/index.html:11`).

`rgba()` (script, ×6 valores): `rgba(127, 127, 127, 0.14)` ×2 (esqueletos), `rgba(127, 127, 127, 0.18)` ×1 (fondo del `code` demo), `rgba(30, 35, 48, 0.06)` ×1 y `rgba(30, 35, 48, 0.05)` ×1 (sombra en claro), `rgba(255, 255, 255, 0.03)` ×1 (sombra en oscuro), `rgba(20, 24, 34, 0.18)` ×1 (perilla del interruptor). Sin `hsl`/`hsla` (×0).

Otros colores: `color-mix(in srgb, var(--ink) 40%, transparent)` ×1 (fondo de diálogo, `web/src/styles.css:209`), `color-mix(in srgb, var(--card) 86%, transparent)` ×1 (barra móvil, `web/src/styles.css:1580`); `transparent` ×2 como `background`; `currentColor` ×1 como fondo; los iconos usan `stroke: currentColor` (`web/src/components/icons.tsx:10`). Degradados: `linear-gradient(90deg, var(--accent-line), var(--accent-soft), var(--accent-line))` ×1 y `linear-gradient(90deg, var(--card), var(--line), var(--card))` ×1 (brillos de esqueleto).

Usos por propiedad (script): `color:` — `var(--muted)` ×21, `var(--accent-ink)` ×13, `var(--ink)` ×7, `var(--ok)` ×7, `var(--body)` ×5, `#fff` ×4, `var(--warn-ink)` ×3, `inherit` ×3, `var(--knob-ink)`/`var(--bg)` ×1. `background:` — `var(--card)` ×10, `var(--accent-soft)` ×9, `var(--accent)` ×7, `none` ×5, `var(--ok-bg)` ×4, `var(--switch)` ×4, `var(--warn-bg)` ×3, `var(--line)`/`var(--ok)`/`transparent`/`rgba(127, 127, 127, 0.14)` ×2, resto ×1.

Casi iguales a señalar: **claros** — de texto, `--ink #1e2330`, `--body #454b59`, `--muted #5c6371` (tres grises escalonados con ≤22 de diferencia por canal) y `--line #dfe3ea` / `--switch #e2e6ee` / `--bg #eef1f6` muy próximos; **oscuros** — `--ink #eef0f5` es casi el mismo hex que el `--bg` claro `#eef1f6` (difieren en un dígito), `--body #c5cad6` frente a `--muted #a3a9b7`, y `--line` y `--switch` comparten exactamente `#333948`; las sombras grises de esqueleto `rgba(127,127,127,.14)` ×2 frente a `.18` ×1.

### 5.3 Tipografía

- Familia principal (×1): `"Figtree", -apple-system, "Segoe UI", system-ui, sans-serif` (`web/src/styles.css:78`). Se carga de Google Fonts con pesos 400;500;600;700 (`web/index.html:16`).
- Monoespaciada (×1): `ui-monospace, "SFMono-Regular", Consolas, "Liberation Mono", monospace` (`web/src/styles.css:490`, el código de amigo).
- `font-weight`: 600 ×16, 700 ×6, 400 ×3. El 500 se carga pero no aparece declarado en ningún sitio.
- `font-size` en CSS: 13px ×14, 12px ×7, 14px ×6, 11px ×4, 15px ×3, 22px ×2, 17px ×1, 24px ×1, 16px ×1, `clamp(28px, 4.5vw, 40px)` ×1 (título de página), `max(11px, calc(var(--size, 28px) * 0.43))` ×1 (inicial del avatar), más `font: inherit` ×2 en botones.
- `line-height`: 1.45 ×2, 18px ×2 (insignia), 1.5 ×2, y 1.1 ×1 (encabezados h1−h3), 1.25 ×1, 1.3 ×1, 1.4 ×1, 1.15 ×1.
- `letter-spacing`: −0.02em ×1 (encabezados), 0.14em ×1, 0.12em ×1, 0 ×1. Negativos en px solo en tracking de titulares.
- Cifras tabulares: `.num { font-variant-numeric: tabular-nums }` ×1 y aplicada puntualmente vía clase.

Estilos en línea de tipografía (tsx): `fontSize: 17` (`QueuePanel.tsx:164`), `15` ×4 (`App.tsx:331`, `DayRail.tsx:55`, `QueuePanel.tsx:108`, `QueuePanel.tsx:177`), `14` ×3 (`DayRail.tsx:35` aviso, `QueuePanel.tsx:97`, `QueuePanel.tsx:202`), `13` ×2 (`LimitBubbles.tsx:18`, `QueuePanel.tsx:121`), `12` ×3 (`App.tsx:336`, `QueuePanel.tsx:137`, `QueuePanel.tsx:180`); `fontWeight: 600` ×5 (`App.tsx:331`, `LimitBubbles.tsx:19`, `QueuePanel.tsx:97,164,177`); `lineHeight: 1.5` ×2 (`QueuePanel.tsx:108,137`), `1.45` ×2 (`DayRail.tsx:44` aviso, `QueuePanel.tsx:152` inscrito).

### 5.4 Espacios (margin / padding / gap)

Declaraciones (script): `margin` ×12 (valores: `0` ×7, `0 auto` ×1, `0 -8px` ×1, `−1px` ×1, `1px 0` ×1, `−4px 16px 16px` ×1), `margin-top` ×3 (`2px` ×2, `1px` ×1), `margin-left` ×2 (`auto`, `−8px`), `margin-right`/`margin-bottom` ×1 c/u (`−8px`, `−22px`).

Padding: `padding` ×42 (valores más repetidos: `0` ×7; `24px`, `0 5px`, `4px`, `0 12px`, `14px`, `12px 14px`, `0 14px` ×2 c/u; y 22 valores únicos ×1, entre ellos `28px 40px 48px` del `.shell`, `16px 16px calc(96px + env(safe-area-inset-bottom))` y `12px 16px calc(12px + env(safe-area-inset-bottom))` en móvil), más `padding-bottom` ×1 (8px), `padding-left` ×2 (74px, 60px), `padding-right` ×1 (44px). En línea: `padding: "12px 14px"` (`DayRail.tsx:43`), `"10px 12px"` (`QueuePanel.tsx:151`), `margin: "10px 0 0"` (`QueuePanel.tsx:108`), `margin: 0` (`QueuePanel.tsx:202`), `paddingBottom: 6` (`QueuePanel.tsx:164`).

Gap ×51: `8px` ×16, `6px` ×6, `10px` ×5, `20px` ×4, `14px`/`12px`/`16px`/`4px` ×3 c/u, `36px` ×1, `12px 16px` ×1, `22px` ×1, `5px` ×1, `2px` ×1, `8px 10px` ×1, `7px` ×1, `3px` ×1. En línea: `gap: 12` (`App.tsx:233`), `20` (`App.tsx:280`), `8` ×5 (`App.tsx:300`, `DayRail.tsx:38`, `LimitBubbles.tsx:17`, `QueuePanel.tsx:100,146`), `16` (`QueuePanel.tsx:120`), `2` ×2 (`App.tsx:330`, `QueuePanel.tsx:175`), `3` (`DayRail.tsx:84`).

Todos los valores en px que aparecen en el CSS (script, tokens `Npx`): 12px ×31, 8px ×25, 16px ×23, 14px ×21, 44px ×18, 2px ×16, 13px ×14, 4px ×14, 10px ×12, 6px ×12, 18px ×12, 999px ×10, 1px ×10, 11px ×7, 22px ×6, 40px ×6, 1.5px ×5, 5px ×5, 24px ×5, 28px ×5, 36px ×5, 380px ×5, además de −8px ×4, 30px ×3, 15px ×3, 62px ×4, 0px ×3, 3px ×2, 20px ×10, 34px ×2, 76px ×2, 96px ×2 y únicos ×1 (−74, −60, −22, −16, −4, −2, −1, 7, 17, 32, 42, 46, 48, 52, 54, 60, 74, 80, 100, 104, 150, 340, 420, 900, 1440). En rem/em solo aparecen los tracking (`−0.02em`, `0.14em`, `0.12em`, ×1 c/u).

### 5.5 Radios

`border-radius` ×39 (script): `999px` ×10 (pastillas, insignias, interruptor, botones circulares), `50%` ×7 (círculos: perilla, nodos, burbujas, avatares), `16px` ×5 (tarjetas, demo, esqueletos), `12px` ×4, `22px` ×3, `10px` ×2, y ×1: `11px` (marca), `6px` (código demo), `20px` (tarjeta de diálogo), `14px`, `8px`, `2px`, `1px`, `0 12px 12px 0`. En línea, `borderRadius: 12` ×2 (`DayRail.tsx:42` aviso, `QueuePanel.tsx:150` inscrito) — mismo valor 12 que el CSS pero declarado aparte.

### 5.6 Sombras

`box-shadow` ×23 (script): `var(--shadow)` ×6; `inset 0 0 0 1.5px var(--ok-line)` ×2; `inset 0 0 0 2px var(--accent)` ×2; `none` ×2; y ×1: `var(--shadow-lg, var(--shadow))`, `0 0 0 2px var(--bg)` (insignia), `0 2px 6px rgba(20, 24, 34, 0.18)` (perilla), `0 0 0 4px var(--accent-soft)`, `0 0 0 4px var(--ok-bg)`, `inset 0 0 0 1.5px var(--accent-line)`, `0 0 0 2px var(--card)`, `inset 0 0 0 1.5px var(--line)`, `inset 0 0 0 2px var(--dot-empty)`, `0 0 0 3px var(--accent-soft)`. La sombra de tarjeta es la variable `--shadow` de §5.1 (doble sombra en claro, una línea en oscuro).

### 5.7 Animaciones y transiciones

`@keyframes` ×9: `badge-pop` (`web/src/styles.css:279`), `fd-fade` (`web/src/styles.css:417`), `fd-enter` (`web/src/styles.css:626`), `fd-highlight` (`web/src/styles.css:639`), `avatar-in` (`web/src/styles.css:1116`), `shimmer` (`web/src/styles.css:1303`), `spin` (`web/src/styles.css:1662`), `ripple` (`web/src/styles.css:1767`), `drain` (`web/src/styles.css:1788`). Entradas con `@starting-style` ×11 (`web/src/styles.css:213,227,1239,1327,1344,1369,1466,1619,1691,1713,1748`).

`animation` ×20: `none` ×7; `shimmer 1.4s linear infinite` ×2; `fd-fade 150ms linear both` ×2; y ×1: `badge-pop 220ms var(--ease-out)`, `fd-fade 150ms var(--ease-out)`, `fd-enter 220ms var(--ease-out) both` (y combinada con highlight), `fd-highlight 1600ms var(--ease-out) both`, `avatar-in 180ms var(--ease-out)`, `spin 800ms linear infinite`, `ripple 420ms var(--ease-out) forwards`, `drain 320ms var(--ease-out) forwards`.

`transition` ×31: repiten `color 160ms ease, transform 120ms var(--ease-out)` ×3; `none` ×3; `opacity 220ms var(--ease-out), transform 220ms var(--ease-out)` ×3; `opacity 150ms linear` ×3; `opacity 180ms var(--ease-out)` ×2; `transform 200ms var(--ease-out)` ×2; `opacity 180ms var(--ease-out), transform 180ms var(--ease-out)` ×2; el resto ×1, entre ellos `border-color 160ms ease, box-shadow 160ms ease`, `background-color 160ms ease, box-shadow 160ms ease`, `grid-template-rows 220ms var(--ease-out)`, `grid-template-rows 260ms var(--ease-in-out)`, `visibility 0s linear 220ms`, más `transition-delay` ×4 y `transition-timing-function` ×1 (la píldora de semana vía JS: 340 ms de borde + 120 ms de retraso en `web/src/components/WeekBar.tsx:18-19,73-85`, fuera de esta cuenta).

Duraciones en el CSS (script, tokens `Nms`/`Ns`): 220ms ×13, 150ms ×10, 180ms ×9, 160ms ×9, 120ms ×5, 200ms ×5, 300ms ×4, 260ms ×4, 0ms ×3, 1.4s ×2, 1600ms ×2, 0s ×2, 280ms ×2, 40ms/800ms/420ms/320ms ×1.

Curvas: la palabra `ease` aparece ×59 y `linear` ×11 como valor de temporización (script), conviviendo con `var(--ease-out)` ×46 usos, `var(--ease-in-out)` ×2 y `var(--spring)` ×1. Valores literales de curva mezclados con variables en las mismas utilidades (p. ej. `160ms ease` junto a `120ms var(--ease-out)`).

Duraciones en JS que acompañan al CSS (no salen del conteo CSS): salida de fila de cola 260 ms (`web/src/components/QueuePanel.tsx:20`), aviso de burbuja añadida 450 ms y de quitada 400 ms (`web/src/App.tsx:141,144`), confirmación de eliminar amigo 4 s (`web/src/components/FriendRow.tsx:5`), notas de perfil 1.5 s (`web/src/components/FriendsProfile.tsx:9`), aviso de copiado 2 s (`web/src/components/YourCode.tsx:5`), envío de solicitud 6 s (`web/src/components/AddFriend.tsx:6`), aviso de amigos 5 s y resaltado 2 s (`web/src/api/useFriends.ts:64-65`), fundido de tema 360 ms (`web/src/components/ThemeToggle.tsx:41`), cuenta atrás 1 s (`web/src/components/NextRun.tsx:28`), reloj 60 s (`web/src/useClock.ts:3`).

### 5.8 Puntos de corte y medios

- `@media (max-width: 900px)` ×1 (`web/src/styles.css:1517`): una columna, barra móvil visible, botones de acción a ancho completo, etiqueta de inscrito oculta, cabecera sin botón de escritorio.
- `@media (max-width: 380px)` ×2 (`web/src/styles.css:668,1246`): el diálogo baja su relleno a 18px y la sección de solicitudes se compacta; también toca la semana de amigos.
- `@media (max-width: 340px)` ×1 (`web/src/styles.css:676`): en «añadir amigo» el botón ocupa toda la línea.
- `@media (pointer: coarse)` ×1 (`web/src/styles.css:650`): objetivos ≥44 px en el diálogo.
- `@media (hover: hover) and (pointer: fine)` ×2 (`web/src/styles.css:660,1594`): brillos al pasar el ratón (`brightness(1.05)` ×1, `brightness(0.98)` ×1).
- `@media (prefers-reduced-motion: reduce)` ×4 (`web/src/styles.css:290,682,1607,1799`).
- `@media (prefers-reduced-transparency: reduce)` ×1 (`web/src/styles.css:1587`).
- Sin puntos `min-width`: el diseño crece desde móvil y solo usa los tres cortes `max-width` de arriba. Ancho máximo de la app: 1440px (`.shell`, `web/src/styles.css:125`), columna lateral 380px en escritorio (`web/src/styles.css:129`), diálogos 380px/420px (`web/src/styles.css:220,301`).

### 5.9 Estilos en línea (resumen)

Además de lo ya citado en las subsecciones, quedan: contenedor de cabecera `display:flex; alignItems:center; gap:12` (`web/src/App.tsx:233`); columna principal `flexDirection:column; gap:20` (`web/src/App.tsx:280`); esqueleto en columna `gap:8` (`web/src/App.tsx:300`); barra móvil inferior `flexDirection:column; gap:2` con el contador `fontSize:15; fontWeight:600` y la línea de próxima ejecución `fontSize:12; color:"var(--muted)"` (`web/src/App.tsx:330-336`); variables CSS inyectadas `--size` (`Avatar.tsx:50`), `--n`/`--i` (`FriendsTabs.tsx:59`), `--i` (`FriendsWeek.tsx:137`), `--clip-left`/`--clip-right` + duraciones/retrasos (`WeekBar.tsx:75-87`); posición del interruptor `left:12`/`right:12` (`ThemeToggle.tsx:49,52`); altura de esqueleto dinámica (`QueuePanelSkeleton.tsx:14`). El resto de estilos en línea son los de tipografía/espacios ya listados en §5.3−5.4. Los iconos reciben `size` numérico (14, 15, 16, 18) como prop, no como estilo.

## 6. Iconos e imágenes

Librería: `web/src/components/icons.tsx` (17 iconos, SVG de trazo `viewBox 0 0 24 24`, `fill:none`, `stroke:currentColor`, `aria-hidden:true` en la base — `icons.tsx:5-15`). Grosor base 1.8; con 2: `Chevron`, `Check`, `Plus`, `Minus`, `Sun`, `Moon`, `Close`. Tamaño por defecto entre paréntesis. Usos contados por script (apariciones como `<Icono` en los `.tsx`):

| Icono | Def. | Dónde se usa |
|---|---|---|
| `Clock` (18) | `icons.tsx:17` | Marca de la cabecera y de la puerta (`App.tsx:229`; `AuthGate.tsx:72`), tarjeta de próxima ejecución (`QueuePanel.tsx:106`), aviso «cambios hasta las…» (`RunNotice.tsx:26`). |
| `Key` (18) | `icons.tsx:24` | Botón de credenciales UPV de la cabecera (`App.tsx:264`). |
| `People` (18) | `icons.tsx:33` | Botón de amigos de la cabecera (`FriendsButton.tsx:39`). |
| `Chevron` (16) | `icons.tsx:42` | Cabecera plegable de la semana de amigos (`FriendsWeek.tsx:110`). |
| `SignOut` (18) | `icons.tsx:48` | Cerrar sesión (`App.tsx:273`). |
| `Check` (16) | `icons.tsx:56` | Inscrito/filas con éxito: etiqueta de inscrito (`DayRail.tsx:94`), aviso de la cola (`QueuePanel.tsx:155`), ✓ de envío (`AddFriend.tsx:114`), ✓ de foto/alias (`FriendsProfile.tsx:134,172`), ✓ de copiado (`YourCode.tsx:61`). |
| `Plus` (16) | `icons.tsx:62` | Botón «Reservar» sin añadir (`DayRail.tsx:122`). |
| `Minus` (16) | `icons.tsx:68` | Botón «Quitar» de franja (`DayRail.tsx:122`) y quitar de la cola (`QueuePanel.tsx:195`). |
| `Refresh` (16) | `icons.tsx:74` | Girando al actualizar/cargar: cabecera y móvil (`App.tsx:236,340`), puerta (`AuthGate.tsx:82`), accesos (`SignIn.tsx:122`, `CredentialsForm.tsx:133`, `AddFriend.tsx:96`), perfil (`FriendsProfile.tsx:15`). |
| `Sun` (16) | `icons.tsx:81` | Interruptor de tema, iconos de pista y perilla (`ThemeToggle.tsx:50,57`). |
| `Moon` (16) | `icons.tsx:88` | Interruptor de tema, iconos de pista y perilla (`ThemeToggle.tsx:53,60`). |
| `Shield` (15) | `icons.tsx:94` | «Conectado a la UPV» (`App.tsx:246`) y ayuda de sellado (`CredentialsForm.tsx:79`). |
| `Alert` (15) | `icons.tsx:101` | Errores y avisos: demo (`App.tsx:219`), estado de error (`App.tsx:242`), banners (`SignIn.tsx:110`, `CredentialsForm.tsx:126`, `AddFriend.tsx:104`, `ErrorBanner.tsx:8`), aviso de día (`DayRail.tsx:47`), aviso de ejecución (`RunNotice.tsx:15`). |
| `Eye` (16) | `icons.tsx:108` | Mostrar contraseña (`SignIn.tsx:104`, `CredentialsForm.tsx:120`). |
| `EyeOff` (16) | `icons.tsx:115` | Ocultar contraseña (mismos sitios). |
| `Close` (18) | `icons.tsx:123` | Cerrar el diálogo de amigos (`FriendsDialog.tsx:97`). |
| `Bell` (15) | `icons.tsx:129` | Aviso de amigos dentro del diálogo (`FriendsDialog.tsx:125`). |

Imágenes: no hay archivos de imagen en `web/`. La única imagen que se pinta es la foto de perfil del usuario/amigo (URL de datos generada en `web/src/avatarImage.ts`, mostrada por `Avatar` con `loading="lazy"` y `decoding="async"`). Con sin foto, con foto cargando o con error, se pinta la inicial del nombre (o "?" si viene vacío) en un círculo de `--size` px (`web/src/components/Avatar.tsx:45-72`): tamaños usados 36 (fila de amigo, `FriendRow.tsx:31`), 72 (perfil propio, `FriendsProfile.tsx:95`), 24 (semana de amigos, `FriendsWeek.tsx:140`) y 28 por defecto (`Avatar.tsx:19`, cabecera de la semana de amigos).

## 7. Incoherencias que se ven (sin propuesta de diseño)

1. **Mismo blanco, dos notaciones**: `#ffffff` en las variables y `#fff` ×4 como color directo sobre acentos.
2. **Gises casi iguales**: en claro conviven `#1e2330`/`#454b59`/`#5c6371` para texto y `#dfe3ea`/`#e2e6ee`/`#eef1f6` para líneas/fondos; en oscuro `--line` y `--switch` son el mismo `#333948`, y `--ink #eef0f5` se parece a un píxel del `--bg` claro `#eef1f6`.
3. **Valores repetidos en variables distintas**: `#c23f5a` es `--accent` y `--knob-ink` en claro; `#f4a0ae` es `--accent-ink` y `--knob-ink` en oscuro; `#262b38` es `--card` y `--knob` en oscuro.
4. **Radios parecidos para lo mismo**: tarjetas y esqueletos a 16px ×5, 12px ×4, 22px ×3, 10px ×2; avisos a 10px en CSS pero 12px en línea; la marca a 11px; el diálogo a 20px.
5. **`--shadow-lg` no existe**: se usa con respaldo una vez (`styles.css:224`) pero nadie la define; el diálogo siempre acaba en `--shadow`.
6. **Peso 500 cargado y nunca usado**: Figtree llega en 400/500/600/700 y el CSS solo declara 400/600/700.
7. **Duraciones y curvas mezcladas**: `160ms ease` literal convive con `var(--ease-out)` en la misma utilidad; hay tres curvas definidas y `--spring` se usa una sola vez; duraciones de 120−220 ms repartidas en 8 valores distintos.
8. **«Cargando…» en tres sitios** con el mismo texto (puerta, título y próxima ejecución en `App`) y esqueletos distintos por zona.
9. **La cola vacía se dice dos veces** en la misma columna: «Aún no hay nada en la cola.» (tarjeta superior) y «La cola está vacía.» (lista).
10. **El límite se explica dos veces con palabras distintas**: «Has llegado al máximo de esta actividad…» en la cola y «Has llegado al límite de la UPV para esta actividad» como `title` del botón bloqueado.
11. **Textos de sesión caducada repetidos**: «Tu sesión ha caducado. Vuelve a iniciar sesión.» aparece en refresco y en amigos; y «No se pudo procesar la solicitud de actualización.» cubre dos códigos distintos; «dispatch_failed» tiene el mismo texto en la API y en `useRefreshStatus`.
12. **Los textos de red están duplicados** tal cual en `SignIn` y en `CredentialsForm` (funciones `describeAuthError`/`describeSaveError` casi idénticas).
13. **«Cancelar» significa tres cosas**: cerrar el diálogo de credenciales sin guardar, retirar una solicitud enviada y (como `aria-label` de cerrar) convive con «Cerrar» del diálogo de amigos.
14. **La actividad cambia de nombre según el sitio**: el título usa el nombre configurado, pero la etiqueta de las burbujas es «Musculación» a secas si el máximo es 6 (aunque la actividad fuera otra).
15. **El botón de actualizar dice cosas distintas en escritorio y en móvil** («Actualizando…» frente a «Actualizar» fijo) y el estado «Conectado a la UPV» se pinta por defecto, incluso antes de saber nada de la UPV.
16. **Los campos no tienen `placeholder`** en toda la web: se apoyan solo en la etiqueta.
17. **Sin UI para alternativas ni para borrar la cuenta**: la cola puede contener alternativas (y se enseñan), pero no se pueden crear desde la web; `deleteAccount` existe en la API sin botón que la invoque.
18. **Errores en inglés visibles a veces**: varias lecturas lanzan el mensaje crudo de Supabase (configuración, horario, perfil) mientras otras rutas lo traducen; el usuario puede ver inglés según el fallo.
19. **La cabecera de la semana de amigos usa iniciales crípticas** («L», «MA», «MI», «J», «V») que solo se explican con los `aria-label` completos y la leyenda inferior.
20. **Estilos en línea que repiten valores del CSS**: tamaños 12−17 px, radios 12 y gaps declarados en JSX en vez de en clases o variables (p. ej. los avisos de `DayRail` y `QueuePanel`).

## 8. Dudas y huecos para decidir en el rediseño

- ¿Se conserva «Eliminar cuenta» como capacidad si hoy no tiene pantalla (§1.17, §7.17)?
- ¿«Inscribirse ya»/`Próximamente` se mantiene deshabilitado o sale del alcance visual (§2.7)?
- ¿Las alternativas de la cola se siguen enseñando sin poder crearlas desde la web (§4)?
- ¿El peso 500 de Figtree y la variable `--shadow-lg` se usan o se retiran (§7.5−7.6)?
- Los 6 festivos cargados terminan el 2027-01-06: ¿de dónde saldrán los siguientes (§2.12)?

## 9. Método de verificación (resumen)

- Conteo CSS: script Python con regex sobre `web/src/styles.css` (declaraciones `prop: valor;`, hex/rgba/`color-mix`, `var(--x)` y duraciones) y sobre los `.tsx` para estilos en línea e iconos. Comando en el informe de entrega.
- Textos: extracción de nodos JSX `>texto<` y de cadenas literales en español de `web/src` (excluidos comentarios e imports), y comprobación de que cada fragmento candidato aparece en este archivo. Resultado y cifras en el informe de entrega y en el apéndice siguiente una vez ejecutada.

### Apéndice de verificación

Comprobación de textos ejecutada contra este mismo archivo: **212 candidatos distintos encontrados, 212 incluidos, 0 faltantes**. Método del script (Python, regex, temporal fuera del repo): quita comentarios `/* */` y `//`, extrae nodos JSX `>texto<` y literales `"..."`, `'...'` y `` `...` `` de `web/src/**/*.{ts,tsx}` (las plantillas se parten por `${...}` y se comprueban sus fragmentos), y se queda con los candidatos multilabra, con diacríticos/`¿¡` o palabra única en mayúscula inicial, más 10 literales cortos de una palabra verificados a mano en la lectura (`reserva`, `reservas`, `hueco`, `huecos`, `amigo`, `amigos`, `sesión`, `sesiones`, `más`, `upv-auto`). Cada candidato comprobado por presencia literal (normalizando espacios) en este archivo. Se excluyeron 131 apariciones que no son texto visible: rutas SVG de `icons.tsx` (28), nombres de clase CSS (60), claves internas de comparación en inglés y nombres de tecla (18), fragmentos de código o selectores (17), artefactos de la regex JSX sobre genéricos (3), listas de columnas de base de datos (4) y un selector CSS (1). La lectura manual cubre además lo que esas capas no capturan: abreviaturas de meses (`web/src/nextRun.ts:14`), iniciales de columna de la semana de amigos (`web/src/components/FriendsWeek.tsx:18-22`) y la ausencia de `placeholder` en toda la web (§2.3).

Cobertura de componentes comprobada por script: los 25 archivos de `web/src/components/` aparecen nombrados en este documento (los 24 componentes más `icons.tsx`).
