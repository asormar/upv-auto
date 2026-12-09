import type { CSSProperties } from "react";

/** One limit row: label and "N de M", plus the row of tiles when asked. */
interface Props {
  label: string;
  used: number;
  max: number;
  /** Draw the tiles (the activity's own limit); the total row is text only. */
  tiles?: boolean;
}

/**
 * The UPV limit as six tiles in a row (parada 2: the original row of tiles
 * stays), counting only what next Saturday would book. The second limit
 * («Todas las actividades») is the same row of text without tiles, softer.
 */
export function LimitBubbles({ label, used, max, tiles = false }: Props) {
  const left = Math.max(0, max - used);

  return (
    <>
      <div className={`limite__fila${tiles ? "" : " nota"}`}>
        <span>{label}</span>
        <span>
          {used} de {max}
        </span>
      </div>
      {tiles && (
        <div
          className="friso-mini"
          style={{ "--n": max } as CSSProperties}
          role="img"
          aria-label={`${label}: ${used} de ${max} horas en tu cola, quedan ${left}`}
        >
          {Array.from({ length: max }, (_, index) => (
            <i key={index} className={index < used ? "lleno" : undefined} />
          ))}
        </div>
      )}
    </>
  );
}
