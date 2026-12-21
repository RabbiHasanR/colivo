import type Controller from '@ember/controller';
import Route from '@ember/routing/route';
import type Transition from '@ember/routing/transition';
import { service } from '@ember/service';
import type FundsService from '../../../services/funds';
import type { Fund } from '../../../services/funds';
import type { ExpensesModel } from '../expenses';

export interface ExpensesFundsModel extends ExpensesModel {
  /** The month's funds, put on screen. */
  funds: Fund[];
}

/**
 * The Funds tab (B23): Expenses' month and members, and the month's funds,
 * read when it first opens (B60). Give money and Hand over cash open the
 * same way.
 */
export default class AuthenticatedExpensesFundsRoute extends Route {
  @service declare funds: FundsService;

  async model(): Promise<ExpensesFundsModel> {
    const expenses = this.modelFor('authenticated.expenses') as ExpensesModel;
    const funds = await this.funds.listForExpenses(expenses.month);
    return { ...expenses, funds };
  }

  override setupController(
    controller: Controller,
    model: ExpensesFundsModel,
    transition: Transition,
  ): void {
    super.setupController(controller, model, transition);
    this.funds.show(model.funds, model.month);
  }
}
