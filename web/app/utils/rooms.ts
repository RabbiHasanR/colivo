import { formatDate, formatShortMonth } from './dates';
import { formatTaka } from './money';
import { byName } from './names';

/** Someone in a room: from a month, and until one when that is planned. */
export interface Stay {
  /** The first day they live there; a plan when it is still to come (B124). */
  since: string;
  /** The first day they no longer do; null: no end planned. */
  leaves_on: string | null;
}

/** Who lives in a room now, and who has a plan to. */
interface RoomPeople {
  people: Array<Stay & { name: string }>;
  coming: Array<Stay & { name: string }>;
}

/** A room as choosing one needs it. */
interface RoomChoiceSource extends RoomPeople {
  id: string;
  name: string;
  beds: number;
}

/** How the home shares its rent, and a new way waiting for its 1st. */
interface RentBasis {
  rent_basis: 'by_room' | 'equal';
  rent_basis_change: RentBasisChange | null;
}

/** The home's rooms, as much as a Room select needs. */
export interface RoomsToChoose extends RentBasis {
  rooms: RoomChoiceSource[];
  /** The months, by their 1st, a room may be joined or left from (B123). */
  room_months: string[];
}

export interface RoomChoice {
  value: string;
  label: string;
  disabled: boolean;
}

/** The most people in a room at once from a month on, plans included (B125). */
function busiest(room: RoomPeople, month: string, months: string[]): number {
  const stays = [...room.people, ...room.coming];
  const at = (day: string) =>
    stays.filter(
      ({ since, leaves_on }) =>
        since <= day && (leaves_on === null || leaves_on > day),
    ).length;
  return Math.max(...months.filter((each) => each >= month).map(at));
}

/** Of `months`, those a room has a free bed from (B125); the API checks too. */
export function openMonths(
  room: RoomPeople & { beds: number },
  months: string[],
): string[] {
  return months.filter((month) => busiest(room, month, months) < room.beds);
}

/**
 * The Room select's choices: "No room", then each room; a room with no bed
 * free in any of `months` shows "(full)" and can't be chosen, except the
 * member's own rooms, `ownRoomIds`, which are theirs.
 */
export function roomChoices(
  rooms: RoomChoiceSource[],
  months: string[],
  ownRoomIds: Array<string | undefined> = [],
): RoomChoice[] {
  return [
    { value: '', label: 'No room', disabled: false },
    ...rooms.map((room) => {
      const full =
        !ownRoomIds.includes(room.id) && openMonths(room, months).length === 0;
      return {
        value: room.id,
        label: full ? `${room.name} (full)` : room.name,
        disabled: full,
      };
    }),
  ];
}

/** A member and their rooms, now and planned, as much as this file needs. */
interface Roommate {
  name: string;
  room: (Stay & { id: string }) | null;
  coming_room: (Stay & { id: string }) | null;
}

/**
 * The rooms with who lives in them by the members list: after a save it
 * already has the change, so "(full)" is right without reading the rooms
 * again (B91).
 */
export function roomsWithMembers(
  rooms: RoomsToChoose,
  members: Roommate[],
): RoomsToChoose {
  const inRoom = (id: string, which: 'room' | 'coming_room') =>
    members.flatMap(({ name, [which]: stay }) =>
      stay?.id === id
        ? [{ name, since: stay.since, leaves_on: stay.leaves_on }]
        : [],
    );
  return {
    room_months: rooms.room_months,
    rent_basis: rooms.rent_basis,
    rent_basis_change: rooms.rent_basis_change,
    rooms: rooms.rooms.map(({ id, name, beds }) => ({
      id,
      name,
      beds,
      people: inRoom(id, 'room'),
      coming: inRoom(id, 'coming_room'),
    })),
  };
}

/** A member as much as choosing people for a room needs. */
interface PersonToAdd {
  id: string;
  name: string;
  status: string;
  /** The first month a room may start; none when they don't live here. */
  move_from: string | null;
}

/** Of `months`, those a member's room may change from (B123). */
export function monthsFor(
  member: { move_from: string | null } | undefined,
  months: string[],
): string[] {
  const first = member?.move_from;
  return first ? months.filter((month) => month >= first) : [];
}

/**
 * Who can be put in a room from one of `months`: they live in the home, and
 * aren't in `without`.
 */
