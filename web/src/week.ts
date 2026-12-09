// Completes the UPV table's days into the week the queue will actually book.
//
// The UPV table is the *current* week and drops a weekday that is a holiday,
// so it can neither show next week's holiday nor keep the empty weekday. The
// calendar below fills both gaps.

import type { Booking, Day } from "./api/types";
import { buildDays, dayRank } from "./scheduleView";
import { typicalGroups } from "./typicalWeek";
import { DEFAULT_TIMEZONE, zonedParts } from "./zone";

const WEEKDAY_NAMES = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes"];

/**
 * Days the sports service is closed, keyed by calendar date (YYYY-MM-DD).
 *
 * Sources: the Valencian work calendar for 2027 (Decreto 42/2026, DOGV núm.
 * 10329 of 25 March 2026), the UPV academic calendar 2026-2027 (BOUPV
 * 2026/0043, §6.1: Vera's local holidays) and the sports service's Christmas
 * schedule for Vera (upv.es/entidades/ad, 4 December 2026: closed on 24, 25
 * and 31 December and 1 and 6 January). Weekend dates are listed too, though
 * only weekdays are ever booked. 24 June 2027 is not here: the UPV calendar
 * (approved before the decree) lists it, but the 2027 decree no longer does;
 * add it if the UPV confirms the closure. Add 2028 once its decree is out.
 */
const HOLIDAYS: Record<string, string> = {
  "2026-10-09": "Día de la Comunitat Valenciana",
  "2026-10-12": "Fiesta Nacional de España",
  "2026-12-08": "Inmaculada Concepción",
  "2026-12-24": "Nochebuena, la UPV cierra sus instalaciones",
  "2026-12-25": "Navidad",
  "2026-12-31": "Nochevieja, la UPV cierra sus instalaciones",
  "2027-01-01": "Año Nuevo",
  "2027-01-06": "Epifanía del Señor",
  "2027-01-22": "San Vicente Mártir, fiesta local de Valencia",
  "2027-03-19": "San José",
  "2027-03-26": "Viernes Santo",
  "2027-03-29": "Lunes de Pascua",
  "2027-04-05": "San Vicente Ferrer, fiesta local de Valencia",
  "2027-05-01": "Fiesta del Trabajo",
  "2027-10-09": "Día de la Comunitat Valenciana",
  "2027-10-12": "Fiesta Nacional de España",
  "2027-11-01": "Todos los Santos",
  "2027-12-06": "Día de la Constitución",
  "2027-12-08": "Inmaculada Concepción",
  "2027-12-25": "Navidad",
};

// Calendar dates are handled as midnight UTC of that date ("floating": the
// instant means nothing, only year/month/day do), so neither the browser's
// timezone nor its DST changes can shift them. Hence the UTC getters and the
// UTC formatter.
const LONG_DATE = new Intl.DateTimeFormat("es-ES", { day: "numeric", month: "long", timeZone: "UTC" });

function isoDate(date: Date): string {
  const month = String(date.getUTCMonth() + 1).padStart(2, "0");
  const day = String(date.getUTCDate()).padStart(2, "0");
  return `${date.getUTCFullYear()}-${month}-${day}`;
}

function addDays(date: Date, days: number): Date {
  const result = new Date(date);
  result.setUTCDate(result.getUTCDate() + days);
  return result;
}

/** The calendar date `instant` falls on in `timeZone`, as a floating date. */
function calendarDay(instant: Date, timeZone: string): Date {
  const { year, month, day } = zonedParts(instant, timeZone);
  return new Date(Date.UTC(year, month - 1, day));
}

function mondayOf(instant: Date, timeZone: string): Date {
  const day = calendarDay(instant, timeZone);
  return addDays(day, -((day.getUTCDay() + 6) % 7));
}

/** The Monday after the run: the week the queue books. */
function bookedMonday(nextRun: Date, timeZone: string): Date {
  const day = calendarDay(nextRun, timeZone);
  return addDays(day, (8 - day.getUTCDay()) % 7 || 7);
}

/**
 * Monday to Friday of the booked week, in order, then any weekend day the
 * table carries.
 *
 * A weekday is kept when it has groups, and added when the calendar explains
 * it: it is a holiday of the booked week (`closed`, empty), or it is a
 * holiday of the week the table shows, so the UPV left it out and its usual
 * groups stand in (`typical`).
 *
 * "Today" and the run day are read in `timeZone` (the UPV's), not the browser's.
 */
export function completeWeek(
  days: Day[],
  nextRun: Date | null,
  codacti: string,
  bookings: Booking[],
  now: Date = new Date(),
  timeZone: string = DEFAULT_TIMEZONE,
): Day[] {
  if (!nextRun) return days;
  const booked = bookedMonday(nextRun, timeZone);
  const shown = mondayOf(now, timeZone);

  const weekdays = WEEKDAY_NAMES.flatMap((name, index): Day[] => {
    const found = days.find((day) => dayRank(day.name) === index);
    const bookedDate = addDays(booked, index);
    const closedBy = HOLIDAYS[isoDate(bookedDate)];
    const hiddenBy = HOLIDAYS[isoDate(addDays(shown, index))];
    const base: Day = found ?? { name, slots: [] };

    if (closedBy) {
      return [
        {
          ...base,
          closed: true,
          notice: `El ${name.toLowerCase()} ${LONG_DATE.format(bookedDate)} es festivo (${closedBy}): no hay sesiones y no se puede reservar.`,
        },
      ];
    }
    if (!found && hiddenBy) {
      // The holiday is in the week the table shows, not in the booked one: the
      // booked day is an ordinary day. With its usual groups it needs no
      // notice (its tiles say when places open); without them it cannot be
      // queued yet, and the notice says why.
      const raw = typicalGroups(codacti, index, name);
      const usual = raw ? (buildDays(raw, bookings)[0]?.slots ?? []) : [];
      const day = `${name.toLowerCase()} ${bookedDate.getUTCDate()}`;
      return [
        usual.length > 0
          ? { ...base, slots: usual, typical: true }
          : {
              ...base,
              slots: [],
              notice: `Aún no se ven los grupos del ${day}: la UPV los enseñará cuando su tabla cambie de semana.`,
            },
      ];
    }
    return found ? [base] : [];
  });

  return [...weekdays, ...days.filter((day) => dayRank(day.name) >= 5)];
}
