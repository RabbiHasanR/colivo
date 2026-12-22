import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type EntriesService from '../../services/entries';
import type FundsService from '../../services/funds';

export interface ExpensesModel {
  /** The month asked for: none for this month. */
  month: string | undefined;
}

/**
 * Expenses (Phase 4) and its tabs, a month at a time: the month in the URL,
 * else this month (B6). Each page reads only what it shows (B71).
 */
export default class AuthenticatedExpensesRoute extends Route {
  @service declare bills: BillsService;
  @service declare entries: EntriesService;
  @service declare funds: FundsService;

  queryParams = { month: { refreshModel: true } };

  model({ month }: { month?: string | null }): ExpensesModel {
    return { month: month ?? undefined };
  }

  /** What `entries`, `bills` and `funds` show is on screen: none once Expenses closes. */
  override deactivate(): void {
    this.bills.month = null;
    this.entries.month = null;
    this.funds.shown = null;
  }
}
