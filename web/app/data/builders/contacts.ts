import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A contact with everything (owner and managers), or as members see it. */
export type Contact = Schemas['ContactOut'];
export type PublicContact = Schemas['ContactPublicOut'];
export type ContactFields = Schemas['ContactIn'];
export type ContactChanges = Schemas['ContactPatch'];
export type ContactKind = Schemas['HomeContactKind'];
/** A record's document: open it through its link (owner and managers). */
export type ContactDocument = Schemas['DocumentOut'];
/** The sidebar card's contacts in one answer (group 9). */
export type ContactsSummary = Schemas['ContactsSummaryOut'];

const CONTACT: Records = { resource: 'contact' };

/** The home's current contacts, or its past ones (owner and managers). */
export function listContacts(status: 'current' | 'past' = 'current') {
  return readRequest(`contacts?status=${status}`, CONTACT);
}

/** The sidebar card: current kinds and names, and the past count. */
export function contactsSummary() {
  return readRequest('contacts/summary', { resource: 'contacts-summary' });
}

/** Add a contact (not the landlord). */
export function addContact(fields: ContactFields) {
  return saveRequest('POST', 'contacts', fields, CONTACT);
}

/** Change a contact; phones and emails are replaced. */
export function updateContact(id: string, changes: ContactChanges) {
  return saveRequest('PATCH', `contacts/${id}`, changes, CONTACT);
}

/** Mark a contact as left from a date. */
export function endContact(id: string, endedOn: string) {
  return saveRequest(
    'POST',
    `contacts/${id}/end`,
    { ended_on: endedOn },
    CONTACT,
  );
}

/** Set a contact's photo (a finished upload), or remove it with null. */
export function setContactPhoto(id: string, attachmentId: string | null) {
  return saveRequest(
    'PUT',
    `contacts/${id}/photo`,
    { attachment_id: attachmentId },
    CONTACT,
  );
}

/** Add a document (a finished upload) to a contact. */
export function addContactDocument(id: string, attachmentId: string) {
  return saveRequest(
    'POST',
    `contacts/${id}/documents`,
    { attachment_id: attachmentId },
    CONTACT,
  );
}

/** Take a document off a contact; it is kept, marked removed. */
export function removeContactDocument(id: string, attachmentId: string) {
  return saveRequest(
    'DELETE',
    `contacts/${id}/documents/${attachmentId}`,
    undefined,
    CONTACT,
  );
}
