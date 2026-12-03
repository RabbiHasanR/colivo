import Service, { service } from '@ember/service';
import {
  addRoom,
  addRoomPerson,
  addRoomPhotos,
  listRooms,
  removeRoom,
  removeRoomPerson,
  removeRoomPhoto,
  setMemberRoom,
  updateRoom,
  type Room,
  type RoomChanges,
  type RoomFields,
  type RoomLeave,
  type Rooms,
} from '../data/builders/rooms';
import type { Member } from '../data/builders/members';
import type { Doc } from '../data/builders/request';
import type SessionService from './session';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  Room,
  RoomChanges,
  RoomFields,
  RoomPerson,
  Rooms,
} from '../data/builders/rooms';

/** The home's rooms, for the owner and managers (Phase 2). */
export default class RoomsService extends Service {
  @service declare store: Store;
  @service declare session: SessionService;

  /** The rooms table, from the cache while fresh (B70). */
  async list(): Promise<Rooms> {
    return table(await this.store.request<Doc<Room[]>>(listRooms()));
  }

  /** Before a room's photo shows: renew its link if it has ended (B100). */
  renewPhotoLinks(): Promise<void> {
    return this.store.renewIfOld(listRooms());
  }

  /** Add a room; the API answers with the whole table (B63), now cached. */
  async add(fields: RoomFields): Promise<Rooms> {
    const rooms = table(await this.store.request<Doc<Room[]>>(addRoom(fields)));
    this.roomsChanged();
    const { people = [] } = fields;
    this.showMoved(
      rooms,
      people.map(({ membership_id }) => membership_id),
    );
    return rooms;
  }

  /** Add photos of a room in one save (B115). */
  async addPhotos(id: string, attachmentIds: string[]): Promise<Room> {
    const { content } = await this.store.request<Doc<Room>>(
      addRoomPhotos(id, attachmentIds),
    );
    return content.data;
  }

  async removePhoto(id: string, attachmentId: string): Promise<Room> {
    const { content } = await this.store.request<Doc<Room>>(
      removeRoomPhoto(id, attachmentId),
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

  /** Remove a room; the API answers with the whole table (B91), now cached. */
  async remove(id: string): Promise<Rooms> {
    const rooms = table(await this.store.request<Doc<Room[]>>(removeRoom(id)));
    this.roomsChanged();
    return rooms;
  }

  /** The rooms' total and gap on Home & landlord are read when next shown. */
  private roomsChanged(): void {
    this.store.markStale('home');
  }

  /** Put someone who lives in the home in a room, from a month (B119). */
  async addPerson(
    id: string,
    memberId: string,
    startsOn: string,
  ): Promise<Rooms> {
    const rooms = table(
      await this.store.request<Doc<Room[]>>(
        addRoomPerson(id, memberId, startsOn),
      ),
    );
    this.showMoved(rooms, [memberId]);
    return rooms;
  }

  /** Take someone out of a room, or cancel their plan for it (B126). */
  async removePerson(
    id: string,
    memberId: string,
    leave: RoomLeave,
  ): Promise<Rooms> {
    const rooms = table(
      await this.store.request<Doc<Room[]>>(
        removeRoomPerson(id, memberId, leave),
      ),
    );
    this.showMoved(rooms, [memberId]);
    return rooms;
  }

  /**
   * Members and My profile show who moved, with no new read (B119, B126):
   * their rooms now and planned, as the rooms table answered them.
   */
  private showMoved(table: Rooms, memberIds: string[]): void {
    const find = (memberId: string, which: 'people' | 'coming') => {
      for (const { id, name, [which]: list } of table.rooms) {
        const stay = list.find((each) => each.membership_id === memberId);
        if (stay) {
          return { id, name, since: stay.since, leaves_on: stay.leaves_on };
        }
      }
      return null;
    };
    for (const memberId of memberIds) {
      const room = find(memberId, 'people');
      const coming_room = find(memberId, 'coming');
      const { name } = this.store.plain<Partial<Member>>('member', memberId);
      const shares_rent = table.sharers_without_room.includes(name ?? '');
      this.store.updateIfRead('member', memberId, {
        room,
        coming_room,
        shares_rent,
      });
      this.session.showRoom(memberId, room);
    }
  }

  async moveMember(
    memberId: string,
    roomId: string | null,
    startsOn: string,
  ): Promise<Member> {
    const { content } = await this.store.request<Doc<Member>>(
      setMemberRoom(memberId, roomId, startsOn),
    );
    // Who is in which room changed: the table is read when next shown.
    this.store.markStale('room');
    this.session.showMember(content.data);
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
