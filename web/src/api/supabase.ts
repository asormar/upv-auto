// Supabase backend: the multi-user path (default `VITE_BACKEND`). Auth,
// sealed-credential upload, queue CRUD and the cached schedule all go
// through Supabase, under the RLS policies in
// `supabase/migrations/0001_multi_user.sql`.

import { createClient, type SupabaseClient, type Session } from "@supabase/supabase-js";
import {
  ACCOUNT_DELETE_FAILED_MESSAGE,
  ALIAS_SAVE_FAILED_MESSAGE,
  AVATAR_REMOVE_FAILED_MESSAGE,
  AVATAR_SAVE_FAILED_MESSAGE,
  CONFIG_LOAD_FAILED_MESSAGE,
  CREDENTIALS_LOAD_FAILED_MESSAGE,
  CREDENTIALS_SAVE_FAILED_MESSAGE,
  GROUP_NAME_MESSAGE,
  GROUP_SAVE_FAILED_MESSAGE,
  OPERATION_FAILED_MESSAGE,
  PROFILE_LOAD_FAILED_MESSAGE,
  QUEUE_SAVE_FAILED_MESSAGE,
  REFRESH_CLAIM_FAILED_MESSAGE,
  REFRESH_CREDENTIALS_REJECTED_MESSAGE,
  REFRESH_DISPATCH_FAILED_MESSAGE,
  REFRESH_FAILED_MESSAGE,
  REFRESH_INVALID_TRIGGER_MESSAGE,
  REFRESH_RATE_LIMITED_MESSAGE,
  REFRESH_UNAVAILABLE_MESSAGE,
  SCHEDULE_LOAD_FAILED_MESSAGE,
  SESSION_EXPIRED_MESSAGE,
  failWith,
} from "./mensajes";
import { buildDays, countEnrolledNow } from "../scheduleView";
import type {
  Backend,
  Booking,
  Choice,
  Config,
  Friend,
  FriendRelation,
  GroupPayload,
  Profile,
  RawGroups,
  RefreshTrigger,
  Schedule,
} from "./types";

// `createClient` validates its URL/key eagerly (throws if either is empty),
// so the client is built lazily on first use rather than at module load.
// This file is still statically imported by the `api.ts` facade even under
// `VITE_BACKEND=local` (the facade re-exports its auth helpers), and local
// mode never configures `VITE_SUPABASE_URL`/`VITE_SUPABASE_ANON_KEY` — only
// a call into one of this module's functions should ever require them.
let client: SupabaseClient | null = null;

function supabase(): SupabaseClient {
  if (client) return client;
  const supabaseUrl = import.meta.env.VITE_SUPABASE_URL;
  const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY;
  if (!supabaseUrl || !supabaseAnonKey) {
    throw new Error(
      "Faltan las variables VITE_SUPABASE_URL / VITE_SUPABASE_ANON_KEY. " +
        "Configúralas en web/.env (ver web/.env.example) o usa VITE_BACKEND=local.",
    );
  }
  client = createClient(supabaseUrl, supabaseAnonKey);
  return client;
}

// ---------- auth ----------

function translateAuthError(message: string): string {
  const known: Record<string, string> = {
    "Invalid login credentials": "Correo o contraseña incorrectos.",
    // Only reachable while "Confirm email" is on in Supabase; the account
    // exists but cannot sign in, which otherwise reads as a wrong password.
    "Email not confirmed": "Tu cuenta aún no está confirmada. Avisa a quien administra la web.",
    "User already registered": "Ya existe una cuenta con ese correo.",
    "Password should be at least 6 characters": "La contraseña debe tener al menos 6 caracteres.",
    "Unable to validate email address: invalid format": "El correo no tiene un formato válido.",
  };
  const translated = known[message];
  if (translated) return translated;
  // Unknown Supabase auth wording (incl. transport failures such as
  // "Failed to fetch"): log the original, never show it (D6).
  console.error(message);
  return OPERATION_FAILED_MESSAGE;
}

export async function signUp(email: string, password: string): Promise<void> {
  const { error } = await supabase().auth.signUp({ email, password });
  if (error) throw new Error(translateAuthError(error.message));
}

export async function signIn(email: string, password: string): Promise<void> {
  const { error } = await supabase().auth.signInWithPassword({ email, password });
  if (error) throw new Error(translateAuthError(error.message));
}

