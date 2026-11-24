import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type MembersService from '../../services/members';
import type { Member } from '../../services/members';
import type RoomsService from '../../services/rooms';
import type { Rooms } from '../../services/rooms';
import type SessionService from '../../services/session';

/** Members & roles, for the owner and managers; anyone else goes home. */
export default class AuthenticatedMembersRoute extends Route {
  @service declare members: MembersService;
  @service declare rooms: RoomsService;
  @service declare router: RouterService;
  @service declare session: SessionService;

  beforeModel(): void {
    if (!this.session.isOwnerOrManager) {
      this.router.transitionTo('authenticated.index');
    }
  }

  /** The members, and the rooms for choosing where they live (Phase 2). */
  async model(): Promise<{ members: Member[]; rooms: Rooms }> {
    const [members, rooms] = await Promise.all([
      this.members.list(),
      this.rooms.list(),
    ]);
    return { members, rooms };
  }
}
