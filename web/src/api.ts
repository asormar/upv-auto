// Facade: every component keeps importing from "./api". Which backend
// actually runs is picked once, from `VITE_BACKEND` (design.md's "Front
// backend" decision): `"local"` talks to the FastAPI dev server
// (`python -m upv_auto serve[--demo]`); anything else (the default) talks
// to Supabase.
//
// The Supabase backend is loaded with a dynamic `import()` on first use,
// never statically: this module is part of the initial bundle (the auth
// gate and the sign-in form import it), and a static edge here would pull
// `@supabase/supabase-js` into the first paint even though the signed-out
// screen only needs it after a submit (or, with a stored session, in
// parallel with the gate's loading step). Under `VITE_BACKEND=local` the
// dynamic branch is simply never taken. Imports are memoised, so every
// caller shares the one module load.

import * as local from "./api/local";
import { expectsGroup } from "./api/sessionHint";
import type { Backend, Booking, Choice, RefreshTrigger } from "./api/types";

export type {
  Backend,
  Booking,
  Choice,
  Config,
  Day,
  EffectiveHour,
  Friend,
  FriendRelation,
  Group,
  GroupHour,
  GroupInvitation,
  GroupMember,
  GroupPayload,
  Limits,
  Profile,
  RawGroup,
  RawGroups,
  RefreshTrigger,
  Schedule,
  Slot,
  SlotState,
} from "./api/types";
export type { RefreshRequestRow } from "./api/supabase";

export const BACKEND: "local" | "supabase" =
  import.meta.env.VITE_BACKEND === "local" ? "local" : "supabase";

type SupabaseBackend = typeof import("./api/supabase");

let supabasePromise: Promise<SupabaseBackend> | null = null;

function loadSupabase(): Promise<SupabaseBackend> {
  // Checked against the env literal (not `BACKEND`) so a local build can
  // fold this branch away and emit no Supabase chunk at all; the wrappers
  // below are never called under `VITE_BACKEND=local` anyway.
  if (import.meta.env.VITE_BACKEND === "local") {
    return Promise.reject(new Error("Supabase no está disponible en modo local."));
  }
  supabasePromise ??= import("./api/supabase");
  return supabasePromise;
}

function backend(): Promise<Backend> {
  return BACKEND === "local" ? Promise.resolve(local) : loadSupabase();
}

/**
 * Adapt a subscription-shaped helper (`onAuthStateChange`,
 * `subscribeToFriendships`, `subscribeToRefreshRequests`): each returns its
 * unsubscribe synchronously, but the module behind it now loads async.
 * The unsubscribe is honoured whenever it is called — before the module
 * lands it cancels the subscription outright (which `onAuthStateChange`
 * makes moot anyway: subscribing late replays the current session at once).
 */
function deferredSubscribe(
  subscribe: (module: SupabaseBackend) => () => void,
): () => void {
  let cancelled = false;
  let unsubscribe: (() => void) | null = null;
  void loadSupabase()
    .then((module) => {
      if (!cancelled) unsubscribe = subscribe(module);
    })
    .catch(() => {
      // No module, no subscription: the reads that ride on it report the
      // failure themselves (a missing chunk or missing env config).
    });
  return () => {
    cancelled = true;
    unsubscribe?.();
  };
}

export const getConfig = async (): Promise<import("./api/types").Config> =>
  (await backend()).getConfig();

export const getSchedule = async (refresh = false): Promise<import("./api/types").Schedule> =>
  (await backend()).getSchedule(refresh);

/**
 * The main screen's first read (config + schedule), started at boot when a
 * session is stored, so it runs while the auth gate checks the session and
 * the App chunk downloads instead of after both. `App` takes it once; any
 * later load goes to the server as usual. A failure here is not reported:
 * `takeFirstLoad` callers fall back to a fresh read. It is only good for a
 * few seconds: if the app mounts later (the gate asked for credentials, or
 * someone else signed in), it reads afresh.
 */
type FirstLoad = Promise<[import("./api/types").Config, import("./api/types").Schedule]>;
const FIRST_LOAD_TTL_MS = 10_000;
let firstLoad: { promise: FirstLoad; at: number } | null = null;

export function prefetchFirstLoad(): void {
  if (firstLoad) return;
  const promise: FirstLoad = Promise.all([getConfig(), getSchedule()]);
  promise.catch(() => {});
  firstLoad = { promise, at: Date.now() };
  // In parallel and on its own: the week never waits for the group.
  if (BACKEND === "supabase" && expectsGroup()) {
    const group = loadSupabase().then((module) => module.getGroup());
    group.catch(() => {});
    firstGroup = { promise: group, at: Date.now() };
  }
}

export function takeFirstLoad(): FirstLoad | null {
  const pending = firstLoad;
  firstLoad = null;
  return pending && Date.now() - pending.at < FIRST_LOAD_TTL_MS ? pending.promise : null;
}

