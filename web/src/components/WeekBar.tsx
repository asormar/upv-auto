import type { Day } from "../api";
import { dayRank } from "../scheduleView";
import { zonedParts } from "../zone";

interface Props {
  days: Day[];
  activeIndex: number;
  onSelect: (index: number) => void;
  /** Calendar day-of-month of the booked week, per day; undefined when unknown. */
  dates?: (number | undefined)[];
}

const SHORT_DAYS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
const LONG_DAYS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"];

/** Short day name for chips and desktop titles ("Lun"); the table's name when unknown. */
export function shortDayName(day: Day): string {
  const rank = dayRank(day.name);
  return rank <= 6 ? SHORT_DAYS[rank] : day.name;
}

/** Lowercase long day name for aria-labels ("lunes"); the table's name when unknown. */
export function longDayName(day: Day): string {
  const rank = dayRank(day.name);
  return rank <= 6 ? LONG_DAYS[rank] : day.name.trim().toLowerCase();
}

/** "lunes 14" when the date number is known, just "lunes" when it is not. */
export function dayLabel(day: Day, dateNumber?: number): string {
  const long = longDayName(day);
  return dateNumber !== undefined ? `${long} ${dateNumber}` : long;
}

/**
 * Day-of-month of each day of the booked week: the Monday after the run
 * (same rule as `week.ts`/`pageHead.ts`) plus the day's rank. Days the
 * calendar cannot place (unknown name, or no run date yet) stay undefined
 * and their chips simply omit the number.
 */
export function bookedDayNumbers(
  days: Day[],
  nextRun: Date | null | undefined,
  timeZone: string,
): (number | undefined)[] {
  if (!nextRun) return days.map(() => undefined);
  const parts = zonedParts(nextRun, timeZone);
  const runDay = new Date(Date.UTC(parts.year, parts.month - 1, parts.day));
  const monday = new Date(runDay);
  monday.setUTCDate(monday.getUTCDate() + ((8 - runDay.getUTCDay()) % 7 || 7));
  return days.map((day) => {
    const rank = dayRank(day.name);
    if (rank > 6) return undefined;
    const date = new Date(monday);
    date.setUTCDate(date.getUTCDate() + rank);
    return date.getUTCDate();
  });
}

/**
 * Preferred (non-alternative) bookings on a day: what the chip's "· N"
 * and the desktop title count. Alternatives never add to the queue.
 */
export function queuedCount(day: Day): number {
  return day.slots.filter((slot) => slot.queued && !slot.is_alternative).length;
}

/**
 * Mobile day selector (sistema/piezas.md §8, maqueta `semana()`):
 * one chip per day — "Lun 14 · 2" when something of yours is queued,
 * "Vie 18 · festivo" on a closed day. Hidden at ≥900 px, where the
 * whole week shows at once (.semana.css).
 */
export function WeekBar({ days, activeIndex, onSelect, dates }: Props) {
  return (
    <nav className="dias solo-movil" aria-label="Días de la semana que viene">
      {days.map((day, index) => {
        const dateNumber = dates?.[index];
        const mine = queuedCount(day);
        const label = `${shortDayName(day)}${dateNumber !== undefined ? ` ${dateNumber}` : ""}${
          day.closed ? " · festivo" : mine > 0 ? ` · ${mine}` : ""
        }`;
        return (
          <button
            key={`${index}-${day.name}`}
            className="dias__dia"
            type="button"
            aria-current={index === activeIndex ? true : undefined}
            onClick={() => onSelect(index)}
          >
            {label}
          </button>
        );
      })}
    </nav>
  );
}
