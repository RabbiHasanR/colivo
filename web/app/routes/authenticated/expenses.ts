import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type FundsService from '../../services/funds';
import type MembersService from '../../services/members';
import type SessionService from '../../services/session';
import { fundOf } from '../../utils/funds';

export interface ExpensesModel {
  /**
   * The home's current members: the owner's and managers' Bought by (B2),
   * and a holder's Who gave it (B17).
   */
  members: Array<{ id: string; name: string }>;
}

/**
 * Expenses (Phase 4) and its tabs, a month at a time: the month in the URL,
 * else this month (B6). Both tabs share the month's entries and funds
 * (B23), and the current members for the owner, managers and the grocery
 * fund's holders.
 */
export default class AuthenticatedExpensesRoute extends Route {
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  queryParams = { month: { refreshModel: true } };

  async model({ month }: { month?: string | null }): Promise<ExpensesModel> {
    await Promise.all([
      this.entries.readMonth(month ?? undefined),
      this.funds.read(month ?? undefined),
    ]);
    const members = this.choosesMembers ? await this.members.list() : [];
    return {
      members: members.filter((member) => member.status === 'active'),
    };
  }

  /** The owner and managers, and whoever holds the grocery fund's cash. */
  private get choosesMembers(): boolean {
    const myId = this.session.me?.membership.id;
    const holders = fundOf(this.funds.shown, 'grocery')?.holders ?? [];
    return (
      this.session.isOwnerOrManager || holders.some((each) => each.id === myId)
    );
  }

  /** What `entries` and `funds` show is on screen: none once Expenses closes. */
  override deactivate(): void {
    this.entries.month = null;
    this.funds.shown = null;
  }
}
