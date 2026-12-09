// Texts of the page head (screen-wide, not owned by one component): which week
// the queue books, when the Saturday run happens, and how fresh the table is.
// Calendar dates are "floating" UTC midnights, like in `week.ts`, so neither
// the browser's timezone nor its DST can shift them.

import { DEFAULT_TIMEZONE, zonedParts } from "./zone";

const MONTHS = [
  "enero", "febrero", "marzo", "abril", "mayo", "junio",
  "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
];
const WEEKDAYS = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];

const pad = (value: number) => String(value).padStart(2, "0");

function calendarDay(instant: Date, timeZone: string): Date {
  const { year, month, day } = zonedParts(instant, timeZone);
  return new Date(Date.UTC(year, month - 1, day));
}

function addDays(date: Date, days: number): Date {
  const result = new Date(date);
  result.setUTCDate(result.getUTCDate() + days);
  return result;
}

/** "Semana del 14 al 18 de diciembre": Monday to Friday after the run. */
export function bookedWeekLabel(nextRun: Date, timeZone: string = DEFAULT_TIMEZONE): string {
  const run = calendarDay(nextRun, timeZone);
  const monday = addDays(run, (8 - run.getUTCDay()) % 7 || 7);
  const friday = addDays(monday, 4);
  const from = monday.getUTCMonth() === friday.getUTCMonth()
    ? `${monday.getUTCDate()}`
    : `${monday.getUTCDate()} de ${MONTHS[monday.getUTCMonth()]}`;
  return `Semana del ${from} al ${friday.getUTCDate()} de ${MONTHS[friday.getUTCMonth()]}`;
}

/** "se reserva el sábado 12 a las 10:01". */
export function runLabel(nextRun: Date, timeZone: string = DEFAULT_TIMEZONE): string {
  const parts = zonedParts(nextRun, timeZone);
  return `se reserva el ${WEEKDAYS[parts.weekday]} ${parts.day} a las ${pad(parts.hour)}:${pad(parts.minute)}`;
}

/** "leída hoy a las 09:12", "leída ayer a las 18:40" or "leída el 7 de diciembre a las 09:12"; null if unknown. */
export function tableReadLabel(
  fetchedAt: string,
  now: Date,
  timeZone: string = DEFAULT_TIMEZONE,
): string | null {
  const read = new Date(fetchedAt);
  if (!fetchedAt || Number.isNaN(read.getTime())) return null;
  const parts = zonedParts(read, timeZone);
  const days = Math.round(
    (calendarDay(now, timeZone).getTime() - calendarDay(read, timeZone).getTime()) / 86_400_000,
  );
  const when =
    days <= 0 ? "hoy" : days === 1 ? "ayer" : `el ${parts.day} de ${MONTHS[parts.month - 1]}`;
  return `leída ${when} a las ${pad(parts.hour)}:${pad(parts.minute)}`;
}
