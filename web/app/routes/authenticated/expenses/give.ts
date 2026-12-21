import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type SessionService from '../../../services/session';
import type MembersService from '../../../services/members';
import { fundOf, heldBy } from '../../../utils/funds';
import AuthenticatedExpensesFundsRoute, {
  type ExpensesFundsModel,
} from './funds';

export interface ExpensesGiveModel extends ExpensesFundsModel {
  /** The current members, to choose who is shopping. */
  members: Array<{ id: string; name: string }>;
}

/**
 * Give money for groceries (B25), with the funds and the current members:
 * only a grocery fund holder gives, so anyone else lands on the Funds tab.
 */
export default class AuthenticatedExpensesGiveRoute extends AuthenticatedExpensesFundsRoute {
  @service declare members: MembersService;
  @service declare router: RouterService;
  @service declare session: SessionService;

  override async model(): Promise<ExpensesGiveModel> {
    const [funds, members] = await Promise.all([
      super.model(),
      this.members.current(),
    ]);
    return { ...funds, members };
  }

  override afterModel({ funds }: ExpensesFundsModel): void {
    const myId = this.session.me?.membership.id ?? '';
    if (!heldBy(fundOf(funds, 'grocery'), myId)) {
      this.router.transitionTo('authenticated.expenses.funds');
    }
  }
}
