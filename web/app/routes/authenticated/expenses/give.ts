import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type SessionService from '../../../services/session';
import { fundOf, heldBy } from '../../../utils/funds';
import AuthenticatedExpensesFundsRoute, {
  type ExpensesFundsModel,
} from './funds';

/**
 * Give money for groceries (B25), with the funds and Expenses' members:
 * only a grocery fund holder gives, so anyone else lands on the Funds tab.
 */
export default class AuthenticatedExpensesGiveRoute extends AuthenticatedExpensesFundsRoute {
  @service declare router: RouterService;
  @service declare session: SessionService;

  override afterModel({ funds }: ExpensesFundsModel): void {
    const myId = this.session.me?.membership.id ?? '';
    if (!heldBy(fundOf(funds, 'grocery'), myId)) {
      this.router.transitionTo('authenticated.expenses.funds');
    }
  }
}
