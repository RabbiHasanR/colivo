import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type EntriesService from '../../services/entries';
import type MembersService from '../../services/members';
import type SessionService from '../../services/session';

export interface ExpensesModel {
  /** The home's current members, for the owner's and managers' Bought by. */
  members: Array<{ id: string; name: string }>;
}

/**
 * Expenses (Phase 4): the month in the URL, else this month (B6); for the
 * owner and managers, the current members to record groceries for (B2).
 */
export default class AuthenticatedExpensesRoute extends Route {
  @service declare entries: EntriesService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  queryParams = { month: { refreshModel: true } };

  async model({ month }: { month?: string | null }): Promise<ExpensesModel> {
    const [, members] = await Promise.all([
      this.entries.readMonth(month ?? undefined),
      this.session.isOwnerOrManager ? this.members.list() : [],
    ]);
    return {
      members: members.filter((member) => member.status === 'active'),
    };
  }

  /** `entries.month` is the month on screen: none once Expenses closes. */
  override deactivate(): void {
    this.entries.month = null;
  }
}
