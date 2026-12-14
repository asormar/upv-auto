/** What the last change is doing, for «Guardando…» / «✓ Guardado» (T53). */
export type SaveState = "idle" | "saving" | "saved";

export function SavedMark({ state }: { state: SaveState }) {
  return (
    <span className={`nota guardado guardado--${state}`} role="status">
      {state === "saving" ? "Guardando…" : state === "saved" ? "✓ Guardado" : ""}
    </span>
  );
}
