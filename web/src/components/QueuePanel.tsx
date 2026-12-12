import type { ReactNode } from "react";
import type { Booking, Day, Limits } from "../api";
import { LimitBubbles } from "./LimitBubbles";

interface Props {
  bookings: Booking[];
  days: Day[];
  limits: Limits;
  nextRun: ReactNode;
  /** Where the user's friends have booked; sits below the queue. */
  friends?: ReactNode;
  busy: boolean;
  emailNotifications: boolean;
  justAdded: boolean;
  justRemoved: boolean;
  onRemove: (groupCode: string) => void;
}

/** Where a group sits in the week, for showing "Martes · 12:30-13:30". */
function locate(days: Day[], code: string): string {
  for (const day of days) {
    const slot = day.slots.find((candidate) => candidate.code === code);
    if (slot) return `${day.name} · ${slot.time}`;
  }
  return code;
}

/**
 * The side panel (maqueta, función lateral()): the countdown card with the
 * limits, then the queue itself, then the friends' week.
 */
export function QueuePanel({
  bookings,
  days,
  limits,
  nextRun,
  friends,
  busy,
  emailNotifications,
  onRemove,
}: Props) {
  const n = bookings.length;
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
        {n > 0 && (
          <p className="nota cola-resumen">
            {n === 1
              ? "El sábado intentamos reservar esta hora."
              : `El sábado intentamos reservar estas ${n} horas, en el orden de tu cola.`}
            {emailNotifications ? " Te avisamos por correo de cuáles consigues." : ""}
          </p>
        )}
      </section>

      <section className="tarjeta" aria-labelledby="t-cola">
        <h2 id="t-cola">Tu cola</h2>
        {n > 0 ? (
          <ol className="cola">
            {bookings.map((booking, index) => (
              <li key={booking.group_code}>
                <span className="cola__n" aria-hidden="true">
                  {index + 1}
                </span>
                <span className="cola__texto">
                  <strong>{locate(days, booking.group_code)}</strong>
                  <span className="nota">
                    {booking.group_code}
                    {booking.alternatives.length > 0
                      ? ` · si está completo: ${booking.alternatives
                          .map((code) => locate(days, code))
                          .join(", ")}`
                      : ""}
                  </span>
                </span>
                <button
                  className="boton boton--secundario cola__quitar"
                  type="button"
                  onClick={() => onRemove(booking.group_code)}
                  disabled={busy}
                  aria-label={`Quitar ${locate(days, booking.group_code)} de tu cola`}
                >
                  Quitar
                </button>
              </li>
            ))}
          </ol>
        ) : (
          <p className="vacio">Aún no hay nada en tu cola. Toca una hora para añadirla.</p>
        )}
      </section>

      {friends}
    </aside>
  );
}
