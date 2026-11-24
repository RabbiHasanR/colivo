import { SkipCache } from '@warp-drive/core/types/request';
import { apiUrl } from '../config';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** The home's rooms and the All rooms row (`RoomsOut`). */
export type Rooms = Schemas['RoomsOut'];
export type Room = Schemas['RoomOut'];
export type RoomFields = Schemas['RoomIn'];
export type RoomChanges = Schemas['RoomPatch'];

/** Rooms are plain data, read again after each change, like members. */
const NO_CACHE = { [SkipCache]: true as const };

function jsonBody(
  method: 'POST' | 'PATCH' | 'PUT',
  path: string,
  body: unknown,
) {
  return {
    url: apiUrl(path),
    method,
    body: JSON.stringify(body),
    headers: new Headers({ 'Content-Type': 'application/json' }),
    cacheOptions: NO_CACHE,
  };
}

/** The home's rooms (owner and managers only). */
export function listRooms() {
  return {
    url: apiUrl('rooms'),
    method: 'GET' as const,
    cacheOptions: NO_CACHE,
  };
}

/** Add a room with its rent and beds. */
export function addRoom(fields: RoomFields) {
  return jsonBody('POST', 'rooms', fields);
}

/** Change a room's name, rent or beds. */
export function updateRoom(id: string, changes: RoomChanges) {
  return jsonBody('PATCH', `rooms/${id}`, changes);
}

/** Remove an empty room (it is archived). */
export function removeRoom(id: string) {
  return {
    url: apiUrl(`rooms/${id}`),
    method: 'DELETE' as const,
    cacheOptions: NO_CACHE,
  };
}

/** Put a member in a room from a date; `null` takes them out of theirs. */
export function setMemberRoom(
  memberId: string,
  roomId: string | null,
  on: string,
) {
  return jsonBody('PUT', `members/${memberId}/room`, { room_id: roomId, on });
}
