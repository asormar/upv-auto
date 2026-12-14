# Contrato de grupos (migración 0012)

Fuente: `supabase/migrations/0012_groups.sql`. Para la web (T58). Todo con la sesión del usuario (`authenticated`); los errores llegan como código estable dentro de `error.message`.

## Funciones
- `get_group() → jsonb`: todo lo que pinta la web en una llamada.
- `list_friends()`: mismas columnas que antes; `group_codes` ya incluye las horas del grupo que le entran.
- Devuelven `void`: `create_group(p_name)`, `delete_group()`, `invite_to_group(p_friendship_id)`, `cancel_group_invitation(p_invitation_id)`, `respond_group_invitation(p_invitation_id, p_accept)`, `leave_group()`, `remove_group_member(p_member_id)`, `set_group_bookings(p_bookings)` (lista entera), `set_group_hour(p_group_code, p_going)`, `dismiss_group_notice()`.

## `get_group()`
```json
{
  "group": {
    "id": "uuid", "name": "Los de la tarde", "is_leader": true, "leader_alias": "Marta", "max_hours": 6,
    "members": [{"id": "m1", "alias": "Marta", "avatar": null, "is_me": true, "is_leader": true}],
    "hours": [{
      "group_code": "MUS001", "alternatives": ["MUS002"],
      "going": ["m1"],
      "not_going": [{"member_id": "m2", "reason": "full"}]
    }],
    "invitations": [{"id": "i1", "alias": "Leo", "avatar": null}],
    "friends": [{"friendship_id": "f1", "alias": "Pau", "avatar": null, "status": "in_other_group"}]
  },
  "invitations": [{"id": "i9", "group_name": "Otro", "leader_alias": "Ana", "member_count": 4,
                   "hours": [{"group_code": "MUS001", "alternatives": ["MUS002"]}]}],
  "notice": {"group_name": "Los de la tarde"},
  "my_hours": [{"group_code": "MUS001", "alternatives": ["MUS002"], "from_group": true, "own": false}],
  "my_no_room": ["MUS003"]
}
```
- Sin grupo, `group` es `null`. Sin aviso, `notice` es `null`.
- `group.invitations` y `group.friends`: solo para el líder; para un miembro son `null`.
- `friends[].status`: `can_invite`, `invited`, `member`, `in_other_group`.
- `not_going[].reason`: de los demás, solo lo recibe el líder (`opted_out`, `full`, `cannot_book`); un miembro recibe `null`. De uno mismo: `opted_out`, `full`, `no_credentials`, `credentials_rejected`.
- `my_hours`: lo que se reservará el sábado, en orden. `from_group` y `own` a la vez = «Del grupo y tuya».
- `booking_queue` guarda solo las horas propias. Las del grupo nunca se copian ahí.

## Tiempo real
Tabla `group_signals` (una fila por usuario, RLS propia): escuchar `INSERT` y `UPDATE` y releer `get_group()`. No hace falta `DELETE`. Cambiar el máximo en `app_settings` no avisa.

## Comportamientos que hay que conocer
- `set_group_hour(código, false)` también quita la hora de `booking_queue` si era propia. «Deshacer» en ese caso: `set_group_hour(código, true)` y volver a guardar la cola anterior.
- El «no voy» se conserva aunque el líder quite la hora y la vuelva a poner (la maqueta lo borra; manda esto).
- No hay que borrar planes B propios al elegir una hora del grupo: la función ya los filtra.
- Una hora del grupo a la que has dicho que no se recupera con `set_group_hour(…, true)`, no añadiéndola a la cola propia.
- La fila de `booking_queue` puede no existir, y una entrada puede no traer `alternatives`.

## Errores
| Código | Cuándo |
|---|---|
| `not_signed_in` | Sin sesión |
| `invalid_group_name` | Vacío, más de 24 caracteres o espacios en los bordes |
| `already_in_group` | Crear o aceptar estando ya en un grupo |
| `not_in_group` / `not_group_leader` / `leader_cannot_leave` | Operación que no toca |
| `friend_not_found` | La amistad no existe ya o está pendiente |
| `already_member` / `already_invited` / `user_in_other_group` | Al invitar |
| `invite_cooldown` | Rechazó hace menos de 24 h |
| `group_full` | 10 entre miembros y pendientes |
| `invite_rate_limited` | 20 invitaciones en una hora |
| `invitation_not_found` | Retirada, ajena o ya respondida |
| `member_not_found` / `cannot_remove_self` | Al expulsar |
| `invalid_bookings`, `bookings_too_large`, `too_many_bookings`, `invalid_group_code`, `duplicate_group_code`, `too_many_alternatives` | `set_group_bookings` |
| `hour_not_in_group` | Quitarse de una hora que ya no es del grupo |
| `invalid_request` | `p_accept` o `p_going` nulos |
