import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type AuthenticatedExpensesIndexController from '../../../controllers/authenticated/expenses/index';
import type BillsService from '../../../services/bills';
import type EntriesService from '../../../services/entries';
import type { ExpensesModel } from '../expenses';

/**
 * Expenses (Phase 5, B52): the month's entries, those on screen while they
 * are, and what is still to pay, read each time as money moved meanwhile
 * changes it. Add expense reads what it chooses from itself (B54).
 */
export default class AuthenticatedExpensesIndexRoute extends Route {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;

  async model(): Promise<ExpensesModel> {
    const { month } = this.modelFor('authenticated.expenses') as ExpensesModel;
    await Promise.all([
      this.entries.openMonth(month),
      this.bills.readToPay(month),
    ]);
    return { month };
  }

  /** Expenses next opens without the form, whatever was open on it. */
  override resetController(
    controller: AuthenticatedExpensesIndexController,
    isExiting: boolean,
  ): void {
    if (!isExiting) return;
    controller.add = null;
    controller.bill = null;
    controller.from = null;
  }
}
