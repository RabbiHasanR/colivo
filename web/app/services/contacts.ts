import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  addContact,
  addContactDocument,
  contactsSummary,
  endContact,
  listContacts,
  removeContactDocument,
  setContactPhoto,
  updateContact,
  type Contact,
  type ContactChanges,
  type ContactFields,
  type ContactsSummary,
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

  /** For the sidebar's Contacts card: who is current, and how many left. */
  @tracked summary: {
    current: ContactsSummary['current'];
    pastCount: number;
  } | null = null;

  /**
   * Read the sidebar card again, in one request (B64). The API gives the
   * past count only to the owner and managers.
   */
  async loadSummary(): Promise<void> {
    const { content } =
      await this.store.request<Doc<ContactsSummary>>(contactsSummary());
    this.summary = {
      current: content.data.current,
      pastCount: content.data.past_count ?? 0,
    };
  }

  async list(
    status: 'current' | 'past' = 'current',
  ): Promise<Array<Contact | PublicContact>> {
    const { content } = await this.store.request<
      Doc<Array<Contact | PublicContact>>
    >(listContacts(status));
    return content.data;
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

  async addDocument(id: string, attachmentId: string): Promise<Contact> {
    const { content } = await this.store.request<Doc<Contact>>(
      addContactDocument(id, attachmentId),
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

  /**
   * The sidebar card and the bills' "Paid to" (names, "(left)") come from
   * contacts: they are read again when next shown.
   */
  private contactsChanged(): void {
    this.store.markStale('contacts-summary');
    this.store.markStale('bill');
  }
}

declare module '@ember/service' {
  interface Registry {
    contacts: ContactsService;
  }
}
