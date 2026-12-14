import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** Money recorded in the home (`EntryOut`): groceries in group 2. */
export type Entry = Schemas['EntryOut'];
/** A month's entries, the months to choose and its confirmed total (B6). */
export type EntriesMonth = Schemas['EntriesOut'];
/** Groceries bought, as the form sends them. */
export type GroceryFields = Schemas['GroceryIn'];

const ENTRY: Records = { resource: 'entry' };

/**
 * A month's entries (its 1st), or this month's with none given: a record
 * per entry, and the month, months and total as the answer's meta (B6).
 */
export function getEntries(month?: string) {
  return readRequest(month ? `entries?month=${month}` : 'entries', {
    ...ENTRY,
    list: 'entries',
  });
}

/** Record groceries (B1, B2): the answer is cached as an entry. */
export function saveGroceries(fields: GroceryFields) {
  return saveRequest('POST', 'entries/groceries', fields, ENTRY);
}
