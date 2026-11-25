import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type BillsService from '../../../services/bills';
import type { Bill } from '../../../services/bills';
import type ContactsService from '../../../services/contacts';
import type { Contact } from '../../../services/contacts';

export interface BillsModel {
  bills: Bill[];
  /** The home's current contacts, for each bill's Paid to. */
  contacts: Contact[];
}

/** Settings · Bills & categories, for the owner and managers. */
export default class AuthenticatedSettingsBillsRoute extends Route {
  @service declare bills: BillsService;
  @service declare contacts: ContactsService;

  async model(): Promise<BillsModel> {
    const [bills, contacts] = await Promise.all([
      this.bills.list(),
      this.contacts.list('current'),
    ]);
    return { bills, contacts: contacts as Contact[] };
  }
}
