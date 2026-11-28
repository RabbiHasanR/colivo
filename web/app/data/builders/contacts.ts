import { apiRequest, jsonRequest } from './request';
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

/** The home's current contacts, or its past ones (owner and managers). */
export function listContacts(status: 'current' | 'past' = 'current') {
  return apiRequest('GET', `contacts?status=${status}`);
}

/** The sidebar card: current kinds and names, and the past count. */
export function contactsSummary() {
  return apiRequest('GET', 'contacts/summary');
}

/** Add a contact (not the landlord). */
export function addContact(fields: ContactFields) {
  return jsonRequest('POST', 'contacts', fields);
}

/** Change a contact; phones and emails are replaced. */
export function updateContact(id: string, changes: ContactChanges) {
  return jsonRequest('PATCH', `contacts/${id}`, changes);
}

/** Mark a contact as left from a date. */
export function endContact(id: string, endedOn: string) {
  return jsonRequest('POST', `contacts/${id}/end`, { ended_on: endedOn });
}

/** Set a contact's photo (a finished upload), or remove it with null. */
export function setContactPhoto(id: string, attachmentId: string | null) {
  return jsonRequest('PUT', `contacts/${id}/photo`, {
    attachment_id: attachmentId,
  });
}

/** Add a document (a finished upload) to a contact. */
export function addContactDocument(id: string, attachmentId: string) {
  return jsonRequest('POST', `contacts/${id}/documents`, {
    attachment_id: attachmentId,
  });
}

/** Take a document off a contact; it is kept, marked removed. */
export function removeContactDocument(id: string, attachmentId: string) {
  return apiRequest('DELETE', `contacts/${id}/documents/${attachmentId}`);
}
