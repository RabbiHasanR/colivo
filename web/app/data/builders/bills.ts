import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A bill the home owes (Phase 5, 2A): the cook's salary. */
export type Bill = Schemas['BillOut'];
/** A bill on its page, with its payments and history (B18). */
export type BillPage = Schemas['BillPageOut'];
/** What the home still owes in a month, and what it can pay it with (B13). */
export type BillsToPay = Schemas['BillsToPayOut'];
export type ToPayLine = Schemas['ToPayLine'];
/** A bill added not paid yet (B10), changed (B18) or removed (B18). */
export type BillFields = Schemas['BillIn'];
export type BillEditFields = Schemas['BillEditIn'];
export type BillRemoveFields = Schemas['BillRemoveIn'];

const BILL: Records = { resource: 'bill' };
/** What is left to pay in a month, named by the month. */
const TO_PAY: Records = { resource: 'bills-to-pay', id: 'month' };

/** Bills to pay for a month, or this month (B13), to choose from (B91). */
export function getBillsToPay(month?: string) {
  const path = month ? `bills/to-pay?month=${month}` : 'bills/to-pay';
  return readRequest(path, TO_PAY);
}

/**
 * The same, always read from the API: To pay shows what is owed now, and
 * anyone may have paid a bill meanwhile (B74).
 */
export function getBillsToPayAgain(month?: string) {
  const read = getBillsToPay(month);
  return { ...read, cacheOptions: { ...read.cacheOptions, reload: true } };
}

/**
 * One bill with its payments and history, for its page (B18). Always read
 * from the API, as anyone may pay toward it at any time.
 */
export function getBill(id: string) {
  const read = readRequest(`bills/${id}`, BILL);
  return { ...read, cacheOptions: { ...read.cacheOptions, reload: true } };
}

/** Add a bill not paid yet (B10): the answer is cached as a bill. */
export function addBill(fields: BillFields) {
  return saveRequest('POST', 'bills', fields, BILL);
}

/** Change a bill's amount, due date or note, with why (B18). */
export function editBill(id: string, fields: BillEditFields) {
  return saveRequest('PUT', `bills/${id}`, fields, BILL);
}

/** Remove a bill nothing was paid toward, with why (B18). */
export function removeBill(id: string, fields: BillRemoveFields) {
  return saveRequest('POST', `bills/${id}/remove`, fields, BILL);
}
