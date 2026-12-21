import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type SessionService from '../../../services/session';
import { fundOf, heldBy } from '../../../utils/funds';
import AuthenticatedExpensesFundsRoute, {
  type ExpensesFundsModel,
} from './funds';

/**
 * Hand over cash (B30), with the funds: only a holder of either fund hands
 * cash over, so anyone else lands on the Funds tab.
 */
export default class AuthenticatedExpensesHandoverRoute extends AuthenticatedExpensesFundsRoute {
  @service declare router: RouterService;
  @service declare session: SessionService;

  override afterModel({ funds }: ExpensesFundsModel): void {
    const myId = this.session.me?.membership.id ?? '';
    const holds =
      heldBy(fundOf(funds, 'grocery'), myId) ??
      heldBy(fundOf(funds, 'home'), myId);
    if (!holds) this.router.transitionTo('authenticated.expenses.funds');
  }
}
