import { service } from '@ember/service';
import type RouterService from '@ember/routing/router-service';
import type EntriesService from '../../../services/entries';
import type MembersService from '../../../services/members';
import type SessionService from '../../../services/session';
import type { ExpensesModel } from '../expenses';
import AuthenticatedExpensesFundsRoute, {
  type ExpensesFundsModel,
} from './funds';

export interface ExpensesPaymentsModel extends ExpensesFundsModel {
  /** The current members: whose payment it is. */
  members: Array<{ id: string; name: string }>;
}

/**
 * Record a payment (Phase 5 B6), with the funds, the current members and
 * the month's entries, for Recent payments (B7):
 * only the owner and managers record one, so anyone else lands on Home.
 */
export default class AuthenticatedExpensesPaymentsRoute extends AuthenticatedExpensesFundsRoute {
  @service declare entries: EntriesService;
  @service declare members: MembersService;
  @service declare router: RouterService;
  @service declare session: SessionService;

  beforeModel(): void {
    if (!this.session.isOwnerOrManager) {
      this.router.transitionTo('authenticated.index');
    }
  }

  override async model(): Promise<ExpensesPaymentsModel> {
    const { month } = this.modelFor('authenticated.expenses') as ExpensesModel;
    const [funds, members] = await Promise.all([
      super.model(),
      this.members.current(),
      // Recent payments: the month on screen, as the Groceries tab keeps it.
      this.entries.openMonth(month),
    ]);
    return { ...funds, members };
  }
}
