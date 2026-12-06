import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type RoomsService from '../../../services/rooms';
import type { Rooms } from '../../../services/rooms';
import type SessionService from '../../../services/session';

export interface RoomsModel {
  rooms: Rooms;
  /** A member reads the rooms; the owner and managers change them (B79). */
  readOnly: boolean;
}

/** Rooms: the home's rooms, for every member. */
export default class AuthenticatedSettingsRoomsRoute extends Route {
  @service declare rooms: RoomsService;
  @service declare session: SessionService;

  async model(): Promise<RoomsModel> {
    return {
      rooms: await this.rooms.list(),
      readOnly: !this.session.isOwnerOrManager,
    };
  }
}
