import Service, { service } from '@ember/service';
import { tracked } from '@glimmer/tracking';
import {
  addContact,
  addContactDocument,
  endContact,
  listContacts,
  removeContactDocument,
  setContactPhoto,
  updateContact,
  type Contact,
  type ContactChanges,
  type ContactFields,
  type PublicContact,
} from '../data/builders/contacts';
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
    current: Array<Contact | PublicContact>;
    pastCount: number;
  } | null = null;

  /**
   * Read the sidebar card's contacts again. The past count only for the
   * owner and managers (`withPast`), who may see past contacts.
   */
  async loadSummary(withPast: boolean): Promise<void> {
    const [current, past] = await Promise.all([
      this.list('current'),
      withPast ? this.list('past') : Promise.resolve([]),
    ]);
    this.summary = { current, pastCount: past.length };
  }

  async list(
    status: 'current' | 'past' = 'current',
  ): Promise<Array<Contact | PublicContact>> {
    const { content } = await this.store.request<
      Array<Contact | PublicContact>
    >(listContacts(status));
    return content;
  }

  async add(fields: ContactFields): Promise<Contact> {
    const { content } = await this.store.request<Contact>(addContact(fields));
    return content;
  }

  async update(id: string, changes: ContactChanges): Promise<Contact> {
    const { content } = await this.store.request<Contact>(
      updateContact(id, changes),
    );
    return content;
  }

  /** Set a contact's photo, or remove it with null (Phase 2). */
  async setPhoto(id: string, attachmentId: string | null): Promise<Contact> {
    const { content } = await this.store.request<Contact>(
      setContactPhoto(id, attachmentId),
    );
    return content;
  }

  async addDocument(id: string, attachmentId: string): Promise<Contact> {
    const { content } = await this.store.request<Contact>(
      addContactDocument(id, attachmentId),
    );
    return content;
  }

  async removeDocument(id: string, attachmentId: string): Promise<Contact> {
    const { content } = await this.store.request<Contact>(
      removeContactDocument(id, attachmentId),
    );
    return content;
  }

  async end(id: string, endedOn: string): Promise<Contact> {
    const { content } = await this.store.request<Contact>(
      endContact(id, endedOn),
    );
    return content;
  }
}

declare module '@ember/service' {
  interface Registry {
    contacts: ContactsService;
  }
}