export async function signOut(): Promise<void> {
  await supabase().auth.signOut();
}

export async function getSession(): Promise<Session | null> {
  const { data } = await supabase().auth.getSession();
  return data.session;
}

/** Returns an unsubscribe function, mirroring `onAuthStateChange`'s own shape. */
export function onAuthStateChange(callback: (session: Session | null) => void): () => void {
  const {
    data: { subscription },
  } = supabase().auth.onAuthStateChange((_event, session) => callback(session));
  return () => subscription.unsubscribe();
}

export async function hasCredentials(): Promise<boolean> {
  const { data, error } = await supabase()
    .from("upv_credentials")
    .select("user_id")
    .maybeSingle();
  if (error) failWith(CREDENTIALS_LOAD_FAILED_MESSAGE, error);
  return data !== null;
}

// ---------- credential custody, refresh, account ----------

/** The signed-in user's id from the *local* session (`getSession()` reads
 * storage and makes no request; only an expired access token triggers a
 * refresh, which the following PostgREST call would need anyway).
 * `auth.getUser()` instead round-trips to `GET /auth/v1/user` just to hand
 * back an id we already know. Skipping it is safe: RLS is the security
 * boundary, not this lookup — every policy in `supabase/migrations/`
 * (`0001_multi_user.sql`, `0004_friends.sql`) is `user_id = auth.uid()`
 * checked server-side against the JWT, so a forged `user_id` in a write is
 * rejected there no matter what the client sends. */
async function currentUserId(): Promise<string> {
  const {
    data: { session },
  } = await supabase().auth.getSession();
  if (!session) throw new Error(SESSION_EXPIRED_MESSAGE);
  return session.user.id;
}

export async function saveCredentials(username: string, password: string): Promise<void> {
  const { sealCredentials } = await import("../seal");
  const { sealed, key_id } = await sealCredentials(username, password);

  const userId = await currentUserId();

  const { error } = await supabase()
    .from("upv_credentials")
    .upsert({ user_id: userId, sealed, key_id });
  if (error) failWith(CREDENTIALS_SAVE_FAILED_MESSAGE, error);
}

export async function deleteAccount(): Promise<void> {
  const { error } = await supabase().functions.invoke("delete-account", { method: "POST" });
  if (error) failWith(ACCOUNT_DELETE_FAILED_MESSAGE, error);
  await supabase().auth.signOut();
}

// Spanish copy for the `refresh` Edge Function's known `{ error: "<code>" }`
// bodies (schedule-refresh spec: rate limit / throttle messages must reach
// the user in Spanish). `readErrorCode` reads that body from the SDK's
// error context; unrecognized codes fall back to a generic message.
const KNOWN_REFRESH_ERRORS: Record<string, string> = {
  rate_limited: REFRESH_RATE_LIMITED_MESSAGE,
  unauthorized: SESSION_EXPIRED_MESSAGE,
  dispatch_failed: REFRESH_DISPATCH_FAILED_MESSAGE,
  dispatch_not_configured: REFRESH_UNAVAILABLE_MESSAGE,
  // claim_failed (server could not claim the request) and invalid_trigger
  // (the request itself was not understood) used to share one sentence;
  // they are different situations, so they now say different things.
  claim_failed: REFRESH_CLAIM_FAILED_MESSAGE,
  invalid_trigger: REFRESH_INVALID_TRIGGER_MESSAGE,
  // claim_refresh raises this (Edge Function 409) when the stored UPV
  // password was already rejected by the CAS: no new login is attempted
  // until the user saves new credentials.
  credentials_rejected: REFRESH_CREDENTIALS_REJECTED_MESSAGE,
};

async function readErrorCode(error: unknown): Promise<string | null> {
  const context = (error as { context?: { json?: () => Promise<unknown> } } | null)?.context;
  if (!context?.json) return null;
  try {
    const body = (await context.json()) as { error?: unknown };
    return typeof body.error === "string" ? body.error : null;
  } catch {
    return null;
  }
}

export async function requestRefresh(trigger: RefreshTrigger): Promise<{ dispatched: boolean }> {
  const { data, error } = await supabase().functions.invoke("refresh", { body: { trigger } });
  if (error) {
    const code = await readErrorCode(error);
    const message = (code && KNOWN_REFRESH_ERRORS[code]) ?? REFRESH_FAILED_MESSAGE;
    // Unrecognized code / transport failure: log the original SDK error,
    // show only the Spanish sentence (D6, text 21 "refresco desconocido").
    failWith(message, error);
  }
  // A throttled sign-in answers 200 with `dispatched: false`; anything else
  // that reached here did dispatch a run.
  return { dispatched: (data as { dispatched?: boolean } | null)?.dispatched !== false };
}

