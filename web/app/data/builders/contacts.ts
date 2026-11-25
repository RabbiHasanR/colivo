import { apiRequest, jsonRequest } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A contact with everything (owner and managers), or as members see it. */
export type Contact = Schemas['ContactOut'];
export type PublicContact = Schemas['ContactPublicOut'];
export type ContactFields = Schemas['ContactIn'];
export type ContactChanges = Schemas['ContactPatch'];
export type ContactKind = Schemas['HomeContactKind'];

/** The home's current contacts, or its past ones (owner and managers). */
export function listContacts(status: 'current' | 'past' = 'current') {
  return apiRequest('GET', `contacts?status=${status}`);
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
