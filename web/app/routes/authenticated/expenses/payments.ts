import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type MembersService from '../../../services/members';
import type SessionService from '../../../services/session';
import AuthenticatedExpensesFundsRoute, {
  type ExpensesFundsModel,
} from './funds';

export interface ExpensesPaymentsModel extends ExpensesFundsModel {
  /** The current members: whose payment it is. */
  members: Array<{ id: string; name: string }>;
}

/**
 * Record a payment (Phase 5 B6), with the funds and the current members:
 * only the owner and managers record one, so anyone else lands on Home.
 */
export default class AuthenticatedExpensesPaymentsRoute extends AuthenticatedExpensesFundsRoute {
  @service declare members: MembersService;
  @service declare router: RouterService;
  @service declare session: SessionService;

  beforeModel(): void {
    if (!this.session.isOwnerOrManager) {
      this.router.transitionTo('authenticated.index');
    }
  }

  override async model(): Promise<ExpensesPaymentsModel> {
    const [funds, members] = await Promise.all([
      super.model(),
      this.members.current(),
    ]);
    return { ...funds, members };
  }
}