/** One row of `refresh_requests`, as delivered by Realtime (schedule-refresh
 * spec). Mirrors the table in `supabase/migrations/0001_multi_user.sql`. */
export interface RefreshRequestRow {
  id: string;
  status: "pending" | "done" | "failed";
  error_code: string | null;
  trigger: RefreshTrigger;
}

/**
 * Realtime feed for the signed-in user's own `refresh_requests` rows
 * (schedule-refresh spec's "Visible Loading State During Pending Refresh").
 * RLS already scopes every row to `auth.uid()` server-side; the `user_id`
 * filter here only narrows which changes wake this callback. Returns an
 * unsubscribe function, mirroring `onAuthStateChange`'s own shape. The topic
 * gets a unique suffix because `removeChannel` is async and `channel()` hands
 * back the existing channel for a repeated topic: a quick resubscribe would
 * otherwise reuse the one being torn down and end up with a dead subscription.
 */
export function subscribeToRefreshRequests(
  userId: string,
  onChange: (row: RefreshRequestRow) => void,
): () => void {
  const channel = supabase()
    .channel(`refresh_requests:${userId}:${crypto.randomUUID()}`)
    .on(
      "postgres_changes",
      { event: "*", schema: "public", table: "refresh_requests", filter: `user_id=eq.${userId}` },
      (payload) => onChange(payload.new as RefreshRequestRow),
    )
    .subscribe();

  return () => {
    void supabase().removeChannel(channel);
  };
}

/** The current user's most recent `refresh_requests` row, if any — used to
 * seed `useRefreshStatus`'s state for a refresh that was already pending
 * before the page loaded (Realtime only reports *changes* from the moment
 * of subscription). */
export async function getLatestRefreshRequest(): Promise<RefreshRequestRow | null> {
  const { data, error } = await supabase()
    .from("refresh_requests")
    .select("id, status, error_code, trigger")
    .order("created_at", { ascending: false })
    .limit(1)
    .maybeSingle<RefreshRequestRow>();
  if (error) failWith(REFRESH_FAILED_MESSAGE, error);
  return data;
}

// ---------- queue + schedule ----------

interface AppSettingsRow {
  settings: Partial<
    Pick<Config, "activity" | "window" | "timezone" | "limits" | "email_notifications">
  >;
}

const DEFAULT_ACTIVITY: Config["activity"] = { name: "", campus: "", tipoact: "", codacti: "" };
const DEFAULT_WINDOW: Config["window"] = {
  weekday: "saturday",
  opens_at: "10:01",
  closes_at: "10:04",
  retry_interval_seconds: 5,
};
const DEFAULT_LIMITS: Config["limits"] = { max_sessions: 10, max_per_activity: 6 };

/** In-flight `getConfig()` read, shared by concurrent callers. `App.tsx`'s
 * load asks for the config and the schedule together, and the schedule
 * needs the same config internally — without this, `app_settings` and
 * `booking_queue` were each fetched twice per load. The promise clears as
 * soon as it settles, so a later, non-concurrent read (e.g. after a save)
 * still goes to the server. */
let configInFlight: Promise<Config> | null = null;

export function getConfig(): Promise<Config> {
  if (!configInFlight) {
    configInFlight = fetchConfig().finally(() => {
      configInFlight = null;
    });
  }
  return configInFlight;
}

/** An entry may have been saved without its `alternatives`. */
function normaliseQueue(bookings: Booking[] | undefined): Booking[] {
  return (bookings ?? []).map((booking) => ({ ...booking, alternatives: booking.alternatives ?? [] }));
}

