import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type { Member, PublicMember } from '../../services/members';
import type RoomsService from '../../services/rooms';
import type { Rooms } from '../../services/rooms';
import type SessionService from '../../services/session';

export interface MembersModel {
  /** For the owner and managers: everyone, and the rooms to put them in. */
  staff?: { members: Member[]; rooms: Rooms };
  /** For a member: the current members (B80). */
  directory?: PublicMember[];
}

/** Members & roles: the owner and managers change it, members read it. */
export default class AuthenticatedMembersRoute extends Route {
  @service declare members: MembersService;
  @service declare rooms: RoomsService;
  @service declare session: SessionService;

  async model(): Promise<MembersModel> {
    if (!this.session.isOwnerOrManager) {
      return { directory: await this.members.directory() };
    }
    const [members, rooms] = await Promise.all([
      this.members.list(),
      this.rooms.list(),
    ]);
    return { staff: { members, rooms } };
  }
}
