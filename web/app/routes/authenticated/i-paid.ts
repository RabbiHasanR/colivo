import type Controller from '@ember/controller';
import Route from '@ember/routing/route';
import type Transition from '@ember/routing/transition';
import { service } from '@ember/service';
import type BillCategoriesService from '../../services/bill-categories';
import type { BillCategory } from '../../services/bill-categories';
import type BillsService from '../../services/bills';
import type ContactsService from '../../services/contacts';
import type EntriesService from '../../services/entries';
import type { EntriesMonth } from '../../services/entries';
import type FundsService from '../../services/funds';
import type { Fund } from '../../services/funds';
import type MembersService from '../../services/members';
import type SessionService from '../../services/session';

export interface IPaidModel {
  /** The home's funds, for who got the money. */
  funds: Fund[];
  /** Bought by's choices on Groceries I bought: the owner and managers. */
  members: Array<{ id: string; name: string }>;
  /** This month's entries, for My recent and Groceries I bought. */
  month: EntriesMonth;
  /** A bill I paid's bills paid on the spot (Phase 5, B25). */
  categories: BillCategory[];
  /** Whom a bill paid on the spot was paid to. */
  contacts: Array<{ id: string; name: string }>;
}

/**
 * I paid (B4, B5): the funds, this month's entries and, for staff, the
 * members; for A bill I paid (Phase 5, B24), the bills to pay, the bill
 * categories and the contacts.
 */
export default class AuthenticatedIPaidRoute extends Route {
  @service declare billCategories: BillCategoriesService;
  @service declare bills: BillsService;
  @service declare contacts: ContactsService;
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  async model(): Promise<IPaidModel> {
    const [funds, month, members, categories, contacts] = await Promise.all([
      this.funds.list(),
      this.entries.thisMonth(),
      this.session.isOwnerOrManager ? this.members.current() : [],
      this.billCategories.list(),
      this.contacts.list(),
      this.bills.readToPay(),
    ]);
    return { funds, members, month, categories, contacts };
  }

  override setupController(
    controller: Controller,
    model: IPaidModel,
    transition: Transition,
  ): void {
    super.setupController(controller, model, transition);
    this.funds.show(model.funds);
  }
}
