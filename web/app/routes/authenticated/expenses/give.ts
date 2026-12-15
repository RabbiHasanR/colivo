import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type SessionService from '../../../services/session';
import { fundOf, heldBy } from '../../../utils/funds';
import type { ExpensesModel } from '../expenses';

/**
 * Give money for groceries (B25), with Expenses' funds and members: only a
 * grocery fund holder gives, so anyone else lands on the Grocery fund tab.
 */
export default class AuthenticatedExpensesGiveRoute extends Route {
  @service declare router: RouterService;
  @service declare session: SessionService;

  override beforeModel(): void {
    const { funds } = this.modelFor('authenticated.expenses') as ExpensesModel;
    const myId = this.session.me?.membership.id ?? '';
    if (!heldBy(fundOf(funds, 'grocery'), myId)) {
      this.router.transitionTo('authenticated.expenses.funds');
    }
  }
}
