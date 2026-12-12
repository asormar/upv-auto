import type { ReactNode } from "react";
import type { Booking, Limits } from "../api";
import { LimitBubbles } from "./LimitBubbles";

/** What the last change to the hours is doing, for «Guardando…» / «✓ Guardado» (T53). */
export type SaveState = "idle" | "saving" | "saved";

interface Props {
  bookings: Booking[];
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
  busy: boolean;
  saveState: SaveState;
  emailNotifications: boolean;
  justAdded: boolean;
  justRemoved: boolean;
  onRemove: (groupCode: string) => void;
  /** Start choosing the plan B of a chosen hour (T53). */
  onPlanB: (groupCode: string) => void;
}

/**
 * The side panel (maqueta, función lateral()): the countdown card with the
 * limits, then the hours chosen for Saturday, then the friends' week.
 *
 * No queue and no order on screen (T53, the user's call): Saturday tries
 * every chosen hour at once, so the list has no numbers and no reordering.
 */
export function QueuePanel({
  bookings,
  label,
  shortLabel,
  isHoliday,
  limits,
  nextRun,
  friends,
  busy,
  saveState,
  emailNotifications,
  onRemove,
  onPlanB,
}: Props) {
  const n = bookings.length;
  const holidays = bookings.filter((booking) => isHoliday(booking.group_code)).length;
  // What Saturday can actually try: the holiday ones never open (T54).
  const bookable = n - holidays;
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
              : `El sábado intentamos reservar estas ${bookable} horas a la vez.`}
            {emailNotifications ? " Te avisamos por correo de cuáles consigues." : ""}
          </p>
        )}
      </section>

      <section className="tarjeta" aria-labelledby="t-horas">
        <div className="horas-cabeza">
          <h2 id="t-horas">Tus horas del sábado</h2>
          <span className={`nota guardado guardado--${saveState}`} role="status">
            {saveState === "saving" ? "Guardando…" : saveState === "saved" ? "✓ Guardado" : ""}
          </span>
        </div>
        {holidays > 0 && (
          <p className="festivo-aviso" role="status">
            {holidays === 1
              ? "1 de tus horas cae en festivo y no se podrá reservar. Quítala y elige otra."
              : `${holidays} de tus horas caen en festivo y no se podrán reservar. Quítalas y elige otras.`}
          </p>
        )}
        {n > 0 ? (
          <ul className="cola">
            {bookings.map((booking) => (
              <li key={booking.group_code}>
                <span
                  className={`cola__punto${isHoliday(booking.group_code) ? " cola__punto--festivo" : ""}`}
                  aria-hidden="true"
                />
                <span className="cola__texto">
                  <strong>{label(booking.group_code)}</strong>
                  {isHoliday(booking.group_code) ? (
                    <span className="nota cola__festivo">Festivo: no se puede reservar</span>
                  ) : booking.alternatives.length > 0 ? (
                    <span className="nota">
                      Si está llena: {booking.alternatives.map(shortLabel).join(", ")}
                    </span>
                  ) : (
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
                  onClick={() => onRemove(booking.group_code)}
                  disabled={busy}
                  aria-label={`Quitar ${label(booking.group_code)}`}
                >
                  Quitar
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="vacio">Aún no has elegido ninguna hora. Toca una para añadirla.</p>
        )}
      </section>

      {friends}
    </aside>
  );
}
