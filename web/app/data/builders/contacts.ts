import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A contact with everything (owner and managers), or as members see it. */
export type Contact = Schemas['ContactOut'];
export type PublicContact = Schemas['ContactPublicOut'];
// The API defaults missing documents to none; openapi-typescript writes
// fields with a default as required, so they are made optional here.
export type ContactFields = Omit<Schemas['ContactIn'], 'document_ids'> &
  Partial<Pick<Schemas['ContactIn'], 'document_ids'>>;
export type ContactChanges = Schemas['ContactPatch'];
export type ContactKind = Schemas['HomeContactKind'];
/** A record's document: open it through its link (owner and managers). */
export type ContactDocument = Schemas['DocumentOut'];

const CONTACT: Records = { resource: 'contact' };

/** The home's current contacts, or its past ones (owner and managers). */
export function listContacts(status: 'current' | 'past' = 'current') {
  return readRequest(`contacts?status=${status}`, CONTACT);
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

/** Bring back a contact who left (B99). */
export function reactivateContact(id: string) {
  return saveRequest('POST', `contacts/${id}/reactivate`, undefined, CONTACT);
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

/** Add documents (finished uploads) to a contact, saved together. */
export function addContactDocuments(id: string, attachmentIds: string[]) {
  return saveRequest(
    'POST',
    `contacts/${id}/documents`,
    { attachment_ids: attachmentIds },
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
