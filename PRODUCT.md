# Product

<!-- impeccable:product-schema 1 -->

## Platform
web

## Problema
Las plazas de musculación del polideportivo de Vera (UPV) se abren cada sábado a las 10:00 para la semana siguiente y los grupos buenos se llenan en minutos. Sin upv-auto, cada estudiante tiene que estar delante del ordenador a esa hora, entrar en la intranet y reservar grupo a grupo, a veces mientras la UPV aún sirve la tabla de la semana anterior. upv-auto lo hace solo: cada uno deja su cola de horas preferidas en la web y un proceso reserva para todos el sábado.

## Para quién
Un estudiante de la UPV que va al gimnasio varios días a la semana y no quiere depender de estar conectado el sábado a las 10:00. Entra en la web unas pocas veces: al darse de alta (cuenta y credenciales de la UPV), para elegir o cambiar sus horas durante la semana, y para ver qué ha conseguido y a qué horas van sus amigos. Supuesto (por confirmar en la parada 1): entra sobre todo desde el móvil; hoy hay 3-4 usuarios, amigos del dueño.

## Apetito
2 semanas (decidido por el usuario, 2026-12-09). Mismo contenido y funciones, cara nueva y pantallas ordenadas. Si no cabe, se recorta alcance, no se alarga el plazo.

## Qué no entra
- Funciones nuevas (otras actividades u otros polideportivos, notificaciones push, app nativa).
- Cambios en cómo se reserva, en el proceso del sábado o en el esquema de Supabase.
- Quitar o cambiar un texto, estado o regla de los que recoge INVENTARIO.md sin decisión del usuario.
- Empeorar el rendimiento medido en la fase 4 del PLAN (presupuesto: LCP móvil y peticiones al entrar no suben).

## Riesgos
- Romper un flujo poco visible (amigos en tiempo real, cambio de credenciales, aviso de que la cola ya no cuenta para hoy, festivos): se cubre con el inventario y con la maqueta de todos los estados antes de programar.
- Que el rediseño se coma las 2 semanas en pulido: dirección elegida en la parada 1 y sistema cerrado antes de la maqueta; lo que no quepa se recorta.
- Pocos usuarios para medir: las señales se miden en el propio uso del dueño y sus amigos, y con medidas técnicas.

## Cómo se mide el éxito
Sin decidir (se confirma en la parada 1). Propuesta:
- Elegir o cambiar las horas de la semana en menos de 30 s desde que se abre la web en el móvil (prueba con 3 usuarios reales en la semana siguiente al lanzamiento).
- 0 preguntas de «¿esto se ha guardado?» o «¿qué ha reservado?» en el chat de amigos durante las dos semanas siguientes.
- Verificador a 0 altos y 0 medios y LCP móvil < 1,2 s en producción.