async function fetchConfig(): Promise<Config> {
  const [{ data: settingsRow, error: settingsError }, { data: queueRow, error: queueError }] =
    await Promise.all([
      supabase().from("app_settings").select("settings").eq("id", 1).maybeSingle<AppSettingsRow>(),
      supabase().from("booking_queue").select("bookings").maybeSingle<{ bookings: Booking[] }>(),
    ]);
  if (settingsError) failWith(CONFIG_LOAD_FAILED_MESSAGE, settingsError);
  if (queueError) failWith(CONFIG_LOAD_FAILED_MESSAGE, queueError);

  const settings = settingsRow?.settings ?? {};
  return {
    activity: settings.activity ?? DEFAULT_ACTIVITY,
    window: settings.window ?? DEFAULT_WINDOW,
    timezone: settings.timezone ?? "Europe/Madrid",
    limits: settings.limits ?? DEFAULT_LIMITS,
    bookings: normaliseQueue(queueRow?.bookings),
    email_notifications: settings.email_notifications ?? true,
    demo: false,
  };
}

/** Maps `validate_queue()`'s Postgres exceptions (0001_multi_user.sql) to the
 * same Spanish copy the local FastAPI backend already uses for equivalent
 * checks (see `adapters/web/api.py`'s `write_bookings`). */
function translateQueueError(message: string, maxPerActivity: number): string {
  if (message.includes("exceeds the UPV limit")) {
    return `La UPV permite ${maxPerActivity} sesiones de esta actividad a la vez.`;
  }
  if (message.includes("Duplicate preferred group_code")) {
    return "Hay una hora repetida en tu lista.";
  }
  if (message.includes("Invalid group_code") || message.includes("Invalid alternative")) {
    return "Uno de los códigos de grupo no es válido.";
  }
  // Unknown queue failure (text 20): log the Postgres wording, show only
  // the fixed Spanish sentence.
  console.error(message);
  return QUEUE_SAVE_FAILED_MESSAGE;
}

export async function putBookings(bookings: Booking[]): Promise<{ bookings: Booking[] }> {
  const userId = await currentUserId();

  // `.select("bookings")` asks PostgREST to return the upserted row
  // (`return=representation`), so the caller can adopt the saved queue
  // straight from this response instead of reloading config + schedule.
  const { data, error } = await supabase()
    .from("booking_queue")
    .upsert({ user_id: userId, bookings })
    .select("bookings")
    .single<{ bookings: Booking[] }>();

  if (error) {
    const { limits } = await getConfig();
    throw new Error(translateQueueError(error.message, limits.max_per_activity));
  }
  return { bookings: normaliseQueue(data.bookings) };
}

export async function getSchedule(_refresh = false): Promise<Schedule> {
  // `_refresh` is part of the shared `Backend` interface (the local
  // FastAPI backend fetches synchronously with `?refresh=true`), but this
  // backend's refresh is Realtime-driven and 1-2 min long: triggering and
  // awaiting it belongs to `useRefreshStatus.ts` (schedule-refresh spec),
  // not to a schedule read. This always returns the current cached row.
  const [{ data: scheduleRow, error: scheduleError }, config] = await Promise.all([
    supabase()
      .from("schedules")
      .select("groups, fetched_at")
      .maybeSingle<{ groups: RawGroups; fetched_at: string | null }>(),
    getConfig(),
  ]);
  if (scheduleError) failWith(SCHEDULE_LOAD_FAILED_MESSAGE, scheduleError);

  const groups = scheduleRow?.groups ?? {};
  return {
    demo: false,
    fetched_at: scheduleRow?.fetched_at ?? "",
    activity: config.activity,
    limits: {
      ...config.limits,
      queued: config.bookings.length,
      enrolled_this_week: countEnrolledNow(groups),
    },
    days: buildDays(groups, config.bookings),
  };
}

// ---------- friends ----------
//
// Supabase only: the local FastAPI backend has no accounts, so `api.ts`
// re-exports these directly instead of routing them through `Backend`.
// Everything goes through `0004_friends.sql`: a friend's queue is only
// readable through `list_friends()`, which returns preferred codes alone.

const FRIEND_ERRORS: Record<string, string> = {
  friend_code_not_found: "No existe ningún usuario con ese código.",
  cannot_friend_self: "Ese es tu propio código.",
  already_friends: "Ya sois amigos.",
  request_already_sent: "Ya le enviaste una solicitud. Falta que la acepte.",
  friend_rate_limited: "Has enviado demasiadas solicitudes seguidas. Inténtalo de nuevo dentro de un rato.",
  request_cooldown: "No puedes volver a enviar esta solicitud todavía. Inténtalo de nuevo más tarde.",
  request_not_found: "Esa solicitud ya no existe.",
  not_signed_in: SESSION_EXPIRED_MESSAGE,
};

