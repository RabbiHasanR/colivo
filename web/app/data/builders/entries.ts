import { readRequest, saveRequest, type Records } from './request';
import type { components } from '../types/api.generated';

type Schemas = components['schemas'];
/** Money recorded in the home (`EntryOut`): groceries in group 2. */
export type Entry = Schemas['EntryOut'];
/** An entry in a month's list: what its row shows (Phase 5, B75). */
export type EntryRow = Schemas['EntryRowOut'];
/**
 * What a save, an edit or a decision answers (B61): the entry, the funds it
 * changed as they are now with what its month came to in them (B120), and
 * what its month spent; none of the funds when none changed.
 */
export type SavedEntry = Schemas['SavedEntryOut'];
/** A page of a month's groceries and bills paid (B6; Phase 5, B82). */
export type EntriesMonth = Schemas['EntriesOut'];
/** What a month spent and has to pay, and who paid something (Phase 5, B84). */
export type MonthSummary = Schemas['SummaryOut'];
/** Who can pay, and what each can spend of each fund (B60; Phase 5, B147). */
export type WhoCanPay = Schemas['WhoCanPayOut'];
/** What Add expense and the edit forms choose from (Phase 5, B107). */
export type Choices = Schemas['ChoicesOut'];
/** A month's money that moved but stayed at home (Phase 5, B76). */
export type MovesMonth = Schemas['MovesOut'];
/** What a month came to in a fund (Phase 5, B120). */
export type FundTotals = Schemas['FundTotalsOut'];
/** What one payer's expense says, which its parts say instead (B158). */
type OnePayer =
  'member_id' | 'paid_from' | 'fund_id' | 'with_pocket' | 'shared_part';
/** An expense paid by one person, or in parts (Phase 5, B157). */
type InParts<Fields extends { parts?: unknown }> =
  | Fields
  | (Omit<Fields, OnePayer | 'parts'> & {
      parts: NonNullable<Fields['parts']>;
    });
/** Groceries bought, as the form sends them. */
export type GroceryFields = InParts<Schemas['GroceryIn']>;
/** Waiting groceries edited, as the form sends them (B41). */
export type GroceryEditFields = InParts<Schemas['GroceryEditIn']>;
/** A waiting payment in edited, as the form sends it (Phase 5 B8). */
export type FundInEditFields = Schemas['FundInEditIn'];
export type BillPaymentEditFields = InParts<Schemas['BillPaymentEditIn']>;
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
export type BillPaymentFields = InParts<Schemas['BillPaymentIn']>;
/** A return or exchange on a confirmed entry (Phase 5, B34). */
export type ReturnFields = Schemas['ReturnIn'];

export type RefundFields = Schemas['RefundIn'];
/** A confirmed entry corrected, by its kind (Phase 5, B39). */
export type CorrectionFields =
  | Schemas['GroceryCorrectionIn']
  | Schemas['FundInCorrectionIn']
  | Schemas['BillCorrectionIn']
  | Schemas['PartCorrectionIn'];
export type ReturnReason = Schemas['ReturnReason'];

const ENTRY: Records = { resource: 'entry' };

/** What Expenses is asked for, as the API names it (Phase 5, B83). */
export interface ExpensesQuery {
  /** The month's 1st; this month when none is given. */
  month?: string;
  kind?: string;
  member_id?: string;
  /** 'pocket' or 'given'; or `fund`, whose held cash paid (B148). */
  source?: string;
  fund?: string;
  status?: string;
}

/** The cached reads of a tab or filter, or of a page after the first. */
export const PART_OF_MONTH = 'part-of-month';
/** The cached reads saying what a month came to in each fund (B120). */
export const FUND_TOTALS = 'fund-totals';

/** What Funds is asked for, as the API names it (Phase 5, B105). */
export interface MovesQuery {
  /** The month's 1st; this month when none is given. */
  month?: string;
  fund?: string;
  member_id?: string;
}

/** An address with what of `query` is given, and how its read is marked. */
function monthRead(
  path: string,
  query: (ExpensesQuery | MovesQuery) & { cursor?: string },
) {
  const given = Object.entries(query).filter(([, value]) => value);
  const wholeMonth = given.every(([name]) => name === 'month');
  const search = new URLSearchParams(given as Array<[string, string]>);
  return {
    path: given.length ? `${path}?${search}` : path,
    types: ['entry', ...(wholeMonth ? [] : [PART_OF_MONTH])],
  };
}

/**
 * A month's latest groceries and bills paid, or the page after `cursor`: a
 * record per entry, and as the answer's meta the month, the next cursor and,
 * on a filter's first page, what it comes to (B6; Phase 5, B82, B113).
 */
export function getEntries(query: ExpensesQuery = {}, cursor?: string) {
  const { path, types } = monthRead('entries', { ...query, cursor });
  return readRequest(path, { ...ENTRY, list: 'entries' }, types);
}

/**
 * A month's cards: a record per member who paid something, and the rest as the
 * answer's meta (Phase 5, B84). An entry changes them, so they are marked
 * stale with the entries.
 */
export function getSummary(month?: string) {
  const { path, types } = monthRead('entries/summary', { month });
  return readRequest(path, { resource: 'payer', list: 'payers' }, types);
}

/**
 * Every current member and what they can spend now, a record each, and the
 * funds as the answer's meta (Phase 5, B85, B147).
 */
export function getSpendable() {
  return readRequest('entries/spendable', {
    resource: 'spendable',
    list: 'members',
  });
}

/**
 * Whom an expense can be paid to, and our bills, with only what a drop-down
 * shows (Phase 5, B107). They are the contacts' and our bills' names, so they
 * are marked stale with them.
 */
export function getChoices() {
  return readRequest('entries/choices', { resource: 'choices' }, [
    'choices',
    'contact',
    'bill-category',
  ]);
}

/**
 * A month's money that moved, for Funds, read as `getEntries` is (B76, B104).
 * Its first page says what the month came to in each fund (B120).
 */
export function getMoves(query: MovesQuery = {}, cursor?: string) {
  const { path, types } = monthRead('entries/moves', { ...query, cursor });
  return readRequest(path, { ...ENTRY, list: 'entries' }, [
    ...types,
    FUND_TOTALS,
  ]);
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
