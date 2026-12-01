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
import type { Doc } from '../data/builders/request';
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

  /** The rooms table, from the cache while fresh (B70). */
  async list(): Promise<Rooms> {
    return table(await this.store.request<Doc<Room[]>>(listRooms()));
  }

  /** Add a room; the API answers with the whole table (B63), now cached. */
  async add(fields: RoomFields): Promise<Rooms> {
    const rooms = table(await this.store.request<Doc<Room[]>>(addRoom(fields)));
    this.roomsChanged();
    return rooms;
  }

  /** Set a room's photo, or remove it with null (Phase 2). */
  async setPhoto(id: string, attachmentId: string | null): Promise<Room> {
    const { content } = await this.store.request<Doc<Room>>(
      setRoomPhoto(id, attachmentId),
    );
    return content.data;
  }

  /** Change a room; the API answers with the whole table (B63), now cached. */
  async update(id: string, changes: RoomChanges): Promise<Rooms> {
    const rooms = table(
      await this.store.request<Doc<Room[]>>(updateRoom(id, changes)),
    );
    this.roomsChanged();
    return rooms;
  }

  /**
   * Remove a room. Its answer is only the room, and the totals change, so
   * the table is read again when next shown (T72.6).
   */
  async remove(id: string): Promise<Room> {
    const { content } = await this.store.request<Doc<Room>>(removeRoom(id));
    this.store.markStale('room');
    this.roomsChanged();
    return content.data;
  }

  /** The rooms' total and gap on Home & landlord are read when next shown. */
  private roomsChanged(): void {
    this.store.markStale('home');
  }

  async moveMember(
    memberId: string,
    roomId: string | null,
    on: string,
  ): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      setMemberRoom(memberId, roomId, on),
    );
    // Who is in which room changed: the table is read when next shown.
    this.store.markStale('room');
    return content.data;
  }
}

/**
 * The rooms table as the API sends it, read through the cached document
 * each time, so a background read updates the page (B71): `rooms` is its
 * records, every other field its meta.
 */
function table({ content }: { content: Doc<Room[]> }): Rooms {
  return new Proxy({} as Rooms, {
    get: (_table, field: string) =>
      field === 'rooms' ? content.data : content.meta?.[field],
  });
}

declare module '@ember/service' {
  interface Registry {
    rooms: RoomsService;
  }
}
