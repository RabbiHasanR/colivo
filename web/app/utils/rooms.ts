/** Who lives in a room: as much of the API's room as this file needs. */
interface RoomPeople {
  people: Array<{ name: string }>;
}

/** Who is in a room, as the Rooms table says it: "2 · Hijam, Maruf", or "0". */
export function peopleText(room: RoomPeople): string {
  const names = room.people.map((person) => person.name);
  return names.length ? `${names.length} · ${names.join(', ')}` : '0';
}
