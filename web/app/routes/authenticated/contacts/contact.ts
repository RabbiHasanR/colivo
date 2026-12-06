import Route from '@ember/routing/route';
import type RouterService from '@ember/routing/router-service';
import { service } from '@ember/service';
import type ContactsService from '../../../services/contacts';
import type { Contact, PublicContact } from '../../../services/contacts';
import type { ContactsModel } from '../contacts';

export interface ContactModel {
  /** None for someone who isn't there: then Contacts is shown. */
  contact: Contact | PublicContact | null;
  canChange: boolean;
}

/**
 * One contact (B139). A current one is in the list `contacts` read: no request,
 * unless it was kept so long that its photo links have ended. Otherwise the
 * owner and managers get one who left, from the past ones by the cache's rule.
 */
export default class AuthenticatedContactsContactRoute extends Route {
  @service declare contacts: ContactsService;
  @service declare router: RouterService;

  async model({ contact_id }: { contact_id: string }): Promise<ContactModel> {
    const { current, canChange } = this.modelFor(
      'authenticated.contacts',
    ) as ContactsModel;
    await this.contacts.renewPhotoLinks();
    const withId = (each: { id: string }) => each.id === contact_id;
    const contact =
      current.find(withId) ??
      (canChange ? (await this.contacts.list('past')).find(withId) : null) ??
      null;
    if (!contact) this.router.replaceWith('authenticated.contacts');
    return { contact, canChange };
  }
}
