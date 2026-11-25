import { apiRequest, jsonRequest } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A bill the home pays (`BillCategoryOut`), and what adds or changes one. */
export type Bill = Schemas['BillCategoryOut'];
export type BillFields = Schemas['BillCategoryIn'];
export type BillChanges = Schemas['BillCategoryPatch'];
export type BillClass = Schemas['BillClass'];

/** The home's bills, A to Z (owner and managers). */
export function listBills() {
  return apiRequest('GET', 'bill-categories');
}

/** Add a bill: name, group, estimate every month and Paid to. */
export function addBill(fields: BillFields) {
  return jsonRequest('POST', 'bill-categories', fields);
}

/** Change a bill; a null estimate or Paid to clears it. */
export function updateBill(id: string, changes: BillChanges) {
  return jsonRequest('PATCH', `bill-categories/${id}`, changes);
}

/** Remove a bill the home added (it is archived). */
export function removeBill(id: string) {
  return apiRequest('DELETE', `bill-categories/${id}`);
}
