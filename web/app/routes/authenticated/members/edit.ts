import Route from '@ember/routing/route';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type SessionService from '../../../services/session';
import { canEditDetails } from '../../../utils/members';
import type { MembersModel } from '../members';
import type { MemberModel } from './member';

/** The edit form on a member's page (B131), for who may edit them. */
export default class AuthenticatedMembersEditRoute extends Route {
  @service declare router: RouterService;
  @service declare session: SessionService;

  model({ member_id }: { member_id: string }): MemberModel {
    const model = this.modelFor('authenticated.members') as MembersModel;
    const member = model.staff?.members.find(({ id }) => id === member_id);
    const viewer = this.session.me?.membership ?? null;
    if (!member || !canEditDetails(viewer, member)) {
      // Their details, or Members when they aren't listed.
      this.router.replaceWith('authenticated.members.member', member_id);
    }
    return { ...model, memberId: member_id };
  }
}
