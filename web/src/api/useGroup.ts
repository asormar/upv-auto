// The user's group: who is in it, its hours and the invitations received.
// Read in parallel with the rest of the page, which never waits for it: while
// there is no answer (or the database has no groups yet) everything behaves as
// if groups did not exist. Realtime on `group_signals` says when to read
// again, with the same safety net as `useFriends` (foreground and slow poll).
// Supabase only.

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { BACKEND, dismissGroupNotice, getGroup, subscribeToGroupSignals } from "../api";
import { readGroup, type GroupState } from "../group";
import { expectsGroup, rememberGroup } from "./sessionHint";

const ENABLED = BACKEND === "supabase";
const POLL_MS = 90_000;
const DEBOUNCE_MS = 250;
const NEWS_MS = 5000;
/** The panel holds its skeleton this long for a group, then goes on without it. */
const HOLD_MS = 3000;

export interface GroupNews {
  id: number;
  text: string;
}

export interface GroupStore {
  /** Null until a read works, and for good when the database has no groups. */
  state: GroupState | null;
  /** True until the first read settles. */
  loading: boolean;
  /** The side panel should wait: a group is expected and has not arrived. */
  hold: boolean;
  /** An invitation that arrived with the page open, for the screen reader. */
  news: GroupNews | null;
  /**
   * Runs a change, showing `optimistic` meanwhile and going back if it fails.
   * Reads in flight are dropped, so none can land on top of the change. Throws
   * what the operation threw; `fresh` is the state read right after it (null
   * when that read failed).
   */
  write: (
    operation: () => Promise<unknown>,
    optimistic?: GroupState,
  ) => Promise<{ fresh: Promise<GroupState | null> }>;
  dismissNotice: () => void;
}

/** @param onChanged the group changed, so what depends on it (friends' hours) did too. */
export function useGroup(onChanged: () => void): GroupStore {
  const [state, setState] = useState<GroupState | null>(null);
  const [loading, setLoading] = useState(ENABLED);
  const [hold, setHold] = useState(() => ENABLED && expectsGroup());
  const [news, setNews] = useState<GroupNews | null>(null);
  const newsTimer = useRef<number>();
  const alive = useRef(true);
  const current = useRef<GroupState | null>(null);
  // Only the newest read may land, and none that overlapped a write.
  const latestRead = useRef(0);
  const reading = useRef<{ ticket: number; read: Promise<GroupState | null> } | null>(null);
  const latestWrite = useRef(0);
  const writing = useRef(0);
  /** The database has no groups: stop asking until the page is loaded again. */
  const missing = useRef(false);
  const onChangedRef = useRef(onChanged);
  onChangedRef.current = onChanged;

  const show = useCallback((next: GroupState | null) => {
    current.current = next;
    if (alive.current) setState(next);
  }, []);

  const reload = useCallback((): Promise<GroupState | null> => {
    // A write in flight reads again when it ends.
    if (!ENABLED || missing.current || writing.current > 0) return Promise.resolve(null);
    const ticket = ++latestRead.current;
    const read = (async (): Promise<GroupState | null> => {
      let next: GroupState | null = null;
      try {
        const payload = await getGroup();
        if (payload) next = readGroup(payload);
        else missing.current = true;
      } catch (cause) {
        // The last good answer stays on screen; the poll will try again.
        console.error(cause);
      }
      if (ticket !== latestRead.current) {
        // A newer read took over: its answer is the one to wait for.
        return reading.current?.ticket === ticket ? null : (reading.current?.read ?? null);
      }
      if (!alive.current) return null;
      if (next) {
        const known = current.current && new Set(current.current.invitations.map((row) => row.id));
        const arrived = known && next.invitations.find((row) => !known.has(row.id));
        if (arrived) {
          setNews({ id: ticket, text: `${arrived.leader_alias} te invita a «${arrived.group_name}»` });
          window.clearTimeout(newsTimer.current);
          newsTimer.current = window.setTimeout(() => setNews(null), NEWS_MS);
        }
        show(next);
        rememberGroup(next.group !== null);
      }
      setLoading(false);
      setHold(false);
      return next;
    })();
    reading.current = { ticket, read };
    return read;
  }, [show]);

  useEffect(() => {
    alive.current = true;
    if (!ENABLED) return;
    void reload();
    const giveUp = window.setTimeout(() => setHold(false), HOLD_MS);

    let poll: number | undefined;
    const stop = () => window.clearInterval(poll);
    const start = () => {
      stop();
      poll = window.setInterval(() => void reload(), POLL_MS);
    };
    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        void reload();
        start();
      } else {
        stop();
      }
    };
    if (document.visibilityState === "visible") start();
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      alive.current = false;
      window.clearTimeout(giveUp);
      window.clearTimeout(newsTimer.current);
      stop();
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [reload]);

  // Realtime, once a read has shown that the database has groups.
  const available = state !== null;
  useEffect(() => {
    if (!available) return;
    let debounce: number | undefined;
    let status: string | null = null;
    let active = true;
    const schedule = () => {
      window.clearTimeout(debounce);
      debounce = window.setTimeout(() => {
        if (!active) return;
        void reload();
        onChangedRef.current();
      }, DEBOUNCE_MS);
    };
    const unsubscribe = subscribeToGroupSignals(schedule, (next) => {
      // Joining again after a drop: whatever happened meanwhile was never delivered.
      if (next === "SUBSCRIBED" && status !== null && status !== "SUBSCRIBED") schedule();
      status = next;
    });
    return () => {
      active = false;
      window.clearTimeout(debounce);
      unsubscribe();
    };
  }, [available, reload]);

  const write = useCallback(
    async (operation: () => Promise<unknown>, optimistic?: GroupState) => {
      const ticket = ++latestWrite.current;
      const previous = current.current;
      latestRead.current += 1;
      writing.current += 1;
      if (optimistic) show(optimistic);
      const settle = () => {
        writing.current -= 1;
        latestRead.current += 1;
        onChangedRef.current();
        return reload();
      };
      try {
        await operation();
      } catch (cause) {
        if (optimistic && ticket === latestWrite.current) show(previous);
        // It may have failed because the group is no longer what was on screen.
        void settle();
        throw cause;
      }
      return { fresh: settle() };
    },
    [reload, show],
  );

  const dismissNotice = useCallback(() => {
    const shown = current.current;
    if (!shown) return;
    // If it fails the notice simply comes back with the next read.
    write(dismissGroupNotice, { ...shown, notice: null }).catch(() => {});
  }, [write]);

  return useMemo(
    () => ({ state, loading, hold, news, write, dismissNotice }),
    [state, loading, hold, news, write, dismissNotice],
  );
}
