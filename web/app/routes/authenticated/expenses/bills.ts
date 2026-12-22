import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type BillsService from '../../../services/bills';
import type EntriesService from '../../../services/entries';
import type { ExpensesModel } from '../expenses';

/**
 * The Bills tab (Phase 5, B12): the month's bills the home owes, and its
 * entries for the bills paid on the spot.
 */
export default class AuthenticatedExpensesBillsRoute extends Route {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;

  async model(): Promise<ExpensesModel> {
    const expenses = this.modelFor('authenticated.expenses') as ExpensesModel;
    await Promise.all([
      this.bills.openMonth(expenses.month),
      this.entries.openMonth(expenses.month),
    ]);
    return expenses;
  }
}
