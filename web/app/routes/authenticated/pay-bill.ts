import type Controller from '@ember/controller';
import Route from '@ember/routing/route';
import type Transition from '@ember/routing/transition';
import { service } from '@ember/service';
import type BillCategoriesService from '../../services/bill-categories';
import type { BillCategory } from '../../services/bill-categories';
import type BillsService from '../../services/bills';
import type ContactsService from '../../services/contacts';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';

export interface PayBillModel {
  /** The home's funds, for the money I was given. */
  funds: Fund[];
  /** Bills paid on the spot (B25). */
  categories: BillCategory[];
  /** Whom a bill paid on the spot was paid to. */
  contacts: Array<{ id: string; name: string }>;
}

/**
 * I paid a bill (Phase 5, B24, B25): the funds, the bills to pay, the bill
 * categories and the contacts. Home's Pay › opens it on a bill.
 */
export default class AuthenticatedPayBillRoute extends Route {
  @service declare billCategories: BillCategoriesService;
  @service declare bills: BillsService;
  @service declare contacts: ContactsService;
  @service declare funds: FundsService;

  async model(): Promise<PayBillModel> {
    const [funds, categories, contacts] = await Promise.all([
      this.funds.list(),
      this.billCategories.list(),
      this.contacts.list(),
      this.bills.readToPay(),
    ]);
    return { funds, categories, contacts };
  }

  override setupController(
    controller: Controller,
    model: PayBillModel,
    transition: Transition,
  ): void {
    super.setupController(controller, model, transition);
    this.funds.show(model.funds);
  }
}
