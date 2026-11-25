import Route from '@ember/routing/route';
import { service } from '@ember/service';
import type ContactsService from '../../services/contacts';
import type { Contact, PublicContact } from '../../services/contacts';
import type SessionService from '../../services/session';

export interface ContactsModel {
  current: Array<Contact | PublicContact>;
  past: Contact[] | null;
  canChange: boolean;
}

/**
 * Contacts: every member sees the names and phones of current contacts; the
 * owner and managers also see past ones, and change them (FR-112).
 */
export default class AuthenticatedContactsRoute extends Route {
  @service declare contacts: ContactsService;
  @service declare session: SessionService;

  async model(): Promise<ContactsModel> {
    const canChange = this.session.isOwnerOrManager;
    const [current, past] = await Promise.all([
      this.contacts.list('current'),
      canChange ? this.contacts.list('past') : Promise.resolve(null),
    ]);
    return { current, past: past as Contact[] | null, canChange };
  }
}