function translateFriendError(message: string): string {
  const code = Object.keys(FRIEND_ERRORS).find((known) => message.includes(known));
  if (code) return FRIEND_ERRORS[code];
  // Unknown friends failure: log the original, show the generic Spanish
  // sentence (same fallback as auth, defined once in mensajes.ts).
  console.error(message);
  return OPERATION_FAILED_MESSAGE;
}

export async function getProfile(): Promise<Profile> {
  const { data, error } = await supabase()
    .from("profiles")
    .select("friend_code, alias, avatar")
    .single<Profile>();
  if (error) failWith(PROFILE_LOAD_FAILED_MESSAGE, error);
  return data;
}

async function updateOwnProfile(patch: { alias: string } | { avatar: string | null }): Promise<Profile> {
  const userId = await currentUserId();

  const { data, error } = await supabase()
    .from("profiles")
    .update(patch)
    .eq("user_id", userId)
    .select("friend_code, alias, avatar")
    .single<Profile>();
  if (error) {
    // The column's check (0005_profile_avatar.sql) is the last line of
    // defence; the browser already shrinks the photo well below it. This
    // specific Spanish sentence is kept: it names the actual problem.
    if (error.message.includes("profiles_avatar_check")) {
      failWith("No se pudo guardar la foto: es demasiado grande o no es una imagen válida.", error);
    }
    // Any other profile-write failure: say which field (photo vs alias, or
    // removing the photo) and log the original, never show it (D6).
    if ("alias" in patch) failWith(ALIAS_SAVE_FAILED_MESSAGE, error);
    failWith(patch.avatar === null ? AVATAR_REMOVE_FAILED_MESSAGE : AVATAR_SAVE_FAILED_MESSAGE, error);
  }
  return data;
}

export async function setAlias(alias: string): Promise<Profile> {
  const trimmed = alias.trim();
  if (trimmed.length < 1 || trimmed.length > 24) {
    throw new Error("El alias debe tener entre 1 y 24 caracteres.");
  }
  return updateOwnProfile({ alias: trimmed });
}

/** A data URL of the already-shrunk photo, or null to go back to the initial. */
export async function setAvatar(avatar: string | null): Promise<Profile> {
  return updateOwnProfile({ avatar });
}

export async function listFriends(): Promise<Friend[]> {
  const { data, error } = await supabase().rpc("list_friends");
  if (error) throw new Error(translateFriendError(error.message));
  return (
    (data as
      | {
          friendship_id: string;
          friend_alias: string;
          relation: FriendRelation;
          group_codes: string[];
          friend_avatar: string | null;
        }[]
      | null) ?? []
  ).map((row) => ({
    id: row.friendship_id,
    alias: row.friend_alias,
    relation: row.relation,
    group_codes: row.group_codes,
    avatar: row.friend_avatar,
  }));
}

/**
 * Tells the caller whenever one of the user's friendships is created, accepted
 * or removed. RLS limits what Realtime delivers to the user's own rows, so no
 * filter is needed; the payload is ignored on purpose (a delete carries only
 * the id) and the caller re-reads the list. `onStatus` reports the channel
 * state so the caller can read again after a reconnect, which is when events
 * may have been missed. Returns an unsubscribe function.
 */
export function subscribeToFriendships(
  onChange: () => void,
  onStatus?: (status: string) => void,
): () => void {
  const channel = supabase()
    .channel(`friendships:${crypto.randomUUID()}`)
    .on("postgres_changes", { event: "*", schema: "public", table: "friendships" }, () => onChange())
    .subscribe((status) => onStatus?.(status));

  return () => {
    void supabase().removeChannel(channel);
  };
}

/** Resolves to `accepted` when the other side had already asked for this user. */
export async function sendFriendRequest(code: string): Promise<"requested" | "accepted"> {
  const { data, error } = await supabase().rpc("send_friend_request", { p_code: code });
  if (error) throw new Error(translateFriendError(error.message));
  return data as "requested" | "accepted";
}

export async function respondFriendRequest(friendshipId: string, accept: boolean): Promise<void> {
  const { error } = await supabase().rpc("respond_friend_request", {
    p_friendship_id: friendshipId,
    p_accept: accept,
  });
  if (error) throw new Error(translateFriendError(error.message));
}

/** Unfriends, or withdraws a request this user sent: either side may delete the row. */
export async function removeFriendship(friendshipId: string): Promise<void> {
  const { error } = await supabase().from("friendships").delete().eq("id", friendshipId);
  if (error) throw new Error(translateFriendError(error.message));
}

