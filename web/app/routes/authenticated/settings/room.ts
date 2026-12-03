import Route from '@ember/routing/route';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type RoomsService from '../../../services/rooms';
import type { Rooms } from '../../../services/rooms';
import type SessionService from '../../../services/session';

export interface RoomModel {
  rooms: Rooms;
  roomId: string;
  /** A member reads it; the owner and managers change it. */
  readOnly: boolean;
}

/** One room (B117), from the rooms table: no request while that is fresh. */
export default class AuthenticatedSettingsRoomRoute extends Route {
  @service declare rooms: RoomsService;
  @service declare router: RouterService;
  @service declare session: SessionService;

  async model({ room_id }: { room_id: string }): Promise<RoomModel> {
    const rooms = await this.rooms.list();
    if (!rooms.rooms.some(({ id }) => id === room_id)) {
      this.router.replaceWith('authenticated.settings.rooms');
    }
    return {
      rooms,
      roomId: room_id,
      readOnly: !this.session.isOwnerOrManager,
    };
  }
}
