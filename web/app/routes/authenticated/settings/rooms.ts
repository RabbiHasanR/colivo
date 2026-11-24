import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type RoomsService from '../../../services/rooms';
import type { Rooms } from '../../../services/rooms';

/** Settings · Rooms: the home's rooms, read again on every visit. */
export default class AuthenticatedSettingsRoomsRoute extends Route {
  @service declare rooms: RoomsService;

  model(): Promise<Rooms> {
    return this.rooms.list();
  }
}
