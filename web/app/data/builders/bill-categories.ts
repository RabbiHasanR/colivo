import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A bill the home pays (`BillCategoryOut`), and what adds or changes one. */
export type BillCategory = Schemas['BillCategoryOut'];
export type BillCategoryFields = Schemas['BillCategoryIn'];
export type BillCategoryChanges = Schemas['BillCategoryPatch'];
export type BillClass = Schemas['BillClass'];

const BILL: Records = { resource: 'bill-category' };

/** The home's bills, A to Z. */
export function listBillCategories() {
  return readRequest('bill-categories', BILL);
}

/** Add a bill: name, group, estimate every month and Paid to. */
export function addBillCategory(fields: BillCategoryFields) {
  return saveRequest('POST', 'bill-categories', fields, BILL);
}

/** Change a bill; a null estimate or Paid to clears it. */
export function updateBillCategory(id: string, changes: BillCategoryChanges) {
  return saveRequest('PATCH', `bill-categories/${id}`, changes, BILL);
}

/** Remove a bill the home added (it is archived). */
export function removeBillCategory(id: string) {
  return saveRequest('DELETE', `bill-categories/${id}`, undefined, BILL);
}
