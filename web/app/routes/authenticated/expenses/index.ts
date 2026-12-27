import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type AuthenticatedExpensesIndexController from '../../../controllers/authenticated/expenses/index';
import type EntriesService from '../../../services/entries';
import type { ExpensesModel } from '../expenses';

/**
 * Expenses (Phase 5, B52): a tab's page of the month's entries and the
 * cards, those on screen while they are (B87). To pay and Add expense read
 * what they show themselves (B74, B54).
 */
export default class AuthenticatedExpensesIndexRoute extends Route {
  @service declare entries: EntriesService;

  queryParams = { tab: { refreshModel: true } };

  async model({ tab }: { tab: string }): Promise<ExpensesModel> {
    const model = this.modelFor('authenticated.expenses') as ExpensesModel;
    await this.entries.openMonth(model.month, tab);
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
