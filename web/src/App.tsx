import NumberFlow from "@number-flow/react";
import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  BACKEND,
  getConfig,
  getSchedule,
  putBookings,
  signOut,
  takeFirstLoad,
  type Booking,
  type Config,
  type Schedule,
  type Slot,
} from "./api";
import { useFriends } from "./api/useFriends";
import { useRefreshStatus } from "./api/useRefreshStatus";
import { DayRail } from "./components/DayRail";
import { MOTIVO_LIMITE_ID } from "./components/Azulejo";
import { FriendsButton } from "./components/FriendsButton";
import { FriendsLive } from "./components/FriendsLive";
import { FriendsWeek } from "./components/FriendsWeek";
import { RunNotice } from "./components/RunNotice";
import { QueuePanel, type SaveState } from "./components/QueuePanel";
import { QueuePanelSkeleton } from "./components/QueuePanelSkeleton";
import { Logo } from "./components/Logo";
import { ThemeToggle } from "./components/ThemeToggle";
import { WeekBar, bookedDayNumbers, shortDayName } from "./components/WeekBar";
import { Alert, Close, Key, Refresh, SignOut } from "./components/icons";
import { describeActivity } from "./activity";
import { NextRun } from "./components/NextRun";
import { nextRunAt, runPhase } from "./nextRun";
import { useClock } from "./useClock";
import { bookedWeekLabel, runLabel, tableReadLabel } from "./pageHead";
import { buildDays } from "./scheduleView";
import { completeWeek } from "./week";
import { DEFAULT_TIMEZONE, zonedIsoDate } from "./zone";

// Both dialogs (and everything only they use: friends panel/profile,
// avatar upload, the credentials form) are fetched only when opened.
// They render as overlays above an unchanged page, so a null fallback
// moves nothing on screen.
const FriendsDialog = lazy(() =>
  import("./components/FriendsDialog").then((module) => ({ default: module.FriendsDialog })),
);
const CredentialsDialog = lazy(() =>
  import("./components/CredentialsDialog").then((module) => ({
    default: module.CredentialsDialog,
  })),
);

