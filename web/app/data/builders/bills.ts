import { SkipCache } from '@warp-drive/core/types/request';
import { apiUrl } from '../config';
import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** A bill the home owes (Phase 5, 2A): the cook's salary. */
export type Bill = Schemas['BillOut'];
/** A bill on its page, with its payments and history (B18). */
export type BillPage = Schemas['BillPageOut'];
/**
 * A month's bills the home owes and the month's bills total (B12). The API no
 * longer has them: they go with the Bills tab (group 10, B52).
 */
export type BillsMonth = { month: string; bills: Bill[]; total: string };
/** What the home still owes in a month, and what it can pay it with (B13). */
export type BillsToPay = Schemas['BillsToPayOut'];
export type ToPayLine = Schemas['ToPayLine'];
/** A bill added not paid yet (B10), changed (B18) or removed (B18). */
export type BillFields = Schemas['BillIn'];
export type BillEditFields = Schemas['BillEditIn'];
export type BillRemoveFields = Schemas['BillRemoveIn'];

const BILL: Records = { resource: 'bill' };

/**
 * A month's bills (its 1st), or this month's with none given: a record per
 * bill, and the month and its total as the answer's meta (B12).
 */
export function getBills(month?: string) {
  return readRequest(month ? `bills?month=${month}` : 'bills', {
    ...BILL,
    list: 'bills',
  });
}

/**
 * Bills to pay for a month, or this month (B13). Never kept: it is worked
 * out from bills, payments and every holder's cash, like Home's summary.
 */
export function getBillsToPay(month?: string) {
  return {
    url: apiUrl(month ? `bills/to-pay?month=${month}` : 'bills/to-pay'),
    method: 'GET' as const,
    cacheOptions: { [SkipCache]: true as const },
  };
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
