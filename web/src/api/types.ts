// Shared types for both backends (`local.ts`, `supabase.ts`) and the
// `api.ts` facade that picks between them via `VITE_BACKEND`.

export type SlotState = "BOOKABLE" | "FULL" | "ENROLLED" | "UNAVAILABLE";

export interface Slot {
  code: string;
  time: string;
  state: SlotState;
  free_places: number | null;
  queued: boolean;
  priority: number | null;
  is_alternative: boolean;
}

export interface Day {
  name: string;
  slots: Slot[];
  /** Holiday of the booked week: nothing can be added to it. */
  closed?: boolean;
  /** The UPV hid the day, so its slots are the usual ones, not the table's. */
  typical?: boolean;
  /** Why the day cannot be booked (closed, or no groups yet), behind its «i». */
  notice?: string;
}

export interface Limits {
  max_sessions: number;
  max_per_activity: number;
  /** Places next Saturday's run would secure. */
  queued: number;
  /** Groups the UPV table already shows as enrolled: the current week. */
  enrolled_this_week: number;
}

export interface Schedule {
  demo: boolean;
  fetched_at: string;
  activity: { name: string; campus: string; tipoact: string; codacti: string };
  limits: Limits;
  days: Day[];
}

/** An hour and its plan B, whoever chose it. */
export interface Choice {
  group_code: string;
  alternatives: string[];
}

/** An entry of `booking_queue`: an hour the user chose. `from_group` is there
 * so a list merged with the group's hours (`Hour`) does not type-check as a
 * queue: saving one would keep an hour booked after leaving the group. */
export interface Booking extends Choice {
  from_group?: never;
}

export interface Config {
  activity: { name: string; campus: string; tipoact: string; codacti: string };
  window: { weekday: string; opens_at: string; closes_at: string; retry_interval_seconds: number };
  timezone: string;
  limits: { max_sessions: number; max_per_activity: number };
  bookings: Booking[];
  email_notifications: boolean;
  demo: boolean;
}

/** What triggered a schedule refresh; mirrors `refresh_requests.trigger` (design.md). */
/** "credentials" is the re-check right after saving new UPV credentials:
 * exempt from the manual 5-minute limit, since it is the only way a user can
 * fix a rejected login. */
export type RefreshTrigger = "signin" | "manual" | "credentials";

/**
 * One parsed UPV activity-table cell, as cached in `schedules.groups`
 * (raw, keyed by group code, no `booking_path` — see design.md's Schema
 * section). Mirrors `upv_auto.domain.models.GroupAvailability` minus the
 * `booking_path` field the client never needs.
 */
export interface RawGroup {
  code: string;
  state: SlotState;
  free_places: number | null;
  day: string | null;
  time: string | null;
}

export type RawGroups = Record<string, RawGroup>;

/** The signed-in user's own profile: what a friend types to add them. */
export interface Profile {
  friend_code: string;
  alias: string;
  /** Small data URL of the photo, null while there is none. */
  avatar: string | null;
}

/** `friend` is accepted; `incoming` awaits this user's answer; `outgoing` awaits theirs. */
export type FriendRelation = "friend" | "incoming" | "outgoing";

export interface Friend {
  /** The friendship row: what accepting, declining or removing refers to. */
  id: string;
  alias: string;
  relation: FriendRelation;
  /** Preferred group codes of the friend's queue; empty unless `friend`. */
  group_codes: string[];
  /** The friend's photo; null for none, and always null unless `friend`. */
  avatar: string | null;
}

/** Why a member does not go to a group hour. `cannot_book` is all a leader is
 * told about somebody else's credentials; null is all a member is told. */
export type NotGoingReason =
  | "opted_out"
  | "full"
  | "cannot_book"
  | "no_credentials"
  | "credentials_rejected";

export interface GroupMember {
  id: string;
  alias: string;
  avatar: string | null;
  is_me: boolean;
  is_leader: boolean;
}

export interface GroupHour extends Choice {
  /** Member ids. */
  going: string[];
  not_going: { member_id: string; reason: NotGoingReason | null }[];
}

export interface Group {
  id: string;
  name: string;
  is_leader: boolean;
  leader_alias: string;
  max_hours: number;
  members: GroupMember[];
  hours: GroupHour[];
  /** Invitations sent and not answered, and the friends to invite: leader only. */
  invitations: { id: string; alias: string; avatar: string | null }[] | null;
  friends:
    | {
        friendship_id: string;
        alias: string;
        avatar: string | null;
        status: "can_invite" | "invited" | "member" | "in_other_group";
      }[]
    | null;
}

export interface GroupInvitation {
  id: string;
  group_name: string;
  leader_alias: string;
  member_count: number;
  hours: Choice[];
}

/** What will be booked on Saturday: the group's hours first, then the rest of one's own. */
export interface EffectiveHour extends Choice {
  from_group: boolean;
  own: boolean;
}

/** `get_group()`, as 0012_groups.sql returns it. */
export interface GroupPayload {
  group: Group | null;
  invitations: GroupInvitation[];
  /** The group this user was taken out of without asking for it. */
  notice: { group_name: string } | null;
  my_hours: EffectiveHour[];
  my_no_room: string[];
}

/** Every backend (`local.ts`, `supabase.ts`) implements this shape; `api.ts` dispatches to it. */
export interface Backend {
  getConfig(): Promise<Config>;
  getSchedule(refresh?: boolean): Promise<Schedule>;
  putBookings(bookings: Booking[]): Promise<{ bookings: Booking[] }>;
  /** Resolves to whether a refresh run was actually dispatched: a sign-in
   * inside the throttle window is accepted but dispatches nothing, and the
   * loading state must not linger for a run that will never happen. */
  requestRefresh(trigger: RefreshTrigger): Promise<{ dispatched: boolean }>;
  saveCredentials(username: string, password: string): Promise<void>;
  deleteAccount(): Promise<void>;
}
