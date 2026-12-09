import NumberFlow, { NumberFlowGroup } from "@number-flow/react";
import { useEffect, useState } from "react";
import { nextRunAt, splitRemaining } from "../nextRun";
import { zonedParts } from "../zone";

interface Props {
  weekday: string;
  opensAt: string;
  /** The UPV's timezone, which `weekday` and `opensAt` are read in. */
  timeZone?: string;
}

const TWO_DIGITS = { minimumIntegerDigits: 2 } as const;
// The tens of minutes and seconds only reach 5, so 00 → 59 rolls one step
// instead of spinning through 6, 7, 8 and 9.
const SIXTY = { 1: { max: 5 } };

const WEEKDAY_NAMES = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];

const pad = (value: number) => String(value).padStart(2, "0");

/** "1 día", "2 días", "1 hora", "3 horas"… for the timer's spoken label. */
function amount(value: number, one: string, many: string): string {
  return `${value} ${value === 1 ? one : many}`;
}

/**
 * The countdown to the next run, ticking every second ("2 d 21:43:08",
 * maqueta texto 11). The tick lives here, not in the page, so only this
 * line re-renders each second.
 *
 * App mounts this same element twice: inside the side panel (QueuePanel)
 * and inside the mobile bar. The panel form is the full card heading plus
 * the big timer («Faltan para la reserva del sábado 12 a las 10:01»); the
 * mobile form is the short line («Faltan 2 d 21:43:08»). Both forms are
 * rendered and cola.css shows exactly one per place (.lateral shows the
 * panel form, anywhere else the short one), so the hidden copy never
 * reaches the accessibility tree.
 */
export function NextRun({ weekday, opensAt, timeZone }: Props) {
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const at = nextRunAt(weekday, opensAt, now, timeZone);
  if (!at) {
    const fallback = `Próxima ejecución: ${weekday} ${opensAt}`;
    return (
      <>
        <span className="nr-corto">{fallback}</span>
        <p className="nr-panel nota">{fallback}</p>
      </>
    );
  }

  const { days, hours, minutes, seconds } = splitRemaining(at.getTime() - now.getTime());
  const parts = zonedParts(at, timeZone);
  const text = `${days} d ${pad(hours)}:${pad(minutes)}:${pad(seconds)}`;
  const spoken = `${amount(days, "día", "días")}, ${amount(hours, "hora", "horas")}, ${amount(
    minutes,
    "minuto",
    "minutos",
  )} y ${amount(seconds, "segundo", "segundos")}`;
  const heading = `Faltan para la reserva del ${WEEKDAY_NAMES[parts.weekday]} ${parts.day} a las ${pad(
    parts.hour,
  )}:${pad(parts.minute)}`;

  return (
    <>
      <span className="nr-corto" role="timer" aria-label={spoken}>
        Faltan {text}
      </span>
      <span className="nr-panel">
        <h2 className="nr-titulo nota">{heading}</h2>
        <p className="cuenta" role="timer" aria-label={spoken}>
          <NumberFlowGroup>
            <NumberFlow value={days} trend={-1} />
            <span aria-hidden="true"> d </span>
            <NumberFlow value={hours} trend={-1} format={TWO_DIGITS} />
            <NumberFlow value={minutes} trend={-1} format={TWO_DIGITS} digits={SIXTY} prefix=":" />
            <NumberFlow value={seconds} trend={-1} format={TWO_DIGITS} digits={SIXTY} prefix=":" />
          </NumberFlowGroup>
        </p>
      </span>
    </>
  );
}
