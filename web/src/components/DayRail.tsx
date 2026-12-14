import type { Day, Slot } from "../api";
import { Azulejo, type Choosing, type GroupTile } from "./Azulejo";
import { InfoTip } from "./InfoTip";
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
  onBlocked?: () => void;
  /** Plan B code → the hour it stands in for («Lun 21 · 07:35», T53). */
  planDe?: (code: string) => string | undefined;
  /** What a tap is choosing, when it is not one's own hours (T53, groups). */
  choosing?: Choosing;
  /** How an hour relates to the user's group, if it does. */
  groupTile?: (code: string) => GroupTile | undefined;
}

function subtitle(day: Day): string {
  if (day.closed) return "Festivo";
  const mine = queuedCount(day);
  if (mine > 0) return `${mine} ${mine === 1 ? "elegida" : "elegidas"}`;
  if (day.typical) return "Habitual";
  if (day.slots.length === 0) return "Sin datos";
  return `${day.slots.length} ${day.slots.length === 1 ? "hora" : "horas"}`;
}

/**
 * One column of the week (maqueta `semana()`): day title (desktop only)
 * and its azulejos — two columns on mobile, one stacked column at ≥900 px
 * (.semana.css hides the non-selected days on mobile only).
 *
 * A day that cannot be booked (a holiday of the booked week, or no groups
 * yet) puts its reason from `week.ts` behind an «i» next to its subtitle, so
 * nothing above the tiles pushes them out of line with the other days. A
 * typical day has no notice: its tiles say when its places open.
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
  onBlocked,
  planDe,
  choosing,
  groupTile,
}: Props) {
  const titleId = `dia-${index}`;
  const closedNote = day.closed ? (
    <div className="azulejo azulejo--cerrado">Festivo: no se puede reservar</div>
  ) : null;
  const info = day.notice ? (
    <InfoTip text={day.notice} label={`Por qué no se puede reservar el ${day.name.toLowerCase()}`} />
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
          typical={day.typical}
          onToggle={onToggle}
          onBlocked={onBlocked}
          planDe={slot.is_alternative ? planDe?.(slot.code) : undefined}
          choosing={choosing}
          group={groupTile?.(slot.code)}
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
        <span className="nota dia__sub">
          {subtitle(day)}
          {info}
        </span>
      </h3>
      {info && (
        // Phones hide the day title, so the «i» gets its own line there.
        <p className="nota dia__sub solo-movil">
          {subtitle(day)}
          {info}
        </p>
      )}
      <div className="dia__azulejos">
        {closedNote ??
          (day.slots.length === 0 ? (
            <p className="nota">Aún no hay grupos de este día.</p>
          ) : (
            tiles
          ))}
      </div>
    </section>
  );
}
