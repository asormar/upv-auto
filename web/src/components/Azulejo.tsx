import type { Slot } from "../api";

interface Props {
  slot: Slot;
  /** Day label for aria-labels, e.g. "lunes 14" (date number omitted when unknown). */
  dayLabel: string;
  busy: boolean;
  limitReached: boolean;
  /** Per-activity maximum, interpolated into the blocked tile's title. */
  limitMax?: number;
  /** The day's usual groups stand in for the table's: places open on Saturday. */
  typical?: boolean;
  onToggle: (slot: Slot) => void;
  /** A blocked tile was tapped: the page explains why next to the bottom bar (T44). */
  onBlocked?: () => void;
}

/** Id of the hidden sentence that says why tiles are blocked (rendered by App). */
export const MOTIVO_LIMITE_ID = "motivo-limite";

function placesText(n: number): string {
  return `${n} ${n === 1 ? "plaza" : "plazas"}`;
}

/**
 * One hour as an azulejo (sistema/piezas.md §4, maqueta `azulejo()`):
 * the whole tile is the button. Branch order mirrors the mockup —
 * in your queue, alternative, full this week (still queueable: the queue books
 * next week), then addable (free / few / already enrolled / no open window yet).
 */
export function Azulejo({ slot, dayLabel, busy, limitReached, typical, onToggle, onBlocked }: Props) {
  const hora = slot.time.split("-")[0] ?? "";
  const fecha = `${dayLabel} a las ${hora}`;
  const saving = busy ? " azulejo--guardando" : "";
  const busyAttr = busy || undefined;

  if (slot.queued && !slot.is_alternative) {
    return (
      <button
        className={`azulejo azulejo--en-cola${saving}`}
        type="button"
        aria-pressed="true"
        aria-busy={busyAttr}
        aria-label={
          slot.priority !== null
            ? `Quitar de tu cola el ${fecha}, puesto ${slot.priority}`
            : `Quitar de tu cola el ${fecha}`
        }
        onClick={() => {
          if (!busy) onToggle(slot);
        }}
      >
        {slot.priority !== null && (
          <span className="azulejo__orden" aria-hidden="true">
            {slot.priority}
          </span>
        )}
        <span className="azulejo__hora">{hora}</span>
        <span className="azulejo__estado">En tu cola</span>
      </button>
    );
  }

  if (slot.queued && slot.is_alternative) {
    return (
      <button
        className={`azulejo azulejo--en-cola${saving}`}
        type="button"
        aria-pressed="true"
        aria-busy={busyAttr}
        aria-label={`Alternativa de la reserva ${slot.priority ?? ""}, ${fecha}. Quitar`}
        onClick={() => {
          if (!busy) onToggle(slot);
        }}
      >
        <span className="azulejo__hora">{hora}</span>
        <span className="azulejo__estado">Alternativa de la {slot.priority ?? ""}</span>
      </button>
    );
  }

  const places = slot.free_places;
  const full = slot.state === "FULL" || (slot.state !== "ENROLLED" && places === 0);
  const blockedFull = limitReached;
  if (full) {
    // The UPV table is this week's; the queue books next week's. A group full
    // now may well have places on Saturday, so it stays queueable (as before
    // the redesign). It looks like any addable tile, with a hollow pip: grey
    // is kept for what can't be booked (holidays), so "full" never reads as
    // "off" (UX review 2026-12-12, T43).
    return (
      <button
        className={`azulejo azulejo--llena${blockedFull ? " azulejo--bloqueado" : ""}${saving}`}
        type="button"
        aria-label={`Añadir a tu cola: ${fecha}, llena esta semana; para la que viene puede haber plazas`}
        aria-disabled={blockedFull || undefined}
        aria-busy={busyAttr}
        aria-describedby={blockedFull ? MOTIVO_LIMITE_ID : undefined}
        onClick={() => {
          if (busy) return;
          if (blockedFull) onBlocked?.();
          else onToggle(slot);
        }}
      >
        <span className="azulejo__hora">{hora}</span>
        <span className="azulejo__estado">
          <i className="azulejo__pip azulejo__pip--hueco" />
          Llena esta semana
        </span>
      </button>
    );
  }

  const enrolled = slot.state === "ENROLLED";
  const few = places !== null && places <= 4;
  const blocked = limitReached;
  const clase = [
    "azulejo",
    few ? "azulejo--pocas" : "",
    enrolled ? "azulejo--inscrito" : "",
    blocked ? "azulejo--bloqueado" : "",
    saving,
  ]
    .filter(Boolean)
    .join(" ");

  const label = enrolled
    ? `Reservar de nuevo para la semana que viene: ${fecha}, ya la tienes esta semana`
    : places !== null
      ? `Añadir a tu cola: ${fecha}, ${placesText(places)}`
      : typical
        ? `Añadir a tu cola: ${fecha}, horario habitual, plazas el sábado`
        : `Añadir a tu cola: ${fecha}, sin plazo abierto`;

  return (
    <button
      className={clase}
      type="button"
      aria-label={label}
      aria-disabled={blocked || undefined}
      aria-busy={busyAttr}
      aria-describedby={blocked ? MOTIVO_LIMITE_ID : undefined}
      onClick={() => {
        if (busy) return;
        if (blocked) onBlocked?.();
        else onToggle(slot);
      }}
    >
      <span className="azulejo__hora">{hora}</span>
      {enrolled ? (
        <span className="azulejo__etiqueta">Ya la tienes esta semana</span>
      ) : places !== null ? (
        <span className="azulejo__estado">
          <i className="azulejo__pip" />
          {placesText(places)}
        </span>
      ) : (
        <span className="azulejo__estado">{typical ? "Plazas el sábado" : "Sin plazo abierto"}</span>
      )}
    </button>
  );
}
