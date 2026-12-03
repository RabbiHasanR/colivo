import { formatDate, latestDate, todayIn } from './dates';
import { formatTaka } from './money';
import { DEFAULT_TIME_ZONE } from './months';
import { byName } from './names';

/** Who lives in a room: as much of the API's room as this file needs. */
interface RoomPeople {
  people: Array<{ name: string }>;
}

/** The home's rooms, as much as a Room select needs. */
export interface RoomsToChoose {
  rooms: RoomChoiceSource[];
}

/** A room as a choice in a Room select. */
interface RoomChoiceSource extends RoomPeople {
  id: string;
  name: string;
  beds: number;
}

export interface RoomChoice {
  value: string;
  label: string;
  disabled: boolean;
}

/**
 * The Room select's choices: "No room", then each room; a room whose beds
 * are all taken shows "(full)" and can't be chosen (the API refuses it too),
 * except the member's own room, `ownRoomId`, which is theirs.
 */
export function roomChoices(
  rooms: RoomChoiceSource[],
  ownRoomId?: string,
): RoomChoice[] {
  return [
    { value: '', label: 'No room', disabled: false },
    ...rooms.map((room) => {
      const full = room.id !== ownRoomId && room.people.length >= room.beds;
      return {
        value: room.id,
        label: full ? `${room.name} (full)` : room.name,
        disabled: full,
      };
    }),
  ];
}

/** A member and the room they live in, as much as this file needs. */
interface Roommate {
  name: string;
  room: { id: string } | null;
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
  return {
    rooms: rooms.rooms.map(({ id, name, beds }) => ({
      id,
      name,
      beds,
      people: members.filter((member) => member.room?.id === id),
    })),
  };
}

/** Who is in a room, as the Rooms table says it: "2 · Hijam, Maruf", or "0". */
export function peopleText(room: RoomPeople): string {
  const names = room.people.map((person) => person.name);
  return names.length ? `${names.length} · ${names.join(', ')}` : '0';
}

/** A member as much as choosing people for a room needs. */
interface PersonToAdd {
  id: string;
  name: string;
  status: string;
  /** The first day a move may start; none when they don't live here. */
  move_from: string | null;
}

/** Who can be put in a room: they live in the home, and aren't in `without`. */
export function peopleToAdd<T extends PersonToAdd>(
  members: T[],
  without: string[],
): T[] {
  return byName(
    members.filter(
      ({ id, status, move_from }) =>
        status === 'active' && move_from !== null && !without.includes(id),
    ),
  );
}

/**
 * The day a move starts on at first: today, or the first day allowed when
 * that is still to come (B88).
 */
export function moveDay(
  moveFrom: string | null | undefined,
  now = new Date(),
): string {
  return latestDate(todayIn(now, DEFAULT_TIME_ZONE), moveFrom);
}

/** Why a move can't start `on` that day, or null: before the first allowed. */
export function tooEarly(
  on: string,
  moveFrom: string | null | undefined,
): string | null {
  return moveFrom && on < moveFrom
    ? `Choose ${formatDate(moveFrom)} or later.`
    : null;
}

/** "Room B is full: 2 beds.", as the API says it; null with a free bed. */
export function fullText(
  room: RoomPeople & { name: string; beds: number },
): string | null {
  if (room.people.length < room.beds) return null;
  return `${room.name} is full: ${room.beds} ${room.beds === 1 ? 'bed' : 'beds'}.`;
}

/** A room's beds and how many are free: "3 · 2 free", or "2 · full". */
export function bedsText(room: RoomPeople & { beds: number }): string {
  const free = room.beds - room.people.length;
  return `${room.beds} · ${free > 0 ? `${free} free` : 'full'}`;
}

/** What each person in a room pays; "—" while nobody does. */
export function eachPaysText(amount: string | null): string {
  return amount ? formatTaka(amount) : '—';
}

/** How the home shares its rent under Everyone equally, as Rooms needs it. */
interface EqualShare {
  landlord_rent: string | null;
  members: number;
  share: string | null;
}

/**
 * The Rooms line under Everyone equally: "Landlord rent ৳15,645 shared by
 * 4 members: ৳3,911.25 each".
 */
export function shareText(rooms: EqualShare): string {
  const members = rooms.members === 1 ? '1 member' : `${rooms.members} members`;
  return `Landlord rent ${formatTaka(rooms.landlord_rent ?? '0')} shared by ${members}: ${formatTaka(rooms.share ?? '0')} each`;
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
