import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type SessionService from '../../../services/session';
import { fundOf, heldBy } from '../../../utils/funds';
import type { ExpensesModel } from '../expenses';

/**
 * Hand over cash (B30), with Expenses' funds: only a holder of either fund
 * hands cash over, so anyone else lands on the Grocery fund tab.
 */
export default class AuthenticatedExpensesHandoverRoute extends Route {
  @service declare router: RouterService;
  @service declare session: SessionService;

  override beforeModel(): void {
    const { funds } = this.modelFor('authenticated.expenses') as ExpensesModel;
    const myId = this.session.me?.membership.id ?? '';
    const holds =
      heldBy(fundOf(funds, 'grocery'), myId) ??
      heldBy(fundOf(funds, 'home'), myId);
    if (!holds) this.router.transitionTo('authenticated.expenses.funds');
  }
}
