import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';

/** Bills to pay (Phase 5, B13), a month at a time: this month unless asked. */
export default class AuthenticatedBillsToPayRoute extends Route {
  @service declare bills: BillsService;

  queryParams = { month: { refreshModel: true } };

  async model({ month }: { month?: string | null }): Promise<void> {
    await this.bills.readToPay(month ?? undefined);
  }

  /** Bills to pay is on screen only while it is open. */
  override deactivate(): void {
    this.bills.toPay = null;
  }
}
