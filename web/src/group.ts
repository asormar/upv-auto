// The group's hours next to one's own. Pure: no I/O, no framework.
//
// `booking_queue` holds the user's OWN hours and nothing else. The group's are
// merged here, for the screen, with the same rules as the database
// (`effective_hours()` in 0012_groups.sql), so a change shows at once instead
// of after a round trip. The result is for display and counting: it must never
// be saved as the queue, or an hour would stay booked after leaving the group.

import type { Booking, Choice, Group, GroupHour, GroupMember, GroupPayload, NotGoingReason } from "./api/types";

export interface Hour extends Choice {
  /** A group hour the user goes to. */
  from_group: boolean;
  /** It is (also) in the user's own list. */
  own: boolean;
  /** Its plan B is the group's: only the leader changes it. */
  group_plan: boolean;
}

/** What the group screens read: the server's payload plus what this user said no to. */
export interface GroupState {
  group: Group | null;
  invitations: GroupPayload["invitations"];
  notice: GroupPayload["notice"];
  /** The user's own hours as the server had them when it answered. */
  ownCodes: string[];
  /** How many group hours were in the user's list when it answered. */
  entered: number;
  /** Codes the user said no to: group hours, and group plans B the server dropped. */
  optedOut: string[];
  /** Why this user cannot book at all, if so. */
  cannotBook: boolean;
}

export function me(group: Group): GroupMember | undefined {
  return group.members.find((member) => member.is_me);
}

export function readGroup(payload: GroupPayload): GroupState {
  const { group, my_hours: mine } = payload;
  const myId = group && me(group)?.id;
  const reasons = (group?.hours ?? []).map(
    (hour) => [hour, hour.not_going.find((row) => row.member_id === myId)?.reason] as const,
  );
  const optedOut = reasons.filter(([, reason]) => reason === "opted_out").map(([hour]) => hour.group_code);
  // Saying no outlives the group's hour, so it may hold a code that is now
  // only a plan B: the server leaves it out of `my_hours`.
  const codes = new Set(mine.map((hour) => hour.group_code));
  for (const hour of mine) {
    if (!hour.from_group) continue;
    const plans = group?.hours.find((row) => row.group_code === hour.group_code)?.alternatives ?? [];
    optedOut.push(...plans.filter((code) => !codes.has(code) && !hour.alternatives.includes(code)));
  }
  return {
    group,
    invitations: payload.invitations,
    notice: payload.notice,
    ownCodes: mine.filter((hour) => hour.own).map((hour) => hour.group_code),
    entered: mine.filter((hour) => hour.from_group).length,
    optedOut,
    cannotBook: reasons.some(
      ([, reason]) => reason === "no_credentials" || reason === "credentials_rejected",
    ),
  };
}

/**
 * The hours Saturday tries, and the group's that do not fit. Group hours go
 * first, in the group's order; one in both lists counts once; own hours are
 * never dropped.
 */
export function effectiveHours(
  own: Booking[],
  state: GroupState | null,
  max: number,
): { hours: Hour[]; noRoom: string[] } {
  const ownHours = own.map((booking) => ({ ...booking, from_group: false, own: true, group_plan: false }));
  if (!state?.group) return { hours: ownHours, noRoom: [] };

  let room = max - own.length;
  const entered: Hour[] = [];
  const noRoom: string[] = [];
  for (const { group_code, alternatives } of state.group.hours) {
    if (state.optedOut.includes(group_code)) continue;
    const mine = own.find((booking) => booking.group_code === group_code);
    if (!mine && room <= 0) {
      noRoom.push(group_code);
      continue;
    }
    if (!mine) room -= 1;
    const plans = alternatives.filter((code) => !state.optedOut.includes(code));
    entered.push({
      group_code,
      alternatives: plans.length > 0 ? plans : (mine?.alternatives ?? []),
      from_group: true,
      own: mine !== undefined,
      group_plan: plans.length > 0,
    });
  }
  if (entered.length === 0) return { hours: ownHours, noRoom };

  const fromGroup = new Set(entered.map((hour) => hour.group_code));
  const hours = [...entered, ...ownHours.filter((hour) => !fromGroup.has(hour.group_code))];
  const codes = new Set(hours.map((hour) => hour.group_code));
  return {
    hours: hours.map((hour) => ({
      ...hour,
      alternatives: hour.alternatives.filter((code) => !codes.has(code)),
    })),
    noRoom,
  };
}

/** The group's own list, as `set_group_bookings` takes it. */
export function groupBookings(group: Group): Choice[] {
  return group.hours.map(({ group_code, alternatives }) => ({ group_code, alternatives }));
}

/** The state with another list of group hours; who goes to a new one is not known yet. */
export function withGroupBookings(state: GroupState, bookings: Choice[]): GroupState {
  if (!state.group) return state;
  const before = new Map(state.group.hours.map((hour) => [hour.group_code, hour]));
  const hours = bookings.map(
    (booking): GroupHour => ({
      ...(before.get(booking.group_code) ?? { going: [], not_going: [] }),
      ...booking,
    }),
  );
  return { ...state, group: { ...state.group, hours } };
}

export function withOptOut(state: GroupState, code: string, out: boolean): GroupState {
  const rest = state.optedOut.filter((other) => other !== code);
  return { ...state, optedOut: out ? [...rest, code] : rest };
}

/** Who goes to a group hour and who does not, in member order. The user's own
 * answer comes from this screen, so it follows a change that is still saving. */
export function attendance(state: GroupState, hour: GroupHour, noRoom: string[]) {
  const members = state.group?.members ?? [];
  const mine: NotGoingReason | null = state.optedOut.includes(hour.group_code)
    ? "opted_out"
    : state.cannotBook
      ? "cannot_book"
      : noRoom.includes(hour.group_code)
        ? "full"
        : null;
  const going = members.filter((m) => (m.is_me ? mine === null : hour.going.includes(m.id)));
  const others = members.flatMap((member) => {
    const row = member.is_me ? undefined : hour.not_going.find((r) => r.member_id === member.id);
    return row ? [{ member, reason: row.reason }] : [];
  });
  return {
    /** False for an hour just added: the server has not said who goes yet. */
    known: hour.going.length + hour.not_going.length > 0,
    mine,
    going,
    others,
  };
}

/** «a, b y c», with «e» before an i sound. */
export function joinNames(names: string[]): string {
  if (names.length < 2) return names.join("");
  const last = names[names.length - 1];
  const and = /^h?i/i.test(last.normalize("NFD")) ? "e" : "y";
  return `${names.slice(0, -1).join(", ")} ${and} ${last}`;
}

/** The user first, as «tú». */
export function nameMembers(members: GroupMember[]): string {
  return joinNames([
    ...members.filter((member) => member.is_me).map(() => "tú"),
    ...members.filter((member) => !member.is_me).map((member) => member.alias),
  ]);
}
