import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type BillCategoriesService from '../../../services/bill-categories';
import type { BillCategory } from '../../../services/bill-categories';
import type BillsService from '../../../services/bills';
import type ContactsService from '../../../services/contacts';
import type FundsService from '../../../services/funds';
import type MembersService from '../../../services/members';
import type EntriesService from '../../../services/entries';
import type SessionService from '../../../services/session';
import { fundOf } from '../../../utils/funds';
import type { ExpensesModel } from '../expenses';

type Person = { id: string; name: string };

export interface ExpensesBillsModel extends ExpensesModel {
  /** The home's bills, for the owner's and managers' Add a bill (B10). */
  categories: BillCategory[];
  /** Who may have paid a bill: the members, or the home fund's holders. */
  members: Person[];
  holders: Person[];
  /** Whom a bill may have been paid to (FR-111). */
  contacts: Person[];
}

/**
 * The Bills tab (Phase 5, B12): the month's bills the home owes, and its
 * entries for the bills paid on the spot; for the owner's and managers' Add
 * a bill, the home's bills, members, home fund holders and contacts.
 */
export default class AuthenticatedExpensesBillsRoute extends Route {
  @service('bill-categories') declare billCategories: BillCategoriesService;
  @service declare bills: BillsService;
  @service declare contacts: ContactsService;
  @service declare entries: EntriesService;
  @service declare funds: FundsService;
  @service declare members: MembersService;
  @service declare session: SessionService;

  async model(): Promise<ExpensesBillsModel> {
    const expenses = this.modelFor('authenticated.expenses') as ExpensesModel;
    await Promise.all([
      this.bills.openMonth(expenses.month),
      this.entries.openMonth(expenses.month),
    ]);
    if (!this.session.isOwnerOrManager) {
      return {
        ...expenses,
        categories: [],
        members: [],
        holders: [],
        contacts: [],
      };
    }
    const [categories, members, funds, contacts] = await Promise.all([
      this.billCategories.list(),
      this.members.current(),
      this.funds.listForExpenses(expenses.month),
      this.contacts.list(),
    ]);
    const holders = fundOf(funds, 'home')?.holders ?? [];
    return {
      ...expenses,
      categories,
      members,
      holders: holders.map(({ id, name }) => ({ id, name })),
      contacts: contacts.map(({ id, name }) => ({ id, name })),
    };
  }
}
