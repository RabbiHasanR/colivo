import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type EntriesService from '../../../services/entries';
import type MembersService from '../../../services/members';
import type { ExpensesModel } from '../expenses';

export interface ExpensesIndexModel extends ExpensesModel {
  /** The current members, for Bought by (B2; Phase 5 B31). */
  members: Array<{ id: string; name: string }>;
}

/** The Groceries tab: the month's entries, and who may have bought (B71). */
export default class AuthenticatedExpensesIndexRoute extends Route {
  @service declare entries: EntriesService;
  @service declare members: MembersService;

  async model(): Promise<ExpensesIndexModel> {
    const { month } = this.modelFor('authenticated.expenses') as ExpensesModel;
    const [members] = await Promise.all([
      this.members.current(),
      this.entries.openMonth(month),
    ]);
    return { month, members };
  }
}
