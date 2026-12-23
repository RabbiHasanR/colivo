import Route from '@ember/routing/route';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type EntriesService from '../../../services/entries';
import { ApiError } from '../../../utils/api-error';

/**
 * An entry's return or exchange (Phase 5, B34), on the entry as the API
 * says it is now: what is left of it to return. One the API doesn't find
 * lands on Expenses.
 */
export default class AuthenticatedExpensesReturnRoute extends Route {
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
