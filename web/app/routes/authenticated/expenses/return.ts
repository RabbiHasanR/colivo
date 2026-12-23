import Route from '@ember/routing/route';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type EntriesService from '../../../services/entries';
import type { Entry } from '../../../services/entries';
import { ApiError } from '../../../utils/api-error';

/**
 * An entry's return or exchange (Phase 5, B34), on the entry as the API
 * says it is now: what is left of it to return. It is the route's own
 * model, as the entry page, which this page opens from and goes back to,
 * closes its entry after this page has read it. One the API doesn't find
 * lands on Expenses; one that can't be returned, on its page.
 */
export default class AuthenticatedExpensesReturnRoute extends Route {
  @service declare entries: EntriesService;
  @service declare router: RouterService;

  async model({ entry_id }: { entry_id: string }): Promise<Entry | null> {
    try {
      await this.entries.open(entry_id);
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 404) throw error;
      this.router.replaceWith('authenticated.expenses');
      return null;
    }
    const entry = this.entries.opened;
    // Not confirmed groceries or a bill paid on the spot, all returned, or
    // not mine to return (B38): its page instead.
    if (!entry?.can_return) {
      this.router.replaceWith('authenticated.expenses.entry', entry_id);
      return null;
    }
    return entry;
  }
}
