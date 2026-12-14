import NumberFlow from "@number-flow/react";
import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import {
  BACKEND,
  getConfig,
  getSchedule,
  putBookings,
  setGroupBookings,
  setGroupHour,
  signOut,
  takeFirstLoad,
  type Booking,
  type Choice,
  type Config,
  type Schedule,
  type Slot,
} from "./api";
import { useFriends } from "./api/useFriends";
import { useGroup } from "./api/useGroup";
import { useRefreshStatus } from "./api/useRefreshStatus";
import { DayRail } from "./components/DayRail";
import { MOTIVO_LIMITE_ID, type GroupTile } from "./components/Azulejo";
import { FriendsButton } from "./components/FriendsButton";
import { FriendsLive } from "./components/FriendsLive";
import { FriendsWeek } from "./components/FriendsWeek";
import { GroupCard } from "./components/GroupCard";
import { RunNotice } from "./components/RunNotice";
import { QueuePanel } from "./components/QueuePanel";
import { QueuePanelSkeleton } from "./components/QueuePanelSkeleton";
import { Logo } from "./components/Logo";
import type { SaveState } from "./components/SavedMark";
import { ThemeToggle } from "./components/ThemeToggle";
import { WeekBar, bookedDayNumbers, dayLabel, shortDayName } from "./components/WeekBar";
import { Alert, Close, GroupMark, Key, Refresh, SignOut } from "./components/icons";
import { describeActivity } from "./activity";
import { NextRun } from "./components/NextRun";
import {
  effectiveHours,
  groupBookings,
  withGroupBookings,
  withOptOut,
  type GroupState,
  type Hour,
} from "./group";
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

const NO_BOOKINGS: Booking[] = [];

/** What the next tap on the week picks: the plan B of an own hour, an hour for
 * the whole group, or the plan B of one of the group's. */
type Mode = { kind: "plan" | "group-plan"; target: string } | { kind: "group" };

/** Where a change shows «Guardando…»: the user's hours or the group's card. */
type Place = "hours" | "group";

interface Note {
  error?: boolean;
  body: ReactNode;
  action: { label: string; run: () => void } | null;
}

/** One change to the hours, as `commit` applies it. */
interface Change {
  place: Place;
  /** For the sentence if it fails: was something being added or removed? */
  added: boolean;
  /** The user's own queue after the change, when it changes. Never the merged list. */
  own?: Booking[];
  /** The group after the change, when it changes. */
  group?: GroupState;
  run: () => Promise<void>;
}

/** Saves the user's own hours. */
function saveOwn(own: Booking[], added: boolean): Change {
  return { place: "hours", added, own, run: async () => void (await putBookings(own)) };
}

// Re-derive the days' queued flags (and the queued count) from the hours
// without refetching the schedule: `buildDays` over the raw groups
// reconstructed from the slots already on screen is exactly the mapping
// `getSchedule` applied when they were fetched.
function withHours(current: Schedule, hours: Choice[]): Schedule {
  return {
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
      hours,
    ),
    limits: { ...current.limits, queued: hours.length },
  };
}

