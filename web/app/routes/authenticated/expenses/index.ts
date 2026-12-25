import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type BillsService from '../../../services/bills';
import type EntriesService from '../../../services/entries';
import type MembersService from '../../../services/members';
import type { ExpensesModel } from '../expenses';

export interface ExpensesIndexModel extends ExpensesModel {
  /** The current members, for Bought by (B2; Phase 5 B31). */
  members: Array<{ id: string; name: string }>;
}

/**
 * Expenses (Phase 5, B52): the month's entries, those on screen while they
 * are; what is still to pay, read each time as money moved meanwhile
 * changes it; and who may have bought.
 */
export default class AuthenticatedExpensesIndexRoute extends Route {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;
  @service declare members: MembersService;

  async model(): Promise<ExpensesIndexModel> {
    const { month } = this.modelFor('authenticated.expenses') as ExpensesModel;
    const [members] = await Promise.all([
      this.members.current(),
      this.entries.openMonth(month),
      this.bills.readToPay(month),
    ]);
    return { month, members };
  }
}
