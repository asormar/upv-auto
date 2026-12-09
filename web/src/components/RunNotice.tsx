import { formatClock, type RunPhase } from "../nextRun";

/**
 * Tells the user when their edits stop counting for today's run: the batch
 * reads every queue a minute before the window opens, so anything saved after
 * that books next week. Editing stays allowed throughout. The texts are the
 * Saturday notices from the inventory, word for word.
 */
export function RunNotice({ phase, timeZone }: { phase: RunPhase; timeZone: string }) {
  if (phase.kind === "idle") return null;

  if (phase.kind === "frozen") {
    return (
      <p className="aviso aviso--atencion run-notice" role="status">
        La reserva de hoy ya está en marcha: los cambios que hagas ahora cuentan para la semana que viene.
      </p>
    );
  }

  return (
    <p className="aviso aviso--atencion run-notice" role="status">
      Los cambios hasta las {formatClock(phase.cutoff, timeZone)} cuentan para la reserva de hoy.
    </p>
  );
}
