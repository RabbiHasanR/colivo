import Route from '@ember/routing/route';
import type Transition from '@ember/routing/transition';
import { service } from '@ember/service';
import type AuthenticatedExpensesIndexController from '../../../controllers/authenticated/expenses/index';
import type BillsService from '../../../services/bills';
import type EntriesService from '../../../services/entries';
import type { EntriesMonth } from '../../../services/entries';
import type { ExpensesModel } from '../expenses';

interface ExpensesIndexModel extends ExpensesModel {
  /** The month's entries, put on screen. */
  entries: EntriesMonth | null;
}

/**
 * Expenses (Phase 5, B52): the month's entries, those on screen while they
 * are, and what is still to pay, read each time as money moved meanwhile
 * changes it. Add expense reads what it chooses from itself (B54).
 */
export default class AuthenticatedExpensesIndexRoute extends Route {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;

  async model(): Promise<ExpensesIndexModel> {
    const { month } = this.modelFor('authenticated.expenses') as ExpensesModel;
    await Promise.all([
      this.entries.openMonth(month),
      this.bills.readToPay(month),
    ]);
    return { month, entries: this.entries.month };
  }

  override setupController(
    controller: AuthenticatedExpensesIndexController,
    model: ExpensesIndexModel,
    transition: Transition,
  ): void {
    super.setupController(controller, model, transition);
    this.entries.month = model.entries;
  }

  /** Expenses next opens without the form, whatever was open on it. */
  override resetController(
    controller: AuthenticatedExpensesIndexController,
    isExiting: boolean,
  ): void {
    if (!isExiting) return;
    controller.add = null;
    controller.bill = null;
    controller.name = null;
    controller.from = null;
  }
}
