import Service, { service } from '@ember/service';
import {
  addContact,
  addContactDocuments,
  endContact,
  listContacts,
  reactivateContact,
  removeContactDocument,
  setContactPhoto,
  updateContact,
  type Contact,
  type ContactChanges,
  type ContactFields,
  type PublicContact,
} from '../data/builders/contacts';
import type { Doc } from '../data/builders/request';
import type Store from './store';

// For components, which don't import the data layer.
export type {
  Contact,
  ContactChanges,
  ContactDocument,
  ContactFields,
  ContactKind,
  PublicContact,
} from '../data/builders/contacts';

/** The home's contacts (Phase 2). */
export default class ContactsService extends Service {
  @service declare store: Store;

  async list(
    status: 'current' | 'past' = 'current',
  ): Promise<Array<Contact | PublicContact>> {
    const { content } = await this.store.request<
      Doc<Array<Contact | PublicContact>>
    >(listContacts(status));
    return content.data;
  }

  /** Before a contact's photo shows: renew its link if it has ended (B100). */
  renewPhotoLinks(status: 'current' | 'past' = 'current'): Promise<void> {
    return this.store.renewIfOld(listContacts(status));
  }

  /** Whose edit form opens with their page, if Edit in the table was pressed. */
  private editingNext: string | null = null;

  /** Open a contact's edit form when their page next opens (B140). */
  editNext(id: string): void {
    this.editingNext = id;
  }

  /** Whether their form opens now; only once. */
  takeEditing(id: string): boolean {
    const editing = this.editingNext === id;
    this.editingNext = null;
    return editing;
  }

  /** A new contact shows in the cached Current list at once (B72). */
  async add(fields: ContactFields): Promise<Contact> {
    const { content } = await this.store.request<Doc<Contact>>(
      addContact(fields),
    );
    this.store.addToList(listContacts('current'), 'contact', content.data.id);
    this.contactsChanged();
    return content.data;
  }

  /** Someone new was saved with an expense or a bill: they are listed next (B101). */
  addedWith(fields: object): void {
    if ('new_paid_to' in fields) this.store.markStale('contact');
  }

  async update(id: string, changes: ContactChanges): Promise<Contact> {
    const { content } = await this.store.request<Doc<Contact>>(
      updateContact(id, changes),
    );
    this.contactsChanged();
    return content.data;
  }

  /** Set a contact's photo, or remove it with null (Phase 2). */
  async setPhoto(id: string, attachmentId: string | null): Promise<Contact> {
    const { content } = await this.store.request<Doc<Contact>>(
      setContactPhoto(id, attachmentId),
    );
    return content.data;
  }

  /** Add documents in one save (B112). */
  async addDocuments(id: string, attachmentIds: string[]): Promise<Contact> {
    const { content } = await this.store.request<Doc<Contact>>(
      addContactDocuments(id, attachmentIds),
    );
    return content.data;
  }

  async removeDocument(id: string, attachmentId: string): Promise<Contact> {
    const { content } = await this.store.request<Doc<Contact>>(
      removeContactDocument(id, attachmentId),
    );
    return content.data;
  }

  async end(id: string, endedOn: string): Promise<Contact> {
    const { content } = await this.store.request<Doc<Contact>>(
      endContact(id, endedOn),
    );
    // They move from Current to Past, wherever those lists are cached (B72).
    this.store.removeFromList(listContacts('current'), 'contact', id);
    this.store.addToList(listContacts('past'), 'contact', id);
    this.contactsChanged();
    return content.data;
  }

  /** Bring back a contact who left: they move from Past to Current (B99). */
  async reactivate(id: string): Promise<Contact> {
    const { content } = await this.store.request<Doc<Contact>>(
      reactivateContact(id),
    );
    this.store.removeFromList(listContacts('past'), 'contact', id);
    this.store.addToList(listContacts('current'), 'contact', id);
    this.contactsChanged();
    return content.data;
  }

  /**
   * The bills' "Paid to" (names, "(left)") comes from contacts: our bills
   * and the bills to pay are read again when next shown.
   */
  private contactsChanged(): void {
    this.store.markStale('bill-category');
    this.store.markStale('bills-to-pay');
  }
}

declare module '@ember/service' {
  interface Registry {
    contacts: ContactsService;
  }
}
