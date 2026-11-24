/** Who lives in a room: as much of the API's room as this file needs. */
interface RoomPeople {
  people: Array<{ name: string }>;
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

/** Who is in a room, as the Rooms table says it: "2 · Hijam, Maruf", or "0". */
export function peopleText(room: RoomPeople): string {
  const names = room.people.map((person) => person.name);
  return names.length ? `${names.length} · ${names.join(', ')}` : '0';
}
