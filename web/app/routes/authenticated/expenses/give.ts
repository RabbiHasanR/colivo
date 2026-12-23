import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type BillsService from '../../../services/bills';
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
 * Give money for groceries (B25) and to pay a bill (Phase 5, B23), with the
 * funds, the current members and, for a home fund holder, the bills to pay:
 * only a fund's holder gives from it, so anyone else lands on the Funds tab.
 */
export default class AuthenticatedExpensesGiveRoute extends AuthenticatedExpensesFundsRoute {
  @service declare bills: BillsService;
  @service declare members: MembersService;
  @service declare router: RouterService;
  @service declare session: SessionService;

  override async model(): Promise<ExpensesGiveModel> {
    const [funds, members] = await Promise.all([
      super.model(),
      this.members.current(),
    ]);
    if (heldBy(fundOf(funds.funds, 'home'), this.myId)) {
      await this.bills.readToPay();
    }
    return { ...funds, members };
  }

  override afterModel({ funds }: ExpensesFundsModel): void {
    const holds = (kind: string) => heldBy(fundOf(funds, kind), this.myId);
    if (!holds('grocery') && !holds('home')) {
      this.router.transitionTo('authenticated.expenses.funds');
    }
  }

  private get myId(): string {
    return this.session.me?.membership.id ?? '';
  }
}