export const putBookings = async (bookings: Booking[]): Promise<{ bookings: Booking[] }> =>
  (await backend()).putBookings(bookings);

export const requestRefresh = async (
  trigger: RefreshTrigger,
): Promise<{ dispatched: boolean }> => (await backend()).requestRefresh(trigger);

export const saveCredentials = async (username: string, password: string): Promise<void> =>
  (await backend()).saveCredentials(username, password);

export const deleteAccount = async (): Promise<void> => (await backend()).deleteAccount();

// Auth only exists under the Supabase backend; `AuthGate` never calls these
// when `BACKEND === "local"` (it skips the gate entirely).
export const getSession = async () => (await loadSupabase()).getSession();
export const hasCredentials = async (): Promise<boolean> =>
  (await loadSupabase()).hasCredentials();
export const signIn = async (email: string, password: string): Promise<void> =>
  (await loadSupabase()).signIn(email, password);
export const signUp = async (email: string, password: string): Promise<void> =>
  (await loadSupabase()).signUp(email, password);
export const signOut = async (): Promise<void> => (await loadSupabase()).signOut();
export const onAuthStateChange = (
  callback: Parameters<SupabaseBackend["onAuthStateChange"]>[0],
): (() => void) => deferredSubscribe((module) => module.onAuthStateChange(callback));

// Friends are accounts too: same rule, never called under `BACKEND === "local"`.
export const getProfile = async () => (await loadSupabase()).getProfile();
export const listFriends = async () => (await loadSupabase()).listFriends();
export const removeFriendship = async (friendshipId: string): Promise<void> =>
  (await loadSupabase()).removeFriendship(friendshipId);
export const respondFriendRequest = async (
  friendshipId: string,
  accept: boolean,
): Promise<void> => (await loadSupabase()).respondFriendRequest(friendshipId, accept);
export const sendFriendRequest = async (code: string) =>
  (await loadSupabase()).sendFriendRequest(code);
export const setAlias = async (alias: string) => (await loadSupabase()).setAlias(alias);
export const setAvatar = async (avatar: string | null) =>
  (await loadSupabase()).setAvatar(avatar);
export const subscribeToFriendships = (
  onChange: () => void,
  onStatus?: (status: string) => void,
): (() => void) => deferredSubscribe((module) => module.subscribeToFriendships(onChange, onStatus));

// Groups: same rule as friends.
export const createGroup = async (name: string) => (await loadSupabase()).createGroup(name);
export const deleteGroup = async () => (await loadSupabase()).deleteGroup();
export const inviteToGroup = async (friendshipId: string) =>
  (await loadSupabase()).inviteToGroup(friendshipId);
export const cancelGroupInvitation = async (invitationId: string) =>
  (await loadSupabase()).cancelGroupInvitation(invitationId);
export const respondGroupInvitation = async (invitationId: string, accept: boolean) =>
  (await loadSupabase()).respondGroupInvitation(invitationId, accept);
export const leaveGroup = async () => (await loadSupabase()).leaveGroup();
export const removeGroupMember = async (memberId: string) =>
  (await loadSupabase()).removeGroupMember(memberId);
export const setGroupBookings = async (bookings: Choice[]) =>
  (await loadSupabase()).setGroupBookings(bookings);
export const setGroupHour = async (groupCode: string, going: boolean) =>
  (await loadSupabase()).setGroupHour(groupCode, going);
export const dismissGroupNotice = async () => (await loadSupabase()).dismissGroupNotice();
export const subscribeToGroupSignals = (
  onChange: () => void,
  onStatus?: (status: string) => void,
): (() => void) => deferredSubscribe((module) => module.subscribeToGroupSignals(onChange, onStatus));

type GroupRead = Promise<import("./api/types").GroupPayload | null>;
let firstGroup: { promise: GroupRead; at: number } | null = null;

/** Reads the user's group. The read started at boot (`prefetchFirstLoad`), if
 * there was one, is used once, like the first load's. */
export async function getGroup(): GroupRead {
  const pending = firstGroup;
  firstGroup = null;
  const read = async () => (await loadSupabase()).getGroup();
  return pending && Date.now() - pending.at < FIRST_LOAD_TTL_MS ? pending.promise.catch(read) : read();
}

// Signed-in refresh state (`useRefreshStatus`): same lazy rule. The
// subscription needs the user id, which only exists once a session lands.
export const getLatestRefreshRequest = async () =>
  (await loadSupabase()).getLatestRefreshRequest();
export const subscribeToRefreshRequests = (
  userId: string,
  onChange: Parameters<SupabaseBackend["subscribeToRefreshRequests"]>[1],
): (() => void) => deferredSubscribe((module) => module.subscribeToRefreshRequests(userId, onChange));
