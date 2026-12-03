import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** The home's rooms and the All rooms row (`RoomsOut`). */
export type Rooms = Schemas['RoomsOut'];
export type Room = Schemas['RoomOut'];
export type RoomPerson = Schemas['RoomPersonOut'];
/** From which month someone leaves a room, and if they go on sharing rent. */
export interface RoomLeave {
  starts_on: string;
  shares_rent: boolean;
}
// The API has defaults for these: ৳0 (B53), no photos and nobody. The types
// tool writes fields with a default as required, so they are made optional.
type WithDefaults = 'rent' | 'photo_ids' | 'people';
export type RoomFields = Omit<Schemas['RoomIn'], WithDefaults> &
  Partial<Pick<Schemas['RoomIn'], WithDefaults>>;
export type RoomChanges = Schemas['RoomPatch'];

/** The rooms table: room records, with the All rooms row as its meta. */
const TABLE: Records = { resource: 'room', list: 'rooms' };
const ROOM: Records = { resource: 'room' };
const MEMBER: Records = { resource: 'member' };

/** The home's rooms. */
export function listRooms() {
  return readRequest('rooms', TABLE);
}

/** Add a room with its rent and beds; the answer is the new table (B63). */
export function addRoom(fields: RoomFields) {
  return saveRequest('POST', 'rooms', fields, { ...TABLE, replaces: 'rooms' });
}

/** Change a room's name, rent or beds; the answer is the new table (B63). */
export function updateRoom(id: string, changes: RoomChanges) {
  return saveRequest('PATCH', `rooms/${id}`, changes, {
    ...TABLE,
    replaces: 'rooms',
  });
}

/** Remove an empty room (it is archived); the answer is the new table (B91). */
export function removeRoom(id: string) {
  return saveRequest('DELETE', `rooms/${id}`, undefined, {
    ...TABLE,
    replaces: 'rooms',
  });
}

/** Put someone living in the home in a room; the answer is the new table. */
export function addRoomPerson(id: string, memberId: string, startsOn: string) {
  return saveRequest(
    'POST',
    `rooms/${id}/people`,
    { membership_id: memberId, starts_on: startsOn },
    { ...TABLE, replaces: 'rooms' },
  );
}

/** Take someone out of a room, or cancel their plan; the answer is the table. */
export function removeRoomPerson(
  id: string,
  memberId: string,
  { starts_on, shares_rent }: RoomLeave,
) {
  const query = `starts_on=${starts_on}&shares_rent=${shares_rent}`;
  return saveRequest(
    'DELETE',
    `rooms/${id}/people/${memberId}?${query}`,
    undefined,
    { ...TABLE, replaces: 'rooms' },
  );
}

/** Put a member in a room from a month; `null` takes them out of theirs. */
export function setMemberRoom(
  memberId: string,
  roomId: string | null,
  startsOn: string,
) {
  return saveRequest(
    'PUT',
    `members/${memberId}/room`,
    { room_id: roomId, starts_on: startsOn },
    MEMBER,
  );
}

/** Add photos (finished uploads) to a room, in one save (B114). */
export function addRoomPhotos(id: string, attachmentIds: string[]) {
  return saveRequest(
    'POST',
    `rooms/${id}/photos`,
    { attachment_ids: attachmentIds },
    ROOM,
  );
}

/** Take a photo off a room. */
export function removeRoomPhoto(id: string, attachmentId: string) {
  return saveRequest(
    'DELETE',
    `rooms/${id}/photos/${attachmentId}`,
    undefined,
    ROOM,
  );
}
