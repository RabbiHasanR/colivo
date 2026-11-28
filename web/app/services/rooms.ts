import Service, { service } from '@ember/service';
import {
  addRoom,
  listRooms,
  setRoomPhoto,
  removeRoom,
  setMemberRoom,
  updateRoom,
  type Room,
  type RoomChanges,
  type RoomFields,
  type Rooms,
} from '../data/builders/rooms';
import type { Member } from '../data/builders/members';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  Room,
  RoomChanges,
  RoomFields,
  Rooms,
} from '../data/builders/rooms';

/** The home's rooms, for the owner and managers (Phase 2). */
export default class RoomsService extends Service {
  @service declare store: Store;

  async list(): Promise<Rooms> {
    const { content } = await this.store.request<Rooms>(listRooms());
    return content;
  }

  /** Add a room; the API answers with the whole table (B63). */
  async add(fields: RoomFields): Promise<Rooms> {
    const { content } = await this.store.request<Rooms>(addRoom(fields));
    return content;
  }

  /** Set a room's photo, or remove it with null (Phase 2). */
  async setPhoto(id: string, attachmentId: string | null): Promise<Room> {
    const { content } = await this.store.request<Room>(
      setRoomPhoto(id, attachmentId),
    );
    return content;
  }

  /** Change a room; the API answers with the whole table (B63). */
  async update(id: string, changes: RoomChanges): Promise<Rooms> {
    const { content } = await this.store.request<Rooms>(
      updateRoom(id, changes),
    );
    return content;
  }

  async remove(id: string): Promise<Room> {
    const { content } = await this.store.request<Room>(removeRoom(id));
    return content;
  }

  async moveMember(
    memberId: string,
    roomId: string | null,
    on: string,
  ): Promise<Member> {
    const { content } = await this.store.request<Member>(
      setMemberRoom(memberId, roomId, on),
    );
    return content;
  }
}

declare module '@ember/service' {
  interface Registry {
    rooms: RoomsService;
  }
}
