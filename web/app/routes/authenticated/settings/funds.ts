import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type FundsService from '../../../services/funds';
import type { Fund } from '../../../services/funds';
import type MembersService from '../../../services/members';
import type { Member } from '../../../services/members';
import type SessionService from '../../../services/session';

export interface FundsModel {
  funds: Fund[];
  /** For the owner and managers: the people a fund's keepers are chosen from. */
  members: Member[];
  /** The owner and managers choose keepers; members read them (B52). */
  canChange: boolean;
}

/** Home settings → Fund keepers: who keeps each fund. */
export default class AuthenticatedSettingsFundsRoute extends Route {
  @service declare funds: FundsService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  async model(): Promise<FundsModel> {
    const canChange = this.session.isOwnerOrManager;
    const [funds, members] = await Promise.all([
      this.funds.list(),
      canChange ? this.members.list() : [],
    ]);
    return { funds, members, canChange };
  }
}