const smooth = (): ScrollBehavior =>
  window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";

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
  // Feedback for the tile just tapped, next to the bottom bar (T44, T45): a
  // blocked tile says why, and a failed save says so where the thumb is, with
  // a retry, instead of only reverting.
  // T53: a removal can be undone for a few seconds.
  const [nota, setNota] = useState<Note | null>(null);
  const notaTimer = useRef<number | undefined>(undefined);
  // T53: «Guardando…» while a change is in flight, «✓ Guardado» for a moment after.
  const [save, setSave] = useState<{ place: Place; state: SaveState }>({ place: "hours", state: "idle" });
  const savedTimer = useRef<number | undefined>(undefined);
  // What the next tap picks (null: normal taps).
  const [mode, setMode] = useState<Mode | null>(null);
  const modeOpener = useRef<HTMLElement | null>(null);
  // Replacing already-stored UPV credentials (mistyped, or changed at the
  // university): without this the credentials form is only ever reachable
  // once, right after signing up.
  const [editingCredentials, setEditingCredentials] = useState(false);
  const [dialog, setDialog] = useState<"friends" | "group" | null>(null);
  const friends = useFriends();
  // Friends' hours include their group's, so they are read again with it.
  const group = useGroup(friends.reload);
  const groupState = group.state;
  const invitations = groupState?.invitations.length ?? 0;
  const incomingRequests = friends.friends.filter((friend) => friend.relation === "incoming").length;

  // Only the newest load may write: a slow one (Realtime-triggered, or after a
  // save) must not undo a fresher result or error.
  const latestLoad = useRef(0);
  // Same guard for saves: only the newest one may settle the UI, so a slow
  // older save cannot overwrite a newer one's queue.
  const latestSave = useRef(0);
  // Changes reach the server one at a time, in the order they were made: an
  // undo pressed while its change is still on the way must arrive after it.
  const line = useRef<Promise<unknown>>(Promise.resolve());
  const inLine = useRef(0);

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

  /** The user's own hours: what `booking_queue` holds, and all it may hold. */
  const own = config?.bookings ?? NO_BOOKINGS;
  const ownRef = useRef(own);
  ownRef.current = own;
  const limitMax = config?.limits.max_per_activity ?? 6;
  /** What Saturday will try: the group's hours and the user's own. Display only. */
  const { hours, noRoom } = useMemo(
    () => effectiveHours(own, groupState, limitMax),
    [own, groupState, limitMax],
  );
  const table = useMemo(() => schedule && withHours(schedule, hours), [schedule, hours]);

  // The group's answer carries the own hours the server has. If they are not
  // the ones on screen (changed on another device), read them again: the next
  // change saves the whole list, and would bring back what was removed there.
  useEffect(() => {
    if (!groupState || !config || inLine.current > 0) return;
    const known = new Set(groupState.ownCodes);
    if (known.size !== own.length || own.some((booking) => !known.has(booking.group_code))) void load();
  }, [groupState?.ownCodes]);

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
        table?.days ?? [],
        nextRunMs === null ? null : new Date(nextRunMs),
        schedule?.activity.codacti ?? "",
        hours,
        now,
        timeZone,
      ),
    // `now` is deliberately absent: only its date (`today`) matters here.
    [table, nextRunMs, today, timeZone, hours],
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
    const names = new Map<string, { day: string; weekday: string; time: string; long: string }>();
    days.forEach((d, i) => {
      const weekday = shortDayName(d);
      const day = `${weekday}${dates[i] !== undefined ? ` ${dates[i]}` : ""}`;
      const long = dayLabel(d, dates[i]);
      for (const slot of d.slots) names.set(slot.code, { day, weekday, time: slot.time, long });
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
  /** «lunes 21 a las 18:30», for a screen reader. */
  const spoken = (code: string) => {
    const name = slotNames.get(code);
    return name ? `${name.long} a las ${name.time.split("-")[0]}` : code;
  };
  // Hours of a day that is a holiday in the booked week (T54).
  const holidayCodes = useMemo(
    () => new Set(days.filter((d) => d.closed).flatMap((d) => d.slots.map((slot) => slot.code))),
    [days],
  );
  const isHoliday = (code: string) => holidayCodes.has(code);
  /** The hour `code` stands in for. The user's own plan B goes before the
   * group's: the tile is the only place it can be removed. */
  const planOwner = (code: string) =>
    hours.find((hour) => !hour.group_plan && hour.alternatives.includes(code)) ??
    hours.find((hour) => hour.alternatives.includes(code));
  // Short enough for one line of the tile: «18:30» on the same day, «Lun
  // 18:30» on another.
  const planStart = (code: string, owner: Hour) => {
    const main = slotNames.get(owner.group_code);
    if (!main) return undefined;
    const start = main.time.split("-")[0];
    const sameDay = slotNames.get(code)?.day === main.day;
    return { sameDay, text: sameDay ? start : `${main.weekday} ${start}` };
  };
  const planDe = (code: string) => {
    const owner = planOwner(code);
    const start = owner && planStart(code, owner);
    return start && (start.sameDay ? `las ${start.text}` : start.text);
  };

  const queuedCodes = useMemo(
    () => new Set(hours.flatMap((hour) => [hour.group_code, ...hour.alternatives])),
    [hours],
  );

  const currentGroup = groupState?.group ?? null;
  const groupCodes = useMemo(
    () => new Set(currentGroup?.hours.map((hour) => hour.group_code)),
    [currentGroup],
  );
  const groupTile = (code: string): GroupTile | undefined => {
    if (!groupState || !currentGroup) return undefined;
    const hour = hours.find((row) => row.group_code === code);
    if (mode && mode.kind !== "plan" && groupCodes.has(code)) return { kind: "taken", going: !!hour };
    if (hour) return hour.from_group ? { kind: "going" } : undefined;
    if (groupCodes.has(code)) return { kind: groupState.optedOut.includes(code) ? "out" : "no-room" };
    const owner = planOwner(code);
    return owner?.group_plan
      ? { kind: "plan", short: planStart(code, owner)?.text ?? owner.group_code, full: spoken(owner.group_code) }
      : undefined;
  };

  const closeNota = () => {
    window.clearTimeout(notaTimer.current);
    setNota(null);
  };
  const showNota = (note: Note, ms?: number) => {
    closeNota();
    setNota(note);
    if (ms) notaTimer.current = window.setTimeout(() => setNota(null), ms);
  };

  const focusHeading = (id: string) => document.getElementById(id)?.focus({ preventScroll: true });
  const goTo = (id: string) => {
    closeNota();
    focusHeading(id);
    document.getElementById(id)?.scrollIntoView({ behavior: smooth(), block: "start" });
  };
  const goToHours = () => goTo("t-horas");

  /**
   * Applies a change at once and saves it. Resolves to null when it failed or
   * a newer change took over; otherwise `fresh` is the group as read after it,
   * and `current` says whether this is still the last change.
   */
  const commit = async (change: Change) => {
    const ticket = ++latestSave.current;
    const current = () => ticket === latestSave.current;
    const focused = document.activeElement;
    const previousOwn = ownRef.current;
    const putOwn = (bookings: Booking[]) => {
      // A load already in flight predates this change: its queue is about to
      // be stale, so it must not land afterwards and undo it.
      latestLoad.current += 1;
      setConfig((shown) => (shown ? { ...shown, bookings } : shown));
    };
    setBusy(true);
    setError(null);
    closeNota();
    window.clearTimeout(savedTimer.current);
    setSave({ place: change.place, state: "saving" });
    if (change.own) putOwn(change.own);

    inLine.current += 1;
    const turn = line.current.then(change.run).finally(() => {
      inLine.current -= 1;
    });
    line.current = turn.catch(() => {});
    try {
      const written = change.group ? await group.write(() => turn, change.group) : await turn;
      if (!current()) return null;
      // Again, for loads that started while it was saving.
      if (change.own) putOwn(change.own);
      setSave({ place: change.place, state: "saved" });
      savedTimer.current = window.setTimeout(() => {
        if (current()) setSave({ place: change.place, state: "idle" });
      }, 2500);
      return { fresh: written ? written.fresh : Promise.resolve(null), current };
    } catch (cause) {
      if (!current()) return null;
      if (change.own) putOwn(previousOwn);
      setSave({ place: change.place, state: "idle" });
      const motivo = cause instanceof Error ? cause.message : String(cause);
      showNota({
        error: true,
        body:
          change.place === "group"
            ? motivo
            : `${change.added ? "No se ha añadido" : "No se ha quitado"} la hora. ${motivo}`,
        action: { label: "Reintentar", run: () => void commit(change) },
      });
      return null;
    } finally {
      if (current()) {
        setBusy(false);
        // The button that was pressed was disabled meanwhile, or is gone with
        // its row: give the focus back instead of leaving it on the page.
        window.setTimeout(() => {
          if (!current() || document.activeElement !== document.body || focused === document.body) return;
          if (focused instanceof HTMLElement) focused.focus({ preventScroll: true });
          if (document.activeElement === document.body) {
            focusHeading(change.place === "group" ? "t-grupo" : "t-horas");
          }
        }, 50);
      }
    }
  };

  /** « Entra Lun 21 · 18:30, del grupo.»: the group hour that takes the freed place. */
  const enters = (nextOwn: Booking[], nextGroup: GroupState | null) => {
    const before = new Set(hours.map((hour) => hour.group_code));
    const next = effectiveHours(nextOwn, nextGroup, limitMax).hours.find(
      (hour) => hour.from_group && !before.has(hour.group_code),
    );
    return next ? (
      <>
        {" "}
        Entra <strong>{shortLabel(next.group_code)}</strong>, del grupo.
      </>
    ) : null;
  };

  // A removal is applied at once and can be undone for 6 s (T53): undo puts
  // the hour back where it was, plan B included.
  const commitWithUndo = (change: Change, body: ReactNode, undo: Change) => {
    void commit(change);
    showNota({ body, action: { label: "Deshacer", run: () => void commit(undo) } }, 6000);
  };

  const removeWithUndo = (next: Booking[], name: string, planB = false) =>
    commitWithUndo(
      saveOwn(next, false),
      <>
        Has quitado {planB ? "el plan B " : ""}
        <strong>{name}</strong>.{enters(next, groupState)}
      </>,
      saveOwn(own, true),
    );

  const removeBooking = (groupCode: string) =>
    removeWithUndo(
      own.filter((booking) => booking.group_code !== groupCode),
      shortLabel(groupCode),
    );

  /** Stop going to a group hour. If it was also the user's own, the server
   * takes it out of their queue too, so undoing has to put it back there. */
  const leaveHour = (code: string) => {
    if (!groupState) return;
    const wasOwn = own.some((booking) => booking.group_code === code);
    const nextOwn = own.filter((booking) => booking.group_code !== code);
    const nextGroup = withOptOut(groupState, code, true);
    commitWithUndo(
      {
        place: "hours",
        added: false,
        own: wasOwn ? nextOwn : undefined,
        group: nextGroup,
        run: () => setGroupHour(code, false),
      },
      <>
        Te has quitado de <strong>{shortLabel(code)}</strong>. El resto del grupo sigue igual.
        {enters(nextOwn, nextGroup)}
      </>,
      {
        place: "hours",
        added: true,
        own: wasOwn ? own : undefined,
        group: groupState,
        run: async () => {
          await setGroupHour(code, true);
          if (wasOwn) await putBookings(own);
        },
      },
    );
  };

  const showFull = (purpose: string) =>
    showNota(
      {
        body: `Ya tienes ${limitMax} de ${limitMax} horas elegidas. Quita una para ${purpose}.`,
        action: { label: "Ver tus horas", run: goToHours },
      },
      5000,
    );
  const showBlocked = () => showFull("añadir otra");
  const showNoRoom = () => showFull("ir con el grupo");

  const joinHour = (code: string) => {
    if (!groupState) return;
    if (hours.length >= limitMax && !own.some((booking) => booking.group_code === code)) {
      showNoRoom();
      return;
    }
    void commit({
      place: "hours",
      added: true,
      group: withOptOut(groupState, code, false),
      run: () => setGroupHour(code, true),
    });
  };

  const groupChange = (state: GroupState, list: Choice[], added: boolean): Change => ({
    place: "group",
    added,
    group: state,
    run: () => setGroupBookings(list),
  });

  const removeFromGroup = (next: Choice[], body: ReactNode) => {
    if (!groupState || !currentGroup) return;
    commitWithUndo(
      groupChange(withGroupBookings(groupState, next), next, false),
      body,
      groupChange(groupState, groupBookings(currentGroup), true),
    );
  };
  const removeGroupHour = (code: string) => {
    if (!currentGroup) return;
    removeFromGroup(
      groupBookings(currentGroup).filter((hour) => hour.group_code !== code),
      <>
        Has quitado <strong>{shortLabel(code)}</strong> del grupo. Sale de la lista de todos.
      </>,
    );
  };
  const removeGroupPlan = (code: string) => {
    const plan = currentGroup?.hours.find((hour) => hour.group_code === code)?.alternatives[0];
    if (!currentGroup || !plan) return;
    removeFromGroup(
      groupBookings(currentGroup).map((hour) =>
        hour.group_code === code ? { ...hour, alternatives: [] } : hour,
      ),
      <>
        Has quitado el plan B del grupo <strong>{shortLabel(plan)}</strong>.
      </>,
    );
  };

  const pickForGroup = async (code: string, target: string | null) => {
    if (!groupState || !currentGroup) return;
    if (groupCodes.has(code)) {
      showNota(
        {
          body: (
            <>
              <strong>{shortLabel(code)}</strong> ya es hora del grupo. Toca otra.
            </>
          ),
          action: null,
        },
        5000,
      );
      return;
    }
    setMode(null);
    const list = groupBookings(currentGroup);
    if (target) {
      const next = list.map((hour) => (hour.group_code === target ? { ...hour, alternatives: [code] } : hour));
      void commit(groupChange(withGroupBookings(groupState, next), next, true));
      return;
    }
    const next = [
      // An hour cannot be the plan B of another once it is the group's.
      ...list.map((hour) => ({ ...hour, alternatives: hour.alternatives.filter((plan) => plan !== code) })),
      { group_code: code, alternatives: [] },
    ];
    const done = await commit(groupChange(withGroupBookings(groupState, next), next, true));
    if (!done) return;
    const fresh = (await done.fresh)?.group;
    if (!done.current()) return;
    const going = fresh?.hours.find((hour) => hour.group_code === code)?.going.length;
    const members = (fresh ?? currentGroup).members.length;
    const more = next.length < currentGroup.max_hours;
    showNota(
      {
        body: (
          <>
            Nueva hora del grupo: <strong>{shortLabel(code)}</strong>.
            {members === 1
              ? " Entrará en la lista de quien acepte la invitación."
              : going !== undefined && ` Entra en la lista de ${going} de ${members}.`}
          </>
        ),
        action: more
          ? { label: "Elegir otra", run: () => startMode({ kind: "group" }) }
          : { label: "Ver el grupo", run: () => goTo("t-grupo") },
      },
      8000,
    );
  };

  const toggleSlot = (slot: Slot) => {
    const code = slot.code;
    if (mode && mode.kind !== "plan") {
      void pickForGroup(code, mode.kind === "group-plan" ? mode.target : null);
      return;
    }
    if (mode) {
      // Choosing a plan B: the tapped hour becomes it (one per hour). Tapping
      // an hour already chosen, or the hour itself, just leaves this mode.
      const { target } = mode;
      setMode(null);
      if (queuedCodes.has(code)) return;
      const next = own.map((booking) =>
        booking.group_code === target ? { ...booking, alternatives: [code] } : booking,
      );
      void commit(saveOwn(next, true));
      return;
    }
    const tile = groupTile(code);
    if (tile?.kind === "going") return leaveHour(code);
    if (tile?.kind === "out") return joinHour(code);
    if (tile?.kind === "no-room") return showNoRoom();
    if (tile) {
      showNota(
        {
          body: currentGroup?.is_leader
            ? "Es el plan B del grupo. Puedes quitarlo en la tarjeta del grupo."
            : `Es el plan B del grupo. Lo elige ${currentGroup?.leader_alias}.`,
          action: { label: "Ver el grupo", run: () => goTo("t-grupo") },
        },
        5000,
      );
      return;
    }
    if (queuedCodes.has(code)) {
      removeWithUndo(
        own
          .filter((booking) => booking.group_code !== code)
          .map((booking) => ({
            ...booking,
            alternatives: booking.alternatives.filter((plan) => plan !== code),
          })),
        shortLabel(code),
        slot.is_alternative,
      );
      return;
    }
    void commit(saveOwn([...own, { group_code: code, alternatives: [] }], true));
  };

  // What to do once the change just asked for is on screen: the dialog has
  // given the focus back, or the notice above the week exists.
  const afterPaint = useRef<(() => void) | null>(null);
  useEffect(() => {
    const then = afterPaint.current;
    afterPaint.current = null;
    then?.();
  }, [mode, dialog]);

  const startMode = (next: Mode) => {
    closeNota();
    modeOpener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setDialog(null);
    setMode(next);
    // On a phone the list sits below the hours: bring the hours back.
    afterPaint.current = () => {
      const notice = document.getElementById("plan-b");
      if (next.kind === "plan") {
        notice?.scrollIntoView({ behavior: smooth(), block: "start" });
        return;
      }
      notice?.querySelector("button")?.focus({ preventScroll: true });
      document.getElementById("semana")?.scrollIntoView({ behavior: smooth(), block: "start" });
    };
  };
  const cancelMode = () => {
    const opener = modeOpener.current;
    const kind = mode?.kind;
    setMode(null);
    afterPaint.current = () => {
      if (document.activeElement !== document.body) return;
      if (opener?.isConnected) opener.focus({ preventScroll: true });
      else focusHeading(kind === "plan" ? "t-horas" : "t-grupo");
    };
  };

  useEffect(() => {
    if (!mode) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") cancelMode();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [mode]);

  // The group, or the hour whose plan B was being chosen, may go away meanwhile.
  const modeGone =
    mode !== null &&
    mode.kind !== "plan" &&
    (!currentGroup?.is_leader || (mode.kind === "group-plan" && !groupCodes.has(mode.target)));
  useEffect(() => {
    if (modeGone) setMode(null);
  }, [modeGone]);

  const openDialog = (tab: "friends" | "group") => {
    closeNota();
    setMode(null);
    setDialog(tab);
  };
  const leaveDialog = (then: () => void) => {
    afterPaint.current = then;
    setDialog(null);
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
  const limits = table?.limits;
  const limitReached = limits ? limits.queued >= limits.max_per_activity : false;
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
      {BACKEND === "supabase" && (
        <>
          <FriendsLive notice={friends.notice} silenced={dialog !== null} />
          <FriendsLive notice={group.news} silenced={dialog !== null} />
        </>
      )}
      {dialog && (
        <Suspense fallback={null}>
          <FriendsDialog
            state={friends}
            group={group}
            initialTab={dialog}
            shortLabel={shortLabel}
            onClose={() => setDialog(null)}
            onPickHour={() => startMode({ kind: "group" })}
            onSeeHours={() => leaveDialog(() => goTo("t-grupo"))}
            onGroupLeft={(body) =>
              leaveDialog(() => {
                showNota({ body, action: null }, 6000);
                // «Ver grupo», which opened the dialog, left with the group.
                if (document.activeElement === document.body) focusHeading("t-horas");
              })
            }
          />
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
                requests={incomingRequests}
                invitations={invitations}
                loading={friends.loading || group.loading}
                onOpen={() => openDialog(invitations > 0 ? "group" : "friends")}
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

        <section id="semana" aria-labelledby="t-semana">
          {/* T49: the days are h3; this keeps the outline h1 → h2 → h3. */}
          <h2 id="t-semana" className="oculto-lector">
            Horas de la semana que viene
          </h2>
          <WeekBar days={days} activeIndex={dayIndex} onSelect={setDayIndex} dates={dates} />
          {mode && (
            <div
              className={`aviso aviso--atencion plan-b${mode.kind === "plan" ? "" : " plan-b--grupo"}`}
              id="plan-b"
              role="status"
            >
              {mode.kind === "group" ? (
                <span>
                  Toca la hora para <strong>{currentGroup?.name}</strong>. Entra en la lista de todo el grupo,
                  no solo en la tuya.
                </span>
              ) : mode.kind === "group-plan" ? (
                <span>
                  Toca la hora que probamos para quien no consiga plaza en{" "}
                  <strong>{shortLabel(mode.target)}</strong>. El grupo puede quedar repartido.
                </span>
              ) : (
                <span>
                  Toca la hora que probamos si <strong>{shortLabel(mode.target)}</strong> está llena.
                </span>
              )}
              <button className="boton boton--secundario" type="button" onClick={cancelMode}>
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
                  // A plan B does not count towards the limit of 6, and the group has its own.
                  limitReached={limitReached && !mode}
                  limitMax={limits?.max_per_activity}
                  onToggle={toggleSlot}
                  onBlocked={showBlocked}
                  planDe={planDe}
                  choosing={mode?.kind}
                  groupTile={groupTile}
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
            {currentGroup && (
              <li>
                <GroupMark />
                Hora del grupo
              </li>
            )}
          </ul>
        </section>

        {limits && config && !group.hold ? (
          <QueuePanel
            hours={hours}
            noRoom={noRoom}
            leftGroup={groupState?.notice?.group_name ?? null}
            label={label}
            shortLabel={shortLabel}
            isHoliday={isHoliday}
            limits={limits}
            nextRun={nextRun}
            friends={
              BACKEND === "supabase" && (
                <FriendsWeek friends={friends.friends} days={days} bookings={hours} />
              )
            }
            group={
              groupState?.group && (
                <GroupCard
                  state={groupState}
                  noRoom={noRoom}
                  label={label}
                  shortLabel={shortLabel}
                  spoken={spoken}
                  isHoliday={isHoliday}
                  busy={busy}
                  saveState={save.place === "group" ? save.state : "idle"}
                  onOpen={() => openDialog("group")}
                  onPickHour={() => startMode({ kind: "group" })}
                  onRemoveHour={removeGroupHour}
                  onPlanB={(code) => startMode({ kind: "group-plan", target: code })}
                  onRemovePlanB={removeGroupPlan}
                  onJoin={joinHour}
                  onSeeHours={goToHours}
                />
              )
            }
            busy={busy}
            saveState={save.place === "hours" ? save.state : "idle"}
            emailNotifications={config.email_notifications}
            onRemove={removeBooking}
            onLeaveHour={leaveHour}
            onDismissLeftGroup={() => {
              group.dismissNotice();
              focusHeading("t-horas");
            }}
            onPlanB={(code) => startMode({ kind: "plan", target: code })}
          />
        ) : (
          <QueuePanelSkeleton />
        )}
      </main>

      <p id={MOTIVO_LIMITE_ID} className="oculto-lector">
        Ya tienes {limitMax} de {limitMax} horas elegidas. Quita una para añadir otra.
      </p>
      <div className="nota-flotante" role={nota?.error ? "alert" : "status"}>
        {nota && (
          <div className={`aviso ${nota.error ? "aviso--error" : "aviso--atencion"} nota-flotante__caja`}>
            <span>{nota.body}</span>
            {nota.action && (
              <button
                className="boton boton--secundario"
                type="button"
                onClick={() => {
                  closeNota();
                  nota.action?.run();
                }}
              >
                {nota.action.label}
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
            <NumberFlow value={hours.length} /> de {limitMax} elegidas
            <span aria-hidden="true"> ›</span>
          </strong>
          {save.state === "idle" ? (
            <span className="nota">{nextRun}</span>
          ) : (
            <span className={`nota guardado guardado--${save.state}`}>
              {save.state === "saving" ? "Guardando…" : "✓ Guardado"}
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
