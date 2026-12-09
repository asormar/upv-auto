import type { Day, Slot } from "../api";
import { Azulejo } from "./Azulejo";
import { dayLabel, queuedCount, shortDayName } from "./WeekBar";

interface Props {
  day: Day;
  /** Position in the week, for the title's id. */
  index: number;
  /** Calendar day-of-month of the booked week; undefined when unknown. */
  dateNumber?: number;
  /** Mobile only: every day but the selected one is hidden (≥900 px all show). */
  hiddenOnMobile?: boolean;
  busy: boolean;
  limitReached: boolean;
  /** Per-activity maximum, for the blocked tile's title. */
  limitMax?: number;
  onToggle: (slot: Slot) => void;
}

function subtitle(day: Day): string {
  if (day.closed) return "Festivo";
  const mine = queuedCount(day);
  if (mine > 0) return `${mine} en tu cola`;
  if (day.typical) return "Habitual";
  if (day.slots.length === 0) return "Sin datos";
  return `${day.slots.length} ${day.slots.length === 1 ? "hora" : "horas"}`;
}

/**
 * One column of the week (maqueta `semana()`): day title (desktop only)
 * and its azulejos — two columns on mobile, one stacked column at ≥900 px
 * (.semana.css hides the non-selected days on mobile only).
 *
 * A closed day shows only the festivo note from `week.ts`; a typical day
 * keeps its notice above its usual (not yet open) slots.
 */
export function DayRail({
  day,
  index,
  dateNumber,
  hiddenOnMobile,
  busy,
  limitReached,
  limitMax,
  onToggle,
}: Props) {
  const titleId = `dia-${index}`;
  const closedNote = day.closed ? (
    <div className="azulejo azulejo--cerrado" role="note">
      {day.notice ?? "Es festivo: no hay sesiones este día"}
    </div>
  ) : null;

  const tiles = (
    <>
      {day.slots.map((slot) => (
        <Azulejo
          key={slot.code}
          slot={slot}
          dayLabel={dayLabel(day, dateNumber)}
          busy={busy}
          limitReached={limitReached}
          limitMax={limitMax}
          onToggle={onToggle}
        />
      ))}
    </>
  );

  return (
    <section
      className="dia"
      aria-labelledby={titleId}
      data-oculto-movil={hiddenOnMobile || undefined}
    >
      <h3 className="dia__titulo" id={titleId}>
        {shortDayName(day)}
        {dateNumber !== undefined ? ` ${dateNumber}` : ""}
        <span className="nota">{subtitle(day)}</span>
      </h3>
      {day.notice && !day.closed && (
        <p className="aviso aviso--atencion" role="note">
          {day.notice}
        </p>
      )}
      <div className="dia__azulejos">
        {closedNote ??
          (day.slots.length === 0 ? (
            <p className="nota">Este día no tiene grupos en la tabla de la UPV.</p>
          ) : (
            tiles
          ))}
      </div>
    </section>
  );
}