export default function App() {
  const [config, setConfig] = useState<Config | null>(null);
  const [schedule, setSchedule] = useState<Schedule | null>(null);
  const [dayIndex, setDayIndex] = useState(0);
  const [busy, setBusy] = useState(false);
  // Local backend only: `useRefreshStatus` no-ops under `VITE_BACKEND=local`
  // (no accounts, no Realtime), so the FastAPI dev server keeps its own
  // synchronous `?refresh=true` round trip driving this instead.
  const [localRefreshing, setLocalRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [justAdded, setJustAdded] = useState(false);
  const [justRemoved, setJustRemoved] = useState(false);
  // Feedback for the tile just tapped, next to the bottom bar (T44, T45): a
  // blocked tile says why, and a failed save says so where the thumb is, with
  // a retry, instead of only reverting.
  // T53: a removal can be undone for a few seconds.
  const [nota, setNota] = useState<
    | { kind: "limite"; text: string }
    | { kind: "error"; text: string; retry: () => void }
    | { kind: "deshacer"; label: string; planB: boolean; undo: () => void }
    | null
  >(null);
  const notaTimer = useRef<number | undefined>(undefined);
  // T53: «Guardando…» while a change is in flight, «✓ Guardado» for a moment after.
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const savedTimer = useRef<number | undefined>(undefined);
  // T53: the chosen hour whose plan B the next tap picks (null: normal taps).
  const [planFor, setPlanFor] = useState<string | null>(null);
  // Replacing already-stored UPV credentials (mistyped, or changed at the
  // university): without this the credentials form is only ever reachable
  // once, right after signing up.
  const [editingCredentials, setEditingCredentials] = useState(false);
  const [friendsOpen, setFriendsOpen] = useState(false);
  const friends = useFriends();
  const incomingRequests = friends.friends.filter((friend) => friend.relation === "incoming").length;

  // Only the newest load may write: a slow one (Realtime-triggered, or after a
  // save) must not undo a fresher result or error.
  const latestLoad = useRef(0);
  // Same guard for saves: only the newest one may settle the UI, so a slow
  // older save cannot overwrite a newer one's queue.
  const latestSave = useRef(0);

  const load = useCallback(async (refresh = false) => {
    const ticket = ++latestLoad.current;
    setError(null);
    try {
      // The boot prefetch (main.tsx) is used once, for the first plain load;
      // if it failed (e.g. a token being refreshed), read again.
      const prefetched = refresh ? null : takeFirstLoad();
      const read = () => Promise.all([getConfig(), getSchedule(refresh)]);
      const [nextConfig, nextSchedule] = prefetched
        ? await prefetched.catch(read)
        : await read();
      if (ticket !== latestLoad.current) return null;
      setConfig(nextConfig);
      setSchedule(nextSchedule);
      return nextSchedule;
    } catch (cause) {
      if (ticket !== latestLoad.current) return null;
      setError(cause instanceof Error ? cause.message : String(cause));
      return null;
    }
  }, []);

  const onRefreshed = useCallback(() => void load(), [load]);
  const refreshStatus = useRefreshStatus(onRefreshed);
  const refreshing = BACKEND === "local" ? localRefreshing : refreshStatus.pending;

  useEffect(() => {
    void load();
  }, [load]);

  const bookings = config?.bookings ?? [];

  // The UPV table is the current week; the queue books the next one. Fill in
  // the holidays the table cannot show (see `week.ts`).
  //
  // The clock keeps a tab left open across midnight or the weekly run honest.
  // The memo is keyed on what actually moves (the run instant and today's date
  // in the UPV's timezone), not on the clock itself, so it recomputes then and
  // not every minute.
  const now = useClock();
  const timeZone = config?.timezone ?? DEFAULT_TIMEZONE;
  const nextRunMs = config
    ? (nextRunAt(config.window.weekday, config.window.opens_at, now, timeZone)?.getTime() ?? null)
    : null;
  const phase = config
    ? runPhase(config.window.weekday, config.window.opens_at, config.window.closes_at, now, timeZone)
    : ({ kind: "idle" } as const);
  const today = zonedIsoDate(now, timeZone);
  const days = useMemo(
    () =>
      completeWeek(
        schedule?.days ?? [],
        nextRunMs === null ? null : new Date(nextRunMs),
        schedule?.activity.codacti ?? "",
        config?.bookings ?? [],
        now,
        timeZone,
      ),
    // `now` is deliberately absent: only its date (`today`) matters here.
    [schedule, nextRunMs, today, timeZone, config?.bookings],
  );

  // Start on the first day that already holds something of yours, else the
  // first one that is open.
  useEffect(() => {
    if (!schedule) return;
    const mine = days.findIndex((day) => day.slots.some((slot) => slot.queued));
    const open = days.findIndex((day) => !day.closed);
    setDayIndex(mine >= 0 ? mine : Math.max(open, 0));
  }, [schedule?.fetched_at, config?.window.weekday, config?.window.opens_at]);

  // «Mar 22 · 13:30-14:30» for each group on screen (T53: the list names the
  // date, as the day chips do).
  const dates = bookedDayNumbers(days, nextRunMs === null ? null : new Date(nextRunMs), timeZone);
  const slotNames = useMemo(() => {
    const names = new Map<string, { day: string; weekday: string; time: string }>();
    days.forEach((d, i) => {
      const weekday = shortDayName(d);
      const day = `${weekday}${dates[i] !== undefined ? ` ${dates[i]}` : ""}`;
      for (const slot of d.slots) names.set(slot.code, { day, weekday, time: slot.time });
    });
    return names;
  }, [days, dates.join()]);
  const label = (code: string) => {
    const name = slotNames.get(code);
    return name ? `${name.day} · ${name.time}` : code;
  };
  const shortLabel = (code: string) => {
    const name = slotNames.get(code);
    return name ? `${name.day} · ${name.time.split("-")[0]}` : code;
  };
  // On the plan B tile, short enough for one line: «las 07:35» on the same
  // day, «Lun 07:35» on another.
  // Hours of a day that is a holiday in the booked week (T54).
  const holidayCodes = useMemo(
    () => new Set(days.filter((d) => d.closed).flatMap((d) => d.slots.map((slot) => slot.code))),
    [days],
  );
  const isHoliday = (code: string) => holidayCodes.has(code);
  const planDe = (code: string) => {
    const owner = bookings.find((booking) => booking.alternatives.includes(code));
    const main = owner && slotNames.get(owner.group_code);
    if (!main) return undefined;
    const start = main.time.split("-")[0];
    return slotNames.get(code)?.day === main.day ? `las ${start}` : `${main.weekday} ${start}`;
  };

  const queuedCodes = useMemo(
    () => new Set(bookings.flatMap((booking) => [booking.group_code, ...booking.alternatives])),
    [bookings],
  );

  // Re-derive the days' queued flags (and the queued count) from a new
  // queue without refetching the schedule: `buildDays` over the raw groups
  // reconstructed from the slots already on screen is exactly the mapping
  // `getSchedule` applied when they were fetched, so the result is the same
  // schedule a reload would have built — minus the round trips.
  const withBookings = (current: Schedule, bookings: Booking[]): Schedule => ({
    ...current,
    days: buildDays(
      Object.fromEntries(
        current.days.flatMap((day) =>
          day.slots.map((slot) => [
            slot.code,
            {
              code: slot.code,
              state: slot.state,
              free_places: slot.free_places,
              day: day.name,
              time: slot.time,
            },
          ]),
        ),
      ),
      bookings,
    ),
    limits: { ...current.limits, queued: bookings.length },
  });

  const save = async (next: Booking[], added: boolean) => {
    const ticket = ++latestSave.current;
    // A load already in flight predates this save: its queue is about to be
    // stale, so it must not land afterwards and undo the optimistic (or
    // confirmed) one. Bumped again on success for loads started mid-save.
    latestLoad.current += 1;
    setBusy(true);
    setError(null);
    window.clearTimeout(notaTimer.current);
    setNota(null);
    window.clearTimeout(savedTimer.current);
    setSaveState("saving");
    const previousConfig = config;
    const previousSchedule = schedule;
    if (config) setConfig({ ...config, bookings: next });
    if (schedule) setSchedule(withBookings(schedule, next));
    try {
      // One round trip: the upsert returns the saved queue, which replaces
      // the optimistic guess. The schedule itself has not changed, so there
      // is nothing to reload.
      const saved = await putBookings(next);
      if (ticket !== latestSave.current) return;
      latestLoad.current += 1;
      setConfig((current) => (current ? { ...current, bookings: saved.bookings } : current));
      setSchedule((current) => (current ? withBookings(current, saved.bookings) : current));
      setSaveState("saved");
      savedTimer.current = window.setTimeout(() => {
        if (ticket === latestSave.current) setSaveState("idle");
      }, 2500);
      // Long enough for the bubble's ring (10) or drain (10b) to finish.
      if (added) {
        setJustAdded(true);
        window.setTimeout(() => {
          if (ticket === latestSave.current) setJustAdded(false);
        }, 450);
      } else {
        setJustRemoved(true);
        window.setTimeout(() => {
          if (ticket === latestSave.current) setJustRemoved(false);
        }, 400);
      }
    } catch (cause) {
      if (ticket !== latestSave.current) return;
      setConfig(previousConfig);
      setSchedule(previousSchedule);
      setSaveState("idle");
      const motivo = cause instanceof Error ? cause.message : String(cause);
      setNota({
        kind: "error",
        text: `${added ? "No se ha añadido" : "No se ha quitado"} la hora. ${motivo}`,
        retry: () => void save(next, added),
      });
    } finally {
      if (ticket === latestSave.current) setBusy(false);
    }
  };

  // A removal is applied at once and can be undone for 6 s (T53): undo puts
  // the hour back where it was, plan B included.
  const removeWithUndo = (next: Booking[], label: string, planB = false) => {
    const previous = bookings;
    void save(next, false);
    setNota({ kind: "deshacer", label, planB, undo: () => void save(previous, true) });
    notaTimer.current = window.setTimeout(() => setNota(null), 6000);
  };

  const toggleSlot = (slot: Slot) => {
    if (planFor) {
      // Choosing a plan B: the tapped hour becomes it (one per hour). Tapping
      // an hour already chosen, or the hour itself, just leaves this mode.
      const target = planFor;
      setPlanFor(null);
      if (queuedCodes.has(slot.code)) return;
      void save(
        bookings.map((booking) =>
          booking.group_code === target ? { ...booking, alternatives: [slot.code] } : booking,
        ),
        true,
      );
      return;
    }
    if (queuedCodes.has(slot.code)) {
      removeWithUndo(
        bookings
          .filter((booking) => booking.group_code !== slot.code)
          .map((booking) => ({
            ...booking,
            alternatives: booking.alternatives.filter((code) => code !== slot.code),
          })),
        shortLabel(slot.code),
        slot.is_alternative,
      );
      return;
    }
    void save([...bookings, { group_code: slot.code, alternatives: [] }], true);
  };

  const removeBooking = (groupCode: string) =>
    removeWithUndo(
      bookings.filter((booking) => booking.group_code !== groupCode),
      shortLabel(groupCode),
    );

  const startPlanB = (groupCode: string) => {
    setNota(null);
    setPlanFor(groupCode);
    // On a phone the list sits below the hours: bring the hours back.
    window.setTimeout(
      () => document.getElementById("plan-b")?.scrollIntoView({ behavior: "smooth", block: "start" }),
      0,
    );
  };

  const refresh = async () => {
    if (BACKEND === "local") {
      // The FastAPI dev server has no Realtime/rate-limit story: refresh
      // synchronously, same as before Phase 4.
      setLocalRefreshing(true);
      await load(true);
      setLocalRefreshing(false);
      return;
    }
    // Dispatches the Edge Function's rate-limited manual refresh; the
    // result lands 1-2 min later via `useRefreshStatus`'s Realtime
    // subscription, which then reloads the schedule (`onRefreshed` above).
    await refreshStatus.triggerManualRefresh();
  };

  const day = days[dayIndex];
  const limits = schedule?.limits;
  const limitReached = limits ? limits.queued >= limits.max_per_activity : false;
  const limitMax = limits?.max_per_activity ?? 6;
  const motivoLimite = `Ya tienes ${limitMax} de ${limitMax} horas elegidas. Quita una para añadir otra.`;
  const showBlocked = () => {
    window.clearTimeout(notaTimer.current);
    setNota({ kind: "limite", text: motivoLimite });
    notaTimer.current = window.setTimeout(() => setNota(null), 5000);
  };
  const goToHours = () => {
    setNota(null);
    document.getElementById("t-horas")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  const closeNota = () => {
    window.clearTimeout(notaTimer.current);
    setNota(null);
  };
  const nextRun = config ? (
    <NextRun
      weekday={config.window.weekday}
      opensAt={config.window.opens_at}
      timeZone={config.timezone}
    />
  ) : (
    "Cargando…"
  );

  // Why the table may be stale or the last action failed, in the head's words.
  const failure = error ?? refreshStatus.message;
  // The manual-refresh rate limit is a notice (the table is still valid), not a failure.
  const failureIsInfo = !error && refreshStatus.messageKind === "info";
  const tableRead = schedule ? tableReadLabel(schedule.fetched_at, now, timeZone) : null;
  const nextRunDate = nextRunMs === null ? null : new Date(nextRunMs);

  return (
    <>
      {editingCredentials && (
        <Suspense fallback={null}>
          <CredentialsDialog
            onClose={() => setEditingCredentials(false)}
            onSaved={() => {
              setEditingCredentials(false);
              void refreshStatus.triggerCredentialsRefresh();
            }}
          />
        </Suspense>
      )}
      {BACKEND === "supabase" && <FriendsLive notice={friends.notice} silenced={friendsOpen} />}
      {friendsOpen && (
        <Suspense fallback={null}>
          <FriendsDialog state={friends} onClose={() => setFriendsOpen(false)} />
        </Suspense>
      )}
      <header className="friso">
        <div className="friso__barra">
          <a className="friso__marca" href="./" aria-label="upv-auto, inicio">
            <Logo variant="fusionado" />
          </a>
          <div className="friso__acciones">
            <button
              className="boton boton--friso solo-escritorio"
              type="button"
              onClick={refresh}
              disabled={refreshing}
              aria-busy={refreshing || undefined}
            >
              {refreshing ? (
                <span className="girando">
                  <Refresh />
                </span>
              ) : (
                <Refresh />
              )}
              {refreshing ? "Actualizando…" : "Actualizar tabla"}
            </button>
            {BACKEND === "supabase" && (
              <FriendsButton
                incoming={incomingRequests}
                loading={friends.loading}
                onOpen={() => setFriendsOpen(true)}
              />
            )}
            {BACKEND === "supabase" && (
              <button
                className="boton-icono"
                type="button"
                onClick={() => setEditingCredentials(true)}
                title="Cambiar mis credenciales de la UPV"
                aria-label="Cambiar mis credenciales de la UPV"
              >
                <Key />
              </button>
            )}
            <ThemeToggle />
            {BACKEND === "supabase" && (
              <button
                className="boton-icono"
                type="button"
                onClick={() => void signOut()}
                title="Cerrar sesión"
                aria-label="Cerrar sesión"
              >
                <SignOut />
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="pagina" id="contenido">
        {schedule?.demo && (
          <p className="aviso aviso--atencion pagina__aviso" role="status">
            <Alert size={20} />
            <span>
              <strong>Datos de ejemplo.</strong> Esto es la tabla de prueba del proyecto, no tu
              cuenta de la UPV. Arranca sin <code>--demo</code> para ver tus grupos reales.
            </span>
          </p>
        )}

        <div className="cabeza">
          {/* The week bar already names the day, so the heading names the activity. */}
          <h1>{schedule ? describeActivity(schedule.activity) : "Cargando…"}</h1>
          {schedule && nextRunDate && (
            <p>
              {bookedWeekLabel(nextRunDate, timeZone)} · {runLabel(nextRunDate, timeZone)}
            </p>
          )}
          {refreshing ? (
            <span className="estado nota" role="status">
              <span className="punto punto--aviso" />
              Actualizando la tabla de la UPV…
            </span>
          ) : failure ? (
            <p
              className={failureIsInfo ? "aviso aviso--atencion" : "aviso aviso--error"}
              role={failureIsInfo ? "status" : "alert"}
            >
              {failure}
            </p>
          ) : (
            tableRead && (
              <span className="estado nota">
                <span className="punto" />
                Tabla de la UPV {tableRead}
              </span>
            )
          )}
          <RunNotice phase={phase} timeZone={timeZone} />
        </div>

        <section aria-labelledby="t-semana">
          {/* T49: the days are h3; this keeps the outline h1 → h2 → h3. */}
          <h2 id="t-semana" className="oculto-lector">
            Horas de la semana que viene
          </h2>
          <WeekBar days={days} activeIndex={dayIndex} onSelect={setDayIndex} dates={dates} />
          {planFor && (
            <div className="aviso aviso--atencion plan-b" id="plan-b" role="status">
              <span>
                Toca la hora que probamos si <strong>{shortLabel(planFor)}</strong> está llena.
              </span>
              <button className="boton boton--secundario" type="button" onClick={() => setPlanFor(null)}>
                Cancelar
              </button>
            </div>
          )}

          {schedule ? (
            <div className="semana">
              {days.map((d, i) => (
                <DayRail
                  key={`${i}-${d.name}`}
                  day={d}
                  index={i}
                  dateNumber={dates[i]}
                  hiddenOnMobile={d !== day}
                  busy={busy}
                  // A plan B does not count towards the limit of 6.
                  limitReached={limitReached && !planFor}
                  limitMax={limits?.max_per_activity}
                  onToggle={toggleSlot}
                  onBlocked={showBlocked}
                  planDe={planDe}
                  choosingPlan={planFor !== null}
                />
              ))}
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {Array.from({ length: 6 }, (_, index) => (
                <div className="skeleton" key={index} />
              ))}
            </div>
          )}
          <ul className="leyenda nota" aria-label="Leyenda">
            <li>
              <span className="azulejo__pip" />
              Hay plazas
            </li>
            <li>
              <span className="azulejo__pip" style={{ background: "var(--uso-pocas)" }} />
              Pocas plazas
            </li>
            <li>
              <span className="azulejo__pip azulejo__pip--hueco" />
              Llena esta semana (se puede pedir)
            </li>
            <li>
              <span className="muestra-color" style={{ background: "var(--uso-lleno-fondo)" }} />
              Festivo
            </li>
            <li>
              <span
                className="muestra-color"
                style={{ background: "var(--uso-en-cola)", borderColor: "var(--uso-en-cola)" }}
              />
              Elegida
            </li>
          </ul>
        </section>

        {limits && config ? (
          <QueuePanel
            bookings={bookings}
            label={label}
            shortLabel={shortLabel}
            isHoliday={isHoliday}
            limits={limits}
            nextRun={nextRun}
            friends={
              BACKEND === "supabase" && (
                <FriendsWeek friends={friends.friends} days={days} bookings={bookings} />
              )
            }
            busy={busy}
            saveState={saveState}
            emailNotifications={config.email_notifications}
            justAdded={justAdded}
            justRemoved={justRemoved}
            onRemove={removeBooking}
            onPlanB={startPlanB}
          />
        ) : (
          <QueuePanelSkeleton />
        )}
      </main>

      <p id={MOTIVO_LIMITE_ID} className="oculto-lector">
        {motivoLimite}
      </p>
      <div className="nota-flotante" role={nota?.kind === "error" ? "alert" : "status"}>
        {nota && (
          <div className={`aviso ${nota.kind === "error" ? "aviso--error" : "aviso--atencion"} nota-flotante__caja`}>
            {nota.kind === "deshacer" ? (
              <span>
                Has quitado {nota.planB ? "el plan B " : ""}
                <strong>{nota.label}</strong>.
              </span>
            ) : (
              <span>{nota.text}</span>
            )}
            {nota.kind === "error" ? (
              <button className="boton boton--secundario" type="button" onClick={nota.retry}>
                Reintentar
              </button>
            ) : nota.kind === "deshacer" ? (
              <button
                className="boton boton--secundario"
                type="button"
                onClick={() => {
                  closeNota();
                  nota.undo();
                }}
              >
                Deshacer
              </button>
            ) : (
              <button className="boton boton--secundario" type="button" onClick={goToHours}>
                Ver tus horas
              </button>
            )}
            {/* T53: the note can be closed, so it never sits on the hours. */}
            <button className="cerrar nota-flotante__cerrar" type="button" onClick={closeNota} aria-label="Cerrar aviso">
              <Close size={18} />
            </button>
          </div>
        )}
      </div>
      <div className="barra-movil" role="region" aria-label="Resumen">
        {/* T46: the bar's main action is your hours (step 6 of the main path),
            not the rate-limited refresh. */}
        <button className="barra-movil__texto" type="button" onClick={goToHours}>
          <strong>
            {/* 8 · The count rolls to its new value. */}
            <NumberFlow value={bookings.length} /> de {limitMax} elegidas
            <span aria-hidden="true"> ›</span>
          </strong>
          {saveState === "idle" ? (
            <span className="nota">{nextRun}</span>
          ) : (
            <span className={`nota guardado guardado--${saveState}`}>
              {saveState === "saving" ? "Guardando…" : "✓ Guardado"}
            </span>
          )}
        </button>
        <button
          className="boton boton--secundario"
          type="button"
          onClick={refresh}
          disabled={refreshing}
          aria-busy={refreshing || undefined}
        >
          {refreshing ? (
            <span className="girando">
              <Refresh />
            </span>
          ) : (
            <Refresh />
          )}
          {refreshing ? "Actualizando…" : "Actualizar"}
        </button>
      </div>
    </>
  );
}
