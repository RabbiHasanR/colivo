import { SkipCache } from '@warp-drive/core/types/request';
import { apiUrl } from '../config';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A contact with everything (owner and managers), or as members see it. */
export type Contact = Schemas['ContactOut'];
export type PublicContact = Schemas['ContactPublicOut'];
export type ContactFields = Schemas['ContactIn'];
export type ContactChanges = Schemas['ContactPatch'];
export type ContactKind = Schemas['HomeContactKind'];

const NO_CACHE = { [SkipCache]: true as const };

function sendJson(method: 'POST' | 'PATCH', path: string, body: unknown) {
  return {
    url: apiUrl(path),
    method,
    body: JSON.stringify(body),
    headers: new Headers({ 'Content-Type': 'application/json' }),
    cacheOptions: NO_CACHE,
  };
}

/** The home's current contacts, or its past ones (owner and managers). */
export function listContacts(status: 'current' | 'past' = 'current') {
  return {
    url: apiUrl(`contacts?status=${status}`),
    method: 'GET' as const,
    cacheOptions: NO_CACHE,
  };
}

/** Add a contact (not the landlord). */
export function addContact(fields: ContactFields) {
  return sendJson('POST', 'contacts', fields);
}

/** Change a contact; phones and emails are replaced. */
export function updateContact(id: string, changes: ContactChanges) {
  return sendJson('PATCH', `contacts/${id}`, changes);
}

/** Mark a contact as left from a date. */
export function endContact(id: string, endedOn: string) {
  return sendJson('POST', `contacts/${id}/end`, { ended_on: endedOn });
}
