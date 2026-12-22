import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type BillCategoriesService from '../../../services/bill-categories';
import type { BillCategory } from '../../../services/bill-categories';
import type BillsService from '../../../services/bills';
import type EntriesService from '../../../services/entries';
import type SessionService from '../../../services/session';
import type { ExpensesModel } from '../expenses';

export interface ExpensesBillsModel extends ExpensesModel {
  /** The home's bills, for the owner's and managers' Add a bill (B10). */
  categories: BillCategory[];
}

/**
 * The Bills tab (Phase 5, B12): the month's bills the home owes, and its
 * entries for the bills paid on the spot; the home's bills for Add a bill.
 */
export default class AuthenticatedExpensesBillsRoute extends Route {
  @service('bill-categories') declare billCategories: BillCategoriesService;
  @service declare bills: BillsService;
  @service declare entries: EntriesService;
  @service declare session: SessionService;

  async model(): Promise<ExpensesBillsModel> {
    const expenses = this.modelFor('authenticated.expenses') as ExpensesModel;
    const [categories] = await Promise.all([
      this.session.isOwnerOrManager ? this.billCategories.list() : [],
      this.bills.openMonth(expenses.month),
      this.entries.openMonth(expenses.month),
    ]);
    return { ...expenses, categories };
  }
}
