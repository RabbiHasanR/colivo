import Route from '@ember/routing/route';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type MembersService from '../../../services/members';
import type { Stays } from '../../../services/members';
import type { MembersModel } from '../members';

export interface MemberModel extends MembersModel {
  memberId: string;
  /** Their stays, for the owner and managers only (B4, B5). */
  stays?: Stays;
}

/**
 * One member (B130), from the list `members` read: no request, unless it was
 * kept so long that the photo links in it have ended. The owner and managers
 * also read their stays.
 */
export default class AuthenticatedMembersMemberRoute extends Route {
  @service declare members: MembersService;
  @service declare router: RouterService;

  async model({ member_id }: { member_id: string }): Promise<MemberModel> {
    const model = this.modelFor('authenticated.members') as MembersModel;
    await this.members.renewPhotoLinks();
    const list = model.staff ?? model.directory ?? [];
    if (!list.some(({ id }) => id === member_id)) {
      this.router.replaceWith('authenticated.members');
      return { ...model, memberId: member_id };
    }
    const stays = model.staff ? await this.members.stays(member_id) : undefined;
    return { ...model, memberId: member_id, stays };
  }
}
