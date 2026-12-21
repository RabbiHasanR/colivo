import Route from '@ember/routing/route';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type EntriesService from '../../../services/entries';
import { ApiError } from '../../../utils/api-error';

/**
 * One entry with its history (B40), always read from the API: it may have
 * changed since its row was read. One the API doesn't find (deleted from
 * the database, or another home's) lands on Expenses.
 */
export default class AuthenticatedExpensesEntryRoute extends Route {
  @service declare entries: EntriesService;
  @service declare router: RouterService;

  async model({ entry_id }: { entry_id: string }): Promise<void> {
    try {
      await this.entries.open(entry_id);
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 404) throw error;
      this.router.replaceWith('authenticated.expenses');
    }
  }

  /** The page is closed: nothing is open. */
  override deactivate(): void {
    this.entries.opened = null;
  }
}
