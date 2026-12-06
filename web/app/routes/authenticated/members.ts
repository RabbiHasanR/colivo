import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type MembersService from '../../services/members';
import type { Member, PublicMember } from '../../services/members';
import type SessionService from '../../services/session';

export interface MembersModel {
  /** For the owner and managers: everyone. The rooms are read when needed. */
  staff?: Member[];
  /** For a member: the current members (B80). */
  directory?: PublicMember[];
}

/** Members & roles: the owner and managers change it, members read it. */
export default class AuthenticatedMembersRoute extends Route {
  @service declare members: MembersService;
  @service declare session: SessionService;

  async model(): Promise<MembersModel> {
    if (!this.session.isOwnerOrManager) {
      return { directory: await this.members.directory() };
    }
    return { staff: await this.members.list() };
  }
}
