import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type BillsService from '../../../services/bills';
import type { Bill } from '../../../services/bills';
import type ContactsService from '../../../services/contacts';
import type { Contact } from '../../../services/contacts';
import type SessionService from '../../../services/session';

export interface BillsModel {
  bills: Bill[];
  /** The home's current contacts, for each bill's Paid to; none for members. */
  contacts?: Contact[];
  /** A member reads the bills; the owner and managers change them (B79). */
  readOnly: boolean;
}

/** Bills & categories, for every member. */
export default class AuthenticatedSettingsBillsRoute extends Route {
  @service declare bills: BillsService;
  @service declare contacts: ContactsService;
  @service declare session: SessionService;

  async model(): Promise<BillsModel> {
    if (!this.session.isOwnerOrManager) {
      return { bills: await this.bills.list(), readOnly: true };
    }
    const [bills, contacts] = await Promise.all([
      this.bills.list(),
      this.contacts.list('current'),
    ]);
    return { bills, contacts: contacts as Contact[], readOnly: false };
  }
}
