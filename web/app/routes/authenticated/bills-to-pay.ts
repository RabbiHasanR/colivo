import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type BillsService from '../../services/bills';
import type ContactsService from '../../services/contacts';

export interface BillsToPayModel {
  /** Whom a bill may be paid to: read only for a holder, who marks it paid. */
  contacts: Array<{ id: string; name: string }>;
}

/** Bills to pay (Phase 5, B13), a month at a time: this month unless asked. */
export default class AuthenticatedBillsToPayRoute extends Route {
  @service declare bills: BillsService;
  @service declare contacts: ContactsService;

  queryParams = { month: { refreshModel: true } };

  async model({ month }: { month?: string | null }): Promise<BillsToPayModel> {
    await this.bills.readToPay(month ?? undefined);
    if (!this.bills.toPay?.can_pay) return { contacts: [] };
    const contacts = await this.contacts.list();
    return { contacts: contacts.map(({ id, name }) => ({ id, name })) };
  }

  /** Bills to pay is on screen only while it is open. */
  override deactivate(): void {
    this.bills.toPay = null;
  }
}
