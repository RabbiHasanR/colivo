import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** The home's rooms and the All rooms row (`RoomsOut`). */
export type Rooms = Schemas['RoomsOut'];
export type Room = Schemas['RoomOut'];
// The API defaults a missing rent to ৳0 (B53); openapi-typescript writes
// fields with a default as required, so rent is made optional here.
export type RoomFields = Omit<Schemas['RoomIn'], 'rent'> &
  Partial<Pick<Schemas['RoomIn'], 'rent'>>;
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

/** Put a member in a room from a date; `null` takes them out of theirs. */
export function setMemberRoom(
  memberId: string,
  roomId: string | null,
  on: string,
) {
  return saveRequest(
    'PUT',
    `members/${memberId}/room`,
    { room_id: roomId, on },
    MEMBER,
  );
}

/** Set a room's photo (a finished upload), or remove it with null. */
export function setRoomPhoto(id: string, attachmentId: string | null) {
  return saveRequest(
    'PUT',
    `rooms/${id}/photo`,
    { attachment_id: attachmentId },
    ROOM,
  );
}
