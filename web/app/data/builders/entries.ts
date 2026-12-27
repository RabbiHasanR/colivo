import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** Money recorded in the home (`EntryOut`): groceries in group 2. */
export type Entry = Schemas['EntryOut'];
/** An entry in a month's list: what its row shows (Phase 5, B75). */
export type EntryRow = Schemas['EntryRowOut'];
/**
 * What a save, an edit or a decision answers (B61): the entry, the funds it
 * changed as they are now, and what each member can spend; none of the last
 * two when no fund changed.
 */
export type SavedEntry = Schemas['SavedEntryOut'];
/** A month's groceries and bills, what it spent and has to pay (B6, B74). */
export type EntriesMonth = Schemas['EntriesOut'];
/** A month's money that moved but stayed at home (Phase 5, B76). */
export type MovesMonth = Schemas['MovesOut'];
/** Groceries bought, as the form sends them. */
export type GroceryFields = Schemas['GroceryIn'];
/** Waiting groceries edited, as the form sends them (B41). */
export type GroceryEditFields = Schemas['GroceryEditIn'];
/** A waiting payment in edited, as the form sends it (Phase 5 B8). */
export type FundInEditFields = Schemas['FundInEditIn'];
export type BillPaymentEditFields = Schemas['BillPaymentEditIn'];
/** Why groceries are deleted, and an optional note (B42). */
export type DeleteFields = Schemas['DeleteIn'];
/** Money put in a fund, as the form sends it (B16, B17). */
export type FundInFields = Schemas['FundInIn'];
/** Why an entry is rejected, and an optional note (B3). */
export type RejectFields = Schemas['RejectIn'];
export type RejectReason = Schemas['RejectReason'];
export type PaidFor = Schemas['PaidFor'];
export type PaymentMethod = Schemas['PaymentMethod'];
/** Grocery money a holder gives a shopper, as the form sends it (B25). */
export type GiveFields = Schemas['GiveIn'];
/** A shopper's leftover handed back to a holder (B28). */
export type HandoverFields = Schemas['HandoverIn'];
/** A bill paid, on the spot or toward a bill the home owes (Phase 5, B11). */
export type BillPaymentFields = Schemas['BillPaymentIn'];
/** A return or exchange on a confirmed entry (Phase 5, B34). */
export type ReturnFields = Schemas['ReturnIn'];

export type RefundFields = Schemas['RefundIn'];
/** A confirmed entry corrected, by its kind (Phase 5, B39). */
export type CorrectionFields =
  | Schemas['GroceryCorrectionIn']
  | Schemas['FundInCorrectionIn']
  | Schemas['BillCorrectionIn'];
export type ReturnReason = Schemas['ReturnReason'];

const ENTRY: Records = { resource: 'entry' };

/**
 * A month's groceries and bills paid (its 1st), or this month's with none
 * given: a record per entry, and the month, what it spent and what is still
 * to pay as the answer's meta (B6; Phase 5, B74).
 */
export function getEntries(month?: string) {
  return readRequest(month ? `entries?month=${month}` : 'entries', {
    ...ENTRY,
    list: 'entries',
  });
}

/** A month's money that moved, for Funds, read as `getEntries` is (B76). */
export function getMoves(month?: string) {
  return readRequest(month ? `entries/moves?month=${month}` : 'entries/moves', {
    ...ENTRY,
    list: 'entries',
  });
}

/** Record groceries (B1, B2): the answer is cached as an entry. */
export function saveGroceries(fields: GroceryFields) {
  return saveRequest('POST', 'entries/groceries', fields, ENTRY);
}

/** Record money put in a fund (B16, B17): the answer is cached as an entry. */
export function saveFundIn(fields: FundInFields) {
  return saveRequest('POST', 'entries/fund-in', fields, ENTRY);
}

/** Give a shopper grocery money (B25): the answer is cached as an entry. */
export function saveGive(fields: GiveFields) {
  return saveRequest('POST', 'entries/give', fields, ENTRY);
}

/** Refund a member (Phase 5, B47): the answer is cached as an entry. */
export function saveRefund(fields: RefundFields) {
  return saveRequest('POST', 'entries/refund', fields, ENTRY);
}

/** Record a bill paid (Phase 5, B11, B16): the answer is cached as an entry. */
export function saveBillPayment(fields: BillPaymentFields) {
  return saveRequest('POST', 'entries/bills', fields, ENTRY);
}

/** Record a return on an entry (Phase 5, B34): cached as an entry. */
export function saveReturn(entryId: string, fields: ReturnFields) {
  return saveRequest('POST', `entries/${entryId}/returns`, fields, ENTRY);
}

/** Correct a confirmed entry (Phase 5, B39): the new version is cached. */
export function correctEntry(entryId: string, fields: CorrectionFields) {
  return saveRequest('POST', `entries/${entryId}/corrections`, fields, ENTRY);
}

/** Hand money back (B28): the answer is cached as an entry. */
export function saveHandover(fields: HandoverFields) {
  return saveRequest('POST', 'entries/handover', fields, ENTRY);
}

/**
 * The entries waiting for me to confirm, oldest first (B3): Home's Needs
 * you. Always read from the API, as members send them at any time.
 */
export function getWaitingEntries() {
  const read = readRequest('entries/waiting', ENTRY);
  return { ...read, cacheOptions: { ...read.cacheOptions, reload: true } };
}

/**
 * My entries someone else rejected or deleted, for Home's Your entries
 * (B44). Always read from the API, as anyone may decide on them at any time.
 */
export function getEntryUpdates() {
  const read = readRequest('entries/updates', ENTRY);
  return { ...read, cacheOptions: { ...read.cacheOptions, reload: true } };
}

/**
 * One entry with its history, for its page (B40). Always read from the
 * API, as anyone may decide on it at any time.
 */
export function getEntry(id: string) {
  const read = readRequest(`entries/${id}`, ENTRY);
  return { ...read, cacheOptions: { ...read.cacheOptions, reload: true } };
}

/**
 * Confirm a waiting entry (B3) as it was seen (B77): the answer updates the
 * cached entry.
 */
export function confirmEntry({ id, updated_at }: EntryRow) {
  return saveRequest('POST', `entries/${id}/confirm`, { updated_at }, ENTRY);
}

/** Reject a waiting entry with a reason (B3): it counts nowhere. */
export function rejectEntry(id: string, fields: RejectFields) {
  return saveRequest('POST', `entries/${id}/reject`, fields, ENTRY);
}

/** Withdraw my own waiting entry (B4): it counts nowhere. */
export function withdrawEntry(id: string) {
  return saveRequest('POST', `entries/${id}/withdraw`, undefined, ENTRY);
}

/**
 * Edit waiting groceries (B41), a waiting payment in (Phase 5 B8) or bill
 * paid, or send a rejected one again (B28): the answer updates the cached
 * entry.
 */
export function editEntry(
  id: string,
  fields: GroceryEditFields | FundInEditFields | BillPaymentEditFields,
) {
  return saveRequest('PUT', `entries/${id}`, fields, ENTRY);
}

/** Delete groceries with a reason (B42): they leave every total. */
export function deleteEntry(id: string, fields: DeleteFields) {
  return saveRequest('POST', `entries/${id}/delete`, fields, ENTRY);
}
