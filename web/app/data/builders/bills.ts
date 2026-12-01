import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A bill the home pays (`BillCategoryOut`), and what adds or changes one. */
export type Bill = Schemas['BillCategoryOut'];
export type BillFields = Schemas['BillCategoryIn'];
export type BillChanges = Schemas['BillCategoryPatch'];
export type BillClass = Schemas['BillClass'];

const BILL: Records = { resource: 'bill' };

/** The home's bills, A to Z (owner and managers). */
export function listBills() {
  return readRequest('bill-categories', BILL);
}

/** Add a bill: name, group, estimate every month and Paid to. */
export function addBill(fields: BillFields) {
  return saveRequest('POST', 'bill-categories', fields, BILL);
}

/** Change a bill; a null estimate or Paid to clears it. */
export function updateBill(id: string, changes: BillChanges) {
  return saveRequest('PATCH', `bill-categories/${id}`, changes, BILL);
}

/** Remove a bill the home added (it is archived). */
export function removeBill(id: string) {
  return saveRequest('DELETE', `bill-categories/${id}`, undefined, BILL);
}
