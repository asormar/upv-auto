import type { Slot } from "../api";
import { GroupMark } from "./icons";

/** What a tap on the week is choosing, when it is not one's own hours. */
export type Choosing = "plan" | "group" | "group-plan";

/** How the hour relates to the user's group. */
export type GroupTile =
  /** A group hour the user goes to, said no to, or has no room for. */
  | { kind: "going" | "out" | "no-room" }
  /** Already a group hour while the leader picks another one. */
  | { kind: "taken"; going: boolean }
  /** The group's plan B: «18:30» or «Lun 18:30», and the same hour in full. */
  | { kind: "plan"; short: string; full: string };

interface Props {
  slot: Slot;
  /** Day label for aria-labels, e.g. "lunes 14" (date number omitted when unknown). */
  dayLabel: string;
  busy: boolean;
  limitReached: boolean;
  /** Per-activity maximum, for the group hour that does not fit. */
  limitMax?: number;
  /** The day's usual groups stand in for the table's: places open on Saturday. */
  typical?: boolean;
  onToggle: (slot: Slot) => void;
  /** A blocked tile was tapped: the page explains why next to the bottom bar (T44). */
  onBlocked?: () => void;
  /** For a plan B tile, the hour it stands in for («Lun 21 · 07:35», T53). */
  planDe?: string;
  /** What the tap is for, so a screen reader hears «Plan B: …» or «Para el grupo: …». */
  choosing?: Choosing;
  group?: GroupTile;
}

/** Id of the hidden sentence that says why tiles are blocked (rendered by App). */
export const MOTIVO_LIMITE_ID = "motivo-limite";

function placesText(n: number): string {
  return `${n} ${n === 1 ? "plaza" : "plazas"}`;
}

/**
 * One hour as an azulejo (sistema/piezas.md §4, maqueta `azulejo()`):
 * the whole tile is the button. Branch order mirrors the mockup —
 * chosen, plan B, full this week (still choosable: Saturday books next
 * week), then addable (free / few / already enrolled / no open window yet).
 * There is no queue order on screen (T53): Saturday tries every chosen hour
 * at once.
 */
export function Azulejo({
  slot,
  dayLabel,
  busy,
  limitReached,
  limitMax = 6,
  typical,
  onToggle,
  onBlocked,
  planDe,
  choosing,
  group,
}: Props) {
  const hora = slot.time.split("-")[0] ?? "";
  const fecha = `${dayLabel} a las ${hora}`;
  const forGroup = choosing === "group" || choosing === "group-plan";
  const add = choosing === "group" ? "Para el grupo" : choosing ? "Plan B" : "Elegir";
  const saving = busy ? " azulejo--guardando" : "";
  const busyAttr = busy || undefined;

  const tap = () => {
    if (!busy) onToggle(slot);
  };

  if (group) {
    const plan = group.kind === "plan";
    const inList = group.kind === "going" || (group.kind === "taken" && group.going);
    const label = {
      going: `Quitarme de la hora del grupo: ${fecha}`,
      out: `Apuntarme a la hora del grupo: ${fecha}, ahora no vas`,
      "no-room": `Hora del grupo: ${fecha}, sin sitio en tus ${limitMax} horas`,
      taken: `${fecha}, ya es hora del grupo`,
      // Picking an hour for the group, its plan B is one more to choose.
      plan: forGroup ? `${add}: ${fecha}` : `Plan B del grupo: ${fecha}, si ${plan ? group.full : ""} está llena`,
    }[group.kind];
    return (
      <button
        className={`azulejo ${plan ? "azulejo--plan-b" : inList ? "azulejo--en-cola" : "azulejo--grupo-fuera"}${saving}`}
        type="button"
        aria-pressed={group.kind === "going" || undefined}
        aria-busy={busyAttr}
        aria-label={label}
        onClick={tap}
      >
        <span className="azulejo__hora">{hora}</span>
        <span className="azulejo__estado">
          <GroupMark />
          {plan
            ? `Plan B · ${group.short}`
            : { going: "Del grupo", taken: "Del grupo", out: "No vas", "no-room": "Sin sitio" }[group.kind]}
        </span>
      </button>
    );
  }

  if (slot.queued && !slot.is_alternative) {
    return (
      <button
        className={`azulejo azulejo--en-cola${saving}`}
        type="button"
        aria-pressed={forGroup ? undefined : true}
        aria-busy={busyAttr}
        aria-label={forGroup ? `${add}: ${fecha}, ya la has elegido para ti` : `Quitar: ${fecha}`}
        onClick={tap}
      >
        <span className="azulejo__hora">{hora}</span>
        <span className="azulejo__estado">Elegida</span>
      </button>
    );
  }

  if (slot.queued && slot.is_alternative) {
    return (
      <button
        className={`azulejo azulejo--plan-b${saving}`}
        type="button"
        aria-pressed={forGroup ? undefined : true}
        aria-busy={busyAttr}
        aria-label={
          forGroup ? `${add}: ${fecha}` : `Quitar el plan B: ${fecha}${planDe ? `, plan B de ${planDe}` : ""}`
        }
        onClick={tap}
      >
        <span className="azulejo__hora">{hora}</span>
        <span className="azulejo__estado">{planDe ? `Plan B de ${planDe}` : "Plan B"}</span>
      </button>
    );
  }

  const places = slot.free_places;
  const full = slot.state === "FULL" || (slot.state !== "ENROLLED" && places === 0);
  const blockedFull = limitReached;
  if (full) {
    // The UPV table is this week's; Saturday books next week's. A group full
    // now may well have places on Saturday, so it stays choosable (as before
    // the redesign). It looks like any addable tile, with a hollow pip: grey
    // is kept for what can't be booked (holidays), so "full" never reads as
    // "off" (UX review 2026-12-12, T43).
    return (
      <button
        className={`azulejo azulejo--llena${blockedFull ? " azulejo--bloqueado" : ""}${saving}`}
        type="button"
        aria-label={`${add}: ${fecha}, llena esta semana; para la que viene puede haber plazas`}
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

  const label =
    enrolled && !forGroup
      ? `Reservar de nuevo para la semana que viene: ${fecha}, ya la tienes esta semana`
      : enrolled
        ? `${add}: ${fecha}, ya la tienes esta semana`
        : places !== null
          ? `${add}: ${fecha}, ${placesText(places)}`
          : typical
            ? `${add}: ${fecha}, horario habitual, plazas el sábado`
            : `${add}: ${fecha}, sin plazo abierto`;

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
        <span className="azulejo__etiqueta">Ya la tienes</span>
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
