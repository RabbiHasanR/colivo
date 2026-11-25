import { SkipCache } from '@warp-drive/core/types/request';
import { apiUrl } from '../config';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A bill the home pays (`BillCategoryOut`), and what adds or changes one. */
export type Bill = Schemas['BillCategoryOut'];
export type BillFields = Schemas['BillCategoryIn'];
export type BillChanges = Schemas['BillCategoryPatch'];
export type BillClass = Schemas['BillClass'];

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

/** The home's bills, A to Z (owner and managers). */
export function listBills() {
  return {
    url: apiUrl('bill-categories'),
    method: 'GET' as const,
    cacheOptions: NO_CACHE,
  };
}

/** Add a bill: name, group, estimate every month and Paid to. */
export function addBill(fields: BillFields) {
  return sendJson('POST', 'bill-categories', fields);
}

/** Change a bill; a null estimate or Paid to clears it. */
export function updateBill(id: string, changes: BillChanges) {
  return sendJson('PATCH', `bill-categories/${id}`, changes);
}

/** Remove a bill the home added (it is archived). */
export function removeBill(id: string) {
  return {
    url: apiUrl(`bill-categories/${id}`),
    method: 'DELETE' as const,
    cacheOptions: NO_CACHE,
  };
}
