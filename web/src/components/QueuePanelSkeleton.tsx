/**
 * Placeholder for the side panel while the schedule loads: the same three
 * cards the panel renders (countdown and limits, your hours, the friends'
 * week), so nothing jumps when the data arrives.
 */
export function QueuePanelSkeleton() {
  return (
    <aside className="lateral" aria-busy="true" aria-label="Cargando tus horas">
      <div className="tarjeta esqueleto esqueleto--cuenta" aria-hidden="true">
        <span className="esqueleto-linea" />
        <span className="esqueleto-linea esqueleto-linea--grande" />
        <span className="esqueleto-linea" />
      </div>
      <div className="tarjeta esqueleto esqueleto--cola" aria-hidden="true">
        <span className="esqueleto-linea esqueleto-linea--titulo" />
        <span className="esqueleto-linea" />
        <span className="esqueleto-linea" />
        <span className="esqueleto-linea" />
      </div>
      <div className="tarjeta esqueleto esqueleto--amigos" aria-hidden="true">
        <span className="esqueleto-linea esqueleto-linea--titulo" />
        <span className="esqueleto-linea" />
        <span className="esqueleto-linea" />
      </div>
    </aside>
  );
}
