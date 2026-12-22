import Route from '@ember/routing/route';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type BillsService from '../../../services/bills';
import { ApiError } from '../../../utils/api-error';

/**
 * A bill the home owes with its payments and history (B18), always read
 * from the API. One the API doesn't find (another home's) lands on
 * Expenses → Bills.
 */
export default class AuthenticatedExpensesBillRoute extends Route {
  @service declare bills: BillsService;
  @service declare router: RouterService;

  async model({ bill_id }: { bill_id: string }): Promise<void> {
    try {
      await this.bills.open(bill_id);
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 404) throw error;
      this.router.replaceWith('authenticated.expenses.bills');
    }
  }

  /** The page is closed: nothing is open. */
  override deactivate(): void {
    this.bills.opened = null;
  }
}
