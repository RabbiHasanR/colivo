import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type { EntriesMonth } from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type MembersService from '../../services/members';
import type SessionService from '../../services/session';

export interface IPaidModel {
  /** The home's funds, for who got the money. */
  funds: Fund[];
  /** Bought by's choices on Groceries I bought: the owner and managers. */
  members: Array<{ id: string; name: string }>;
  /** This month's entries, for My recent and Groceries I bought. */
  month: EntriesMonth;
}

/** I paid (B4, B5): the funds, this month's entries and, for staff, the members. */
export default class AuthenticatedIPaidRoute extends Route {
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  async model(): Promise<IPaidModel> {
    const [funds, month, members] = await Promise.all([
      this.funds.list(),
      this.entries.thisMonth(),
      this.session.isOwnerOrManager ? this.members.current() : [],
    ]);
    return { funds, members, month };
  }
}