// ---------- groups ----------
//
// Supabase only, like friends. Everything goes through `0012_groups.sql`: the
// tables are closed, errors are stable codes, and the group's hours are never
// part of `booking_queue`.

/** A group operation the server refused. `code` is its stable code, for the
 * few cases where the screen can say something more precise than `message`. */
export class GroupError extends Error {
  constructor(
    message: string,
    readonly code: string | null,
  ) {
    super(message);
  }
}

/** The codes with a sentence of their own; the rest share the generic one. */
const GROUP_ERRORS: Record<string, string> = {
  not_signed_in: SESSION_EXPIRED_MESSAGE,
  invalid_group_name: GROUP_NAME_MESSAGE,
  too_many_bookings: "El grupo ya tiene 6 horas, el máximo de la UPV. Quita una para elegir otra.",
  invite_cooldown: "Rechazó tu invitación hace poco. Espera 24 horas para volver a invitar.",
  group_full: "El grupo ya tiene 10 personas, contando las invitaciones pendientes.",
  invite_rate_limited:
    "Has enviado demasiadas invitaciones seguidas. Inténtalo de nuevo dentro de un rato.",
  invitation_not_found: "Esa invitación ya no existe.",
};

async function groupRpc(
  name: string,
  args?: Record<string, unknown>,
  fallback = GROUP_SAVE_FAILED_MESSAGE,
): Promise<void> {
  const { error } = await supabase().rpc(name, args);
  if (!error) return;
  console.error(error);
  const code = /^[a-z]+(_[a-z]+)+$/.test(error.message) ? error.message : null;
  throw new GroupError((code && GROUP_ERRORS[code]) ?? fallback, code);
}

/** Everything the web draws about groups; null when the database has no
 * groups yet (the migration is not applied), which is not an error. */
export async function getGroup(): Promise<GroupPayload | null> {
  const { data, error } = await supabase().rpc("get_group");
  if (!error) return data as GroupPayload;
  if (error.code === "PGRST202") return null;
  throw error;
}

export const createGroup = (name: string) => groupRpc("create_group", { p_name: name });
export const deleteGroup = () => groupRpc("delete_group");
export const inviteToGroup = (friendshipId: string) =>
  groupRpc("invite_to_group", { p_friendship_id: friendshipId });
export const cancelGroupInvitation = (invitationId: string) =>
  groupRpc("cancel_group_invitation", { p_invitation_id: invitationId });
export const respondGroupInvitation = (invitationId: string, accept: boolean) =>
  groupRpc("respond_group_invitation", { p_invitation_id: invitationId, p_accept: accept });
export const leaveGroup = () => groupRpc("leave_group");
export const removeGroupMember = (memberId: string) =>
  groupRpc("remove_group_member", { p_member_id: memberId });
export const setGroupBookings = (bookings: Choice[]) =>
  groupRpc("set_group_bookings", { p_bookings: bookings });
// Going or not is the user's own list to them, so it fails with those words.
export const setGroupHour = (groupCode: string, going: boolean) =>
  groupRpc("set_group_hour", { p_group_code: groupCode, p_going: going }, QUEUE_SAVE_FAILED_MESSAGE);
export const dismissGroupNotice = () => groupRpc("dismiss_group_notice");

/**
 * Tells the caller whenever something it would see in `getGroup()` changed.
 * One row per user, scoped by RLS; the payload is ignored and the caller
 * re-reads. Same shape as `subscribeToFriendships`.
 */
export function subscribeToGroupSignals(
  onChange: () => void,
  onStatus?: (status: string) => void,
): () => void {
  const table = { schema: "public", table: "group_signals" };
  const channel = supabase()
    .channel(`group_signals:${crypto.randomUUID()}`)
    .on("postgres_changes", { event: "INSERT", ...table }, () => onChange())
    .on("postgres_changes", { event: "UPDATE", ...table }, () => onChange())
    .subscribe((status) => onStatus?.(status));

  return () => {
    void supabase().removeChannel(channel);
  };
}

// Structural check only: keeps this module's exports in sync with `Backend`.
const _backend: Backend = {
  getConfig,
  getSchedule,
  putBookings,
  requestRefresh,
  saveCredentials,
  deleteAccount,
};
void _backend;
