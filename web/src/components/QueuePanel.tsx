import type { ReactNode } from "react";
import type { Limits } from "../api";
import { joinNames, type Hour } from "../group";
import { LimitBubbles } from "./LimitBubbles";
import { SavedMark, type SaveState } from "./SavedMark";
import { Alert, Close, GroupMark } from "./icons";


interface Props {
  /** Everything Saturday tries: the group's hours first, then the user's own. */
  hours: Hour[];
  /** Group hours left out because the user already has the maximum. */
  noRoom: string[];
  /** The group the user was taken out of, until they close the notice. */
  leftGroup: string | null;
  /** «Mar 22 · 13:30-14:30» for a group code (or the code when it is not in the table). */
  label: (code: string) => string;
  /** «Mar 22 · 13:30»: the plan B line names only the start. */
  shortLabel: (code: string) => string;
  /** The hour falls on a holiday of the booked week: Saturday cannot book it (T54). */
  isHoliday: (code: string) => boolean;
  limits: Limits;
  nextRun: ReactNode;
  /** Where the user's friends have booked; sits below the hours. */
  friends?: ReactNode;
  /** The group's card, between the user's hours and the friends' week. */
  group?: ReactNode;
  busy: boolean;
  saveState: SaveState;
  emailNotifications: boolean;
  onRemove: (groupCode: string) => void;
  /** Stop going to a group hour. */
  onLeaveHour: (groupCode: string) => void;
  onDismissLeftGroup: () => void;
  /** Start choosing the plan B of a chosen hour (T53). */
  onPlanB: (groupCode: string) => void;
}

/**
 * The side panel (maqueta, función lateral()): the countdown card with the
 * limits, then the hours chosen for Saturday, the group and the friends' week.
 *
 * No queue and no order on screen (T53, the user's call): Saturday tries
 * every chosen hour at once, so the list has no numbers and no reordering.
 */
export function QueuePanel({
  hours,
  noRoom,
  leftGroup,
  label,
  shortLabel,
  isHoliday,
  limits,
  nextRun,
  friends,
  group,
  busy,
  saveState,
  emailNotifications,
  onRemove,
  onLeaveHour,
  onDismissLeftGroup,
  onPlanB,
}: Props) {
  const n = hours.length;
  const closed = hours.filter((hour) => isHoliday(hour.group_code));
  const groupHolidays = closed.filter((hour) => hour.from_group).length;
  const holidays = closed.length - groupHolidays;
  // What Saturday can actually try: the holiday ones never open (T54).
  const bookable = n - closed.length;
  const fromGroup = hours.filter((hour) => hour.from_group).length - groupHolidays;
  const order =
    fromGroup > 0 && fromGroup < bookable
      ? `, empezando por ${fromGroup === 1 ? "la" : `las ${fromGroup}`} del grupo.`
      : " a la vez.";
  const activityLabel = limits.max_per_activity === 6 ? "Musculación" : "Esta actividad";
  const limitReached = limits.queued >= limits.max_per_activity;

  return (
    <aside className="lateral" aria-label="Tu reserva del sábado">
      <section className="tarjeta">
        {nextRun}
        <div className="limite">
          <LimitBubbles label={activityLabel} used={limits.queued} max={limits.max_per_activity} tiles />
          <LimitBubbles label="Todas las actividades" used={limits.queued} max={limits.max_sessions} />
        </div>
        {limitReached && (
          <p className="aviso aviso--atencion" role="status">
            Has llegado al máximo de {limits.max_per_activity} horas de Musculación: quita una para añadir
            otra.
          </p>
        )}
        {bookable > 0 && (
          <p className="nota cola-resumen">
            {bookable === 1
              ? "El sábado intentamos reservar esta hora."
              : `El sábado intentamos reservar estas ${bookable} horas${order}`}
            {emailNotifications ? " Te avisamos por correo de cuáles consigues." : ""}
          </p>
        )}
      </section>

      <section className="tarjeta" aria-labelledby="t-horas">
        <div className="horas-cabeza">
          <h2 id="t-horas" tabIndex={-1}>
            Tus horas del sábado
          </h2>
          <SavedMark state={saveState} />
        </div>
        {leftGroup !== null && (
          <div className="grupo-aviso" role="status">
            <Alert size={20} />
            <span>
              Ya no estás en <strong>{leftGroup}</strong>. Sus horas han salido de tu lista; las tuyas
              siguen.
            </span>
            <button className="cerrar" type="button" onClick={onDismissLeftGroup} aria-label="Cerrar aviso">
              <Close size={20} />
            </button>
          </div>
        )}
        {noRoom.length > 0 && (
          <div className="grupo-aviso" role="status">
            <Alert size={20} />
            <span>
              {noRoom.length === 1 ? (
                <>
                  No hay sitio para <strong>{shortLabel(noRoom[0])}</strong>, del grupo
                </>
              ) : (
                <>
                  No hay sitio para {noRoom.length} horas del grupo (
                  <strong>{joinNames(noRoom.map(shortLabel))}</strong>)
                </>
              )}
              : ya tienes {n} de {limits.max_per_activity}. No hemos tocado ninguna tuya. Quita una para ir.
            </span>
          </div>
        )}
        {holidays > 0 && (
          <p className="festivo-aviso" role="status">
            {holidays === 1
              ? "1 de tus horas cae en festivo y no se podrá reservar. Quítala y elige otra."
              : `${holidays} de tus horas caen en festivo y no se podrán reservar. Quítalas y elige otras.`}
          </p>
        )}
        {groupHolidays > 0 && (
          <p className="festivo-aviso" role="status">
            {groupHolidays === 1
              ? "1 hora del grupo cae en festivo y este sábado no se podrá reservar."
              : `${groupHolidays} horas del grupo caen en festivo y este sábado no se podrán reservar.`}
          </p>
        )}
        {n > 0 ? (
          <ul className="cola">
            {hours.map((booking) => (
              <li key={booking.group_code}>
                <span
                  className={`cola__punto${isHoliday(booking.group_code) ? " cola__punto--festivo" : ""}`}
                  aria-hidden="true"
                />
                <span className="cola__texto">
                  <strong>{label(booking.group_code)}</strong>
                  {booking.from_group && (
                    <span className="nota grupo-marca">
                      <GroupMark />
                      {booking.own ? "Del grupo y tuya: cuenta una vez" : "Del grupo"}
                    </span>
                  )}
                  {isHoliday(booking.group_code) ? (
                    <span className="nota cola__festivo">Festivo: no se puede reservar</span>
                  ) : booking.alternatives.length > 0 ? (
                    <span className="nota">
                      Si está llena: {booking.alternatives.map(shortLabel).join(", ")}
                    </span>
                  ) : booking.from_group ? null : (
                    <button
                      className="cola__plan"
                      type="button"
                      onClick={() => onPlanB(booking.group_code)}
                      disabled={busy}
                      aria-label={`Añadir plan B a ${label(booking.group_code)}`}
                    >
                      Añadir plan B
                    </button>
                  )}
                </span>
                <button
                  className="boton boton--secundario cola__quitar"
                  type="button"
                  onClick={() => (booking.from_group ? onLeaveHour : onRemove)(booking.group_code)}
                  disabled={busy}
                  aria-label={`${booking.from_group ? "Quitarme de" : "Quitar"} ${label(booking.group_code)}`}
                >
                  {booking.from_group ? "Quitarme" : "Quitar"}
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="vacio">Aún no has elegido ninguna hora. Toca una para añadirla.</p>
        )}
      </section>

      {group}
      {friends}
    </aside>
  );
}
