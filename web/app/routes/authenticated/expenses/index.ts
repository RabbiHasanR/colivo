import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type AuthenticatedExpensesIndexController from '../../../controllers/authenticated/expenses/index';
import type EntriesService from '../../../services/entries';
import type { ExpensesModel } from '../expenses';

/**
 * Expenses (Phase 5, B52): the month's entries, those on screen while they
 * are. To pay and Add expense read what they show themselves (B74, B54).
 */
export default class AuthenticatedExpensesIndexRoute extends Route {
  @service declare entries: EntriesService;

  async model(): Promise<ExpensesModel> {
    const model = this.modelFor('authenticated.expenses') as ExpensesModel;
    await this.entries.openMonth(model.month);
    return model;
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