export function peopleToAdd<T extends PersonToAdd>(
  members: T[],
  without: string[],
  months: string[],
): T[] {
  return byName(
    members.filter(
      (member) =>
        member.status === 'active' &&
        !without.includes(member.id) &&
        monthsFor(member, months).length > 0,
    ),
  );
}

/** "Room B is full: 2 beds.", as the API says it; null with a bed to take. */
export function fullText(
  room: RoomPeople & { name: string; beds: number },
  months: string[],
): string | null {
  if (openMonths(room, months).length > 0) return null;
  return `${room.name} is full: ${room.beds} ${room.beds === 1 ? 'bed' : 'beds'}.`;
}

/**
 * A room's beds and how many are free: "3 · 2 free", or "2 · full". A bed
 * someone has a plan for isn't free.
 */
export function bedsText(
  room: RoomPeople & { beds: number },
  months: string[],
): string {
  const free = room.beds - busiest(room, months[0] ?? '', months);
  return `${room.beds} · ${free > 0 ? `${free} free` : 'full'}`;
}

/** "since Nov 2026", "since Nov 2026, until the end of Dec 2026", "from Jan 2027". */
export function stayText(stay: Stay, coming = false): string {
  if (coming) return `from ${formatShortMonth(stay.since)}`;
  const since = `since ${formatShortMonth(stay.since)}`;
  return stay.leaves_on ? `${since}, ${untilText(stay.leaves_on)}` : since;
}

/** The last month someone lives there: "until the end of Dec 2026". */
export function untilText(leavesOn: string): string {
  const day = new Date(`${leavesOn}T00:00:00Z`);
  day.setUTCDate(day.getUTCDate() - 1);
  return `until the end of ${formatShortMonth(day.toISOString().slice(0, 10))}`;
}

/**
 * A member's planned change of room, under their room on Members (B124):
 * "Room A from Dec 2026", or until when they are in the one they have.
 */
export function planText(member: {
  room: Stay | null;
  coming_room: (Stay & { name: string }) | null;
}): string | null {
  const { room, coming_room } = member;
  if (coming_room) return `${coming_room.name} ${stayText(coming_room, true)}`;
  return room?.leaves_on ? untilText(room.leaves_on) : null;
}

/** What each person in a room pays; "—" while nobody does. */
export function eachPaysText(amount: string | null): string {
  return amount ? formatTaka(amount) : '—';
}

/**
 * Who is in a room, as the Rooms table says it: "2 · Hijam, Maruf", or "0",
 * then who is coming: "0 · Maruf from Dec 2026".
 */
export function peopleText(room: RoomPeople): string {
  const names = room.people.map((person) => person.name);
  const coming = room.coming.map(
    (person) => `${person.name} ${stayText(person, true)}`,
  );
  return [String(names.length), names.join(', '), ...coming]
    .filter(Boolean)
    .join(' · ');
}

/** How the home shares its rent under Everyone equally, as Rooms needs it. */
interface EqualShare {
  landlord_rent: string | null;
  members: number;
  share: string | null;
  sharers_without_room: string[];
}

/**
 * The Rooms line under Everyone equally: "Landlord rent ৳15,645 shared by
 * 4 members: ৳3,911.25 each", and who of them has no room (B128).
 */
export function shareText(rooms: EqualShare): string {
  const members = rooms.members === 1 ? '1 member' : `${rooms.members} members`;
  const line = `Landlord rent ${formatTaka(rooms.landlord_rent ?? '0')} shared by ${members}: ${formatTaka(rooms.share ?? '0')} each`;
  const names = rooms.sharers_without_room;
  if (names.length === 0) return line;
  return `${line}. ${names.join(', ')} ${names.length === 1 ? 'shares' : 'share'} it with no room.`;
}

/**
 * Whether a member with no room can be included in the rent (B128): it is
 * shared equally, or will be. By room there is nothing for them to share.
 */
export function sharesEqually(rooms: RentBasis): boolean {
  return (
    rooms.rent_basis === 'equal' ||
    rooms.rent_basis_change?.rent_basis === 'equal'
  );
}

/** A new way of sharing rent, waiting for its 1st. */
interface RentBasisChange {
  rent_basis: 'by_room' | 'equal';
  starts_on: string;
}

/** "From 1 Dec 2026, rent is shared equally." (or "by room."). */
export function rentBasisChangeText(change: RentBasisChange): string {
  const way = change.rent_basis === 'equal' ? 'equally' : 'by room';
  return `From ${formatDate(change.starts_on)}, rent is shared ${way}.`;
}
