import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type FundsService from '../../../services/funds';
import type { Fund } from '../../../services/funds';
import type MembersService from '../../../services/members';
import type { Member } from '../../../services/members';
import type SessionService from '../../../services/session';

export interface FundsModel {
  funds: Fund[];
  /** For the owner: the people a fund's keepers are chosen from. */
  members: Member[];
  /** The owner chooses keepers; managers and members read them (B13). */
  canChange: boolean;
}

/** Home settings → Grocery fund: who keeps each fund. */
export default class AuthenticatedSettingsFundsRoute extends Route {
  @service declare funds: FundsService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  async model(): Promise<FundsModel> {
    const canChange = this.session.isOwner;
    const [funds, members] = await Promise.all([
      this.funds.list(),
      canChange ? this.members.list() : [],
    ]);
    return { funds, members, canChange };
  }
}
