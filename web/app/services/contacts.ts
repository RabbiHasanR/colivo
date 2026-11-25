import Service, { service } from '@ember/service';
import {
  addContact,
  endContact,
  listContacts,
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

  async end(id: string, endedOn: string): Promise<Contact> {
    const { content } = await this.store.request<Contact>(
      endContact(id, endedOn),
    );
    return content;
  }
}
