import { apiRequest, jsonRequest } from './request';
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

/** The home's rooms (owner and managers only). */
export function listRooms() {
  return apiRequest('GET', 'rooms');
}

/** Add a room with its rent and beds. */
export function addRoom(fields: RoomFields) {
  return jsonRequest('POST', 'rooms', fields);
}

/** Change a room's name, rent or beds. */
export function updateRoom(id: string, changes: RoomChanges) {
  return jsonRequest('PATCH', `rooms/${id}`, changes);
}

/** Remove an empty room (it is archived). */
export function removeRoom(id: string) {
  return apiRequest('DELETE', `rooms/${id}`);
}

/** Put a member in a room from a date; `null` takes them out of theirs. */
export function setMemberRoom(
  memberId: string,
  roomId: string | null,
  on: string,
) {
  return jsonRequest('PUT', `members/${memberId}/room`, {
    room_id: roomId,
    on,
  });
}

/** Set a room's photo (a finished upload), or remove it with null. */
export function setRoomPhoto(id: string, attachmentId: string | null) {
  return jsonRequest('PUT', `rooms/${id}/photo`, {
    attachment_id: attachmentId,
  });
}
