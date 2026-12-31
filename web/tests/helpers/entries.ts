import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';
import { GROCERY_FUND, HOME_FUND } from './funds';

/** Typed API bodies for groceries (Phase 4, group 2), shared by web tests. */
type Schemas = components['schemas'];
export type Entry = Schemas['EntryOut'];
/** A save's answer: the entry, the funds it changed and what its month spent. */
export type SavedEntry = Schemas['SavedEntryOut'];
/** The entry as a test gives it: the changed funds only when it says so. */
type Saved = Entry & Partial<SavedEntry>;
export type EntriesMonth = Schemas['EntriesOut'];
export type MonthSummary = Schemas['SummaryOut'];
export type MovesMonth = Schemas['MovesOut'];
type EntryRow = Schemas['EntryRowOut'];
export type GroceryFields = Schemas['GroceryIn'];
export type FundInFields = Schemas['FundInIn'];
export type RejectFields = Schemas['RejectIn'];
export type GiveFields = Schemas['GiveIn'];
export type HandoverFields = Schemas['HandoverIn'];
export type ReturnFields = Schemas['ReturnIn'];
export type RefundFields = Schemas['RefundIn'];

/** Maruf's membership, as the owner sees him on an entry. */
export const MARUF = {
  id: '01a1fd00-0000-7000-8000-0000000003b1',
  name: 'Maruf',
};
export const HIJAM = {
  id: '01a1fd00-0000-7000-8000-0000000003b2',
  name: 'Hijam Shusil',
};
/** The logged-in person's membership (`me()` in accounts.ts). */
export const ME_ID = '01a1fd00-0000-7000-8000-000000000002';
export const ENTRY_ID = '01a1fd00-0000-7000-8000-0000000e0001';
/** The first file `uploadsApi` uploads. */
export const RECEIPT_ID = '01a1fd00-0000-7000-8000-0000000f0000';

/** Maruf's ৳450 of groceries on 12 Dec, waiting, with any field changed. */
export function entry(fields: Partial<Entry> = {}): Entry {
  return {
    id: ENTRY_ID,
    kind: 'grocery',
    occurred_on: '2026-12-12',
    amount: '450.00',
    pocket_part: '450.00',
    shared_part: '0.00',
    shared_from: null,
    fund: null,
    to_fund: null,
    member: MARUF,
    holder: null,
    note: 'Potatoes, onions, eggs',
    lines: [],
    receipt_id: RECEIPT_ID,
    status: 'waiting',
    created_by: 'Maruf',
    created_by_role: 'member',
    created_at: '2026-12-12T15:02:00Z',
    updated_at: '2026-12-12T15:02:00Z',
    decided_by: null,
    decided_at: null,
    reject_reason: null,
    reject_note: null,
    delete_reason: null,
    delete_note: null,
    paid_for: null,
    method: null,
    transaction_ref: null,
    bill_category: null,
    bill_name: fields.bill?.name ?? fields.bill_category?.name ?? null,
    bill: null,
    paid_to: null,
    original_id: null,
    original_kind: null,
    returned: null,
    taken: null,
    taken_receipt_id: null,
    return_reason: null,
    money_back: '0.00',
    waiting_for: null,
    can_confirm: false,
    can_withdraw: false,
    can_edit: false,
    can_delete: false,
    can_return: false,
    can_correct: false,
    pending_correction: null,
    split: null,
    previous_amount: null,
    replaced_by: null,
    cant_change: null,
    ...fields,
  };
}

/** Maruf's ৳450 of groceries on 12 Dec as the form sends them. */
export function groceries(fields: Partial<GroceryFields> = {}): GroceryFields {
  return {
    id: ENTRY_ID,
    occurred_on: '2026-12-12',
    amount: '450',
    items: 'Potatoes, onions, eggs',
    receipt_id: RECEIPT_ID,
    paid_from: 'pocket',
    with_pocket: false,
    ...fields,
  };
}

/** Maruf's ৳1,000 put in the grocery fund on 12 Dec, waiting for Hijam. */
export function fundInEntry(fields: Partial<Entry> = {}): Entry {
  return entry({
    kind: 'fund_in',
    amount: '1000.00',
    pocket_part: '1000.00',
    fund: GROCERY_FUND,
    holder: HIJAM,
    note: null,
    money_back: null,
    waiting_for: HIJAM,
    ...fields,
  });
}

/** Hijam's ৳500 of grocery money given to Maruf on 12 Dec, waiting for him. */
export function giveEntry(fields: Partial<Entry> = {}): Entry {
  return entry({
    kind: 'give',
    amount: '500.00',
    pocket_part: '0.00',
    shared_part: '500.00',
    shared_from: 'held',
    fund: GROCERY_FUND,
    holder: HIJAM,
    note: null,
    receipt_id: null,
    created_by: HIJAM.name,
    created_by_role: 'manager',
    money_back: null,
    waiting_for: MARUF,
    ...fields,
  });
}

/** Maruf hands Hijam ৳1,000 of the home fund on 12 Dec, waiting for Hijam. */
export function handoverEntry(fields: Partial<Entry> = {}): Entry {
  return entry({
    kind: 'handover',
    amount: '1000.00',
    pocket_part: '0.00',
    shared_part: '1000.00',
    shared_from: 'held',
    fund: HOME_FUND,
    holder: HIJAM,
    note: null,
    receipt_id: null,
    money_back: null,
    waiting_for: HIJAM,
    ...fields,
  });
}

/** What a month spent: on groceries, and on bills if `bills` has some. */
export function spent(groceries: string, bills = '0.00'): Schemas['SpentOut'] {
  const total = (Number(groceries) + Number(bills)).toFixed(2);
  return { total, groceries, bills };
}

/** December 2026's expenses, all on one page: none, unless `fields` has some. */
export function entriesMonth(fields: Partial<EntriesMonth> = {}): EntriesMonth {
  return {
    month: '2026-12-01',
    entries: [],
    next_cursor: null,
    spent: null,
    ...fields,
  };
}

/** December 2026's cards: nothing spent or to pay, unless `fields` says so. */
export function monthSummary(fields: Partial<MonthSummary> = {}): MonthSummary {
  return {
    month: '2026-12-01',
    spent: spent('0.00'),
    to_pay: { total: '0.00', count: 0 },
    payers: [],
    funds: [],
    ...fields,
  };
}

/** December 2026's money that moved: none, unless `fields` gives some. */
export function movesMonth(fields: Partial<MovesMonth> = {}): MovesMonth {
  return {
    month: '2026-12-01',
    entries: [],
    next_cursor: null,
    people: [],
    totals: [],
    ...fields,
  };
}

export type MemberSpendable = Schemas['MemberSpendableOut'];
export type WhoCanPay = Schemas['WhoCanPayOut'];
type FundCash = Schemas['FundCashOut'];

/** The funds every home starts with, as Paid from lists them. */
const STARTING_FUNDS = [GROCERY_FUND, HOME_FUND];

/** What someone can spend of a fund: held, given to them, or both. */
export function cashOf(
  { id }: { id: string },
  { held = '0.00', given = '0.00' }: { held?: string; given?: string },
): FundCash {
  return { fund_id: id, held, given };
}

/** What someone can spend now (B60; Phase 5, B147): nothing, unless `cash`. */
export function spends(
  { id, name }: { id: string; name: string },
  ...cash: FundCash[]
): MemberSpendable {
  return { id, name, cash };
}

/** Who can pay, and the open funds: the starting two, unless given. */
export function whoCanPay(
  members: MemberSpendable[] = [],
  funds: WhoCanPay['funds'] = STARTING_FUNDS,
): WhoCanPay {
  return { funds, members };
}

/** What an entry's payer can spend on it (B41), of the starting two funds. */
export function spendable(...cash: FundCash[]): Schemas['SpendableOut'] {
  return { funds: STARTING_FUNDS, cash };
}

const answer = (data: unknown, status = 200) =>
  HttpResponse.json({ success: true, message: 'Entries', data }, { status });

/** A save's answer: no fund or month's spent changed, unless `saved` says so. */
const savedAnswer = (saved: Saved, status = 200) => {
  const data: SavedEntry = {
    funds: null,
    totals: null,
    spent: null,
    to_pay: null,
    ...saved,
  };
  return answer(data, status);
};

/** What a list sends of an entry: only what its row needs (Phase 5, B75). */
const ROW_FIELDS = Object.keys({
  id: true,
  kind: true,
  occurred_on: true,
  amount: true,
  pocket_part: true,
  shared_from: true,
  fund: true,
  to_fund: true,
  member: true,
  holder: true,
  note: true,
  lines: true,
  status: true,
  created_by: true,
  updated_at: true,
  reject_reason: true,
  reject_note: true,
  paid_for: true,
  bill_category: true,
  bill_name: true,
  bill: true,
  original_id: true,
  money_back: true,
  waiting_for: true,
  can_confirm: true,
  can_withdraw: true,
  pending_correction: true,
  split: true,
} satisfies Record<keyof EntryRow, true>);

/** A month's list as the API sends it: rows, not whole entries. */
export function asRows<M extends { entries: EntryRow[] }>(month: M): M {
  const row = (each: EntryRow) =>
    Object.fromEntries(
      Object.entries(each).filter(([field]) => ROW_FIELDS.includes(field)),
    ) as EntryRow;
  return { ...month, entries: month.entries.map(row) };
}

/** `GET /entries` answering `month`, whichever month is asked for. */
export function entriesApi(month: EntriesMonth = entriesMonth()) {
  return http.get('*/api/v1/entries', () => answer(asRows(month)));
}

/** `GET /entries/summary` answering `fields`, whatever is asked for. */
export function summaryApi(fields: Partial<MonthSummary> = {}) {
  return http.get('*/api/v1/entries/summary', () =>
    answer(monthSummary(fields)),
  );
}

/** `GET /entries/spendable` answering `whoCanPay(members, funds)`. */
export function spendableApi(...given: Parameters<typeof whoCanPay>) {
  return http.get('*/api/v1/entries/spendable', () =>
    answer(whoCanPay(...given)),
  );
}

/** `GET /entries/moves` answering `month`, whichever month is asked for. */
export function movesApi(month: MovesMonth = movesMonth()) {
  return http.get('*/api/v1/entries/moves', () => answer(asRows(month)));
}

/** `GET /entries/waiting` answering `entries`. */
export function waitingEntriesApi(entries: Entry[] = []) {
  return http.get('*/api/v1/entries/waiting', () => answer(entries));
}

/** `GET /entries/updates` answering `entries` (B44). */
export function entryUpdatesApi(entries: Entry[] = []) {
  return http.get('*/api/v1/entries/updates', () => answer(entries));
}

/**
 * `POST /entries/groceries` answering 201 with `saved(fields)`; each body
 * sent goes into `sent`.
 */
export function saveGroceriesApi(
  saved: (fields: GroceryFields) => Saved,
  sent: GroceryFields[] = [],
) {
  return http.post('*/api/v1/entries/groceries', async ({ request }) => {
    const fields = (await request.json()) as GroceryFields;
    sent.push(fields);
    return savedAnswer(saved(fields), 201);
  });
}

/**
 * `POST /entries/:id/confirm`, `/reject` and `/withdraw` answering `decided`;
 * each reject's body goes into `rejected`.
 */
export function decideEntryApi(decided: Saved, rejected: RejectFields[] = []) {
  return http.post(
    '*/api/v1/entries/:id/:decision',
    async ({ params, request }) => {
      if (params['decision'] === 'reject') {
        rejected.push((await request.json()) as RejectFields);
      }
      return savedAnswer(decided);
    },
  );
}

/**
 * `POST /entries/fund-in` answering 201 with `saved(fields)`; each body
 * sent goes into `sent`.
 */
export function saveFundInApi(
  saved: (fields: FundInFields) => Saved,
  sent: FundInFields[] = [],
) {
  return http.post('*/api/v1/entries/fund-in', async ({ request }) => {
    const fields = (await request.json()) as FundInFields;
    sent.push(fields);
    return savedAnswer(saved(fields), 201);
  });
}

/**
 * `POST /entries/give` answering 201 with `saved(fields)`; each body sent
 * goes into `sent`.
 */
export function saveGiveApi(
  saved: (fields: GiveFields) => Saved,
  sent: GiveFields[] = [],
) {
  return http.post('*/api/v1/entries/give', async ({ request }) => {
    const fields = (await request.json()) as GiveFields;
    sent.push(fields);
    return savedAnswer(saved(fields), 201);
  });
}

/**
 * `POST /entries/handover` answering 201 with `saved(fields)`; each body
 * sent goes into `sent`.
 */
export function saveHandoverApi(
  saved: (fields: HandoverFields) => Saved,
  sent: HandoverFields[] = [],
) {
  return http.post('*/api/v1/entries/handover', async ({ request }) => {
    const fields = (await request.json()) as HandoverFields;
    sent.push(fields);
    return savedAnswer(saved(fields), 201);
  });
}

export type GroceryEditFields = Schemas['GroceryEditIn'];
export type FundInEditFields = Schemas['FundInEditIn'];
export type BillPaymentEditFields = Schemas['BillPaymentEditIn'];
/** Any edit's body: groceries, money put in or a bill paid. */
export type EditFields =
  GroceryEditFields | FundInEditFields | BillPaymentEditFields;
export type DeleteFields = Schemas['DeleteIn'];
export type History = Schemas['HistoryOut'];

/** Maruf's ৳450 of 12 Dec as the edit form sends them, with any change. */
export function groceryEdit(
  fields: Partial<GroceryEditFields> = {},
): GroceryEditFields {
  return {
    kind: 'grocery',
    occurred_on: '2026-12-12',
    amount: '450',
    items: 'Potatoes, onions, eggs',
    receipt_id: RECEIPT_ID,
    paid_from: 'pocket',
    with_pocket: false,
    ...fields,
  };
}

/** A history row: Maruf created it on 12 Dec at 8:40 pm, with any change. */
export function historyRow(fields: Partial<History> = {}): History {
  return {
    at: '2026-12-12T14:40:00Z',
    by: 'Maruf',
    action: 'created',
    changes: [],
    reason: null,
    note: null,
    ...fields,
  };
}

/** `GET /entries/:id` of `read`'s id only (not `/entries/waiting`). */
export function entryApi(read: Entry) {
  return http.get(`*/api/v1/entries/${read.id}`, () => answer(read));
}

export type ConfirmFields = Schemas['ConfirmEntryIn'];
/** The API's words for groceries edited since they were seen (B77). */
export const EDITED_SINCE =
  'This entry was edited after you opened it. Check it, then confirm.';

/**
 * Maruf's ৳450, edited to ৳5,000 since: `GET /entries/:id` answers them as
 * they are now, and `POST /entries/:id/confirm` confirms only that version
 * (B77); each version sent goes into `sent`.
 */
export function editedSinceApi(sent: ConfirmFields[] = []) {
  const now = entry({
    amount: '5000.00',
    pocket_part: '5000.00',
    updated_at: '2026-12-12T16:30:00Z',
    can_confirm: true,
  });
  return [
    entryApi(now),
    http.post('*/api/v1/entries/:id/confirm', async ({ request }) => {
      const seen = (await request.json()) as ConfirmFields;
      sent.push(seen);
      if (seen.updated_at !== now.updated_at) {
        return HttpResponse.json(
          { success: false, message: EDITED_SINCE, errors: [EDITED_SINCE] },
          { status: 409 },
        );
      }
      return savedAnswer({ ...now, status: 'confirmed', can_confirm: false });
    }),
  ];
}

/** `PUT /entries/:id` answering `edited`; each body sent goes into `sent`. */
export function editEntryApi(edited: Saved, sent: EditFields[] = []) {
  return http.put('*/api/v1/entries/:id', async ({ request }) => {
    sent.push((await request.json()) as EditFields);
    return savedAnswer(edited);
  });
}

/**
 * `POST /entries/:id/delete` answering `deleted`; each body sent goes into
 * `sent`.
 */
export function deleteEntryApi(deleted: Saved, sent: DeleteFields[] = []) {
  return http.post('*/api/v1/entries/:id/delete', async ({ request }) => {
    sent.push((await request.json()) as DeleteFields);
    return savedAnswer(deleted);
  });
}

export const RETURN_ID = '01a1fd00-0000-7000-8000-0000000e0e01';

/**
 * Maruf's return of ৳800 of the entry for a ৳350 plug on 14 Dec, ৳450
 * back, Wrong item, waiting, with any field changed.
 */
export function returnEntry(fields: Partial<Entry> = {}): Entry {
  return entry({
    id: RETURN_ID,
    kind: 'return',
    original_id: ENTRY_ID,
    original_kind: 'grocery',
    occurred_on: '2026-12-14',
    amount: '450.00',
    pocket_part: '450.00',
    note: 'Plug, 2-pin',
    receipt_id: '01a1fd00-0000-7000-8000-0000000f0e01',
    returned: '800.00',
    taken: '350.00',
    taken_receipt_id: '01a1fd00-0000-7000-8000-0000000f0e02',
    return_reason: 'wrong_item',
    money_back: null,
    created_at: '2026-12-14T10:00:00Z',
    updated_at: '2026-12-14T10:00:00Z',
    ...fields,
  });
}

/**
 * `POST /entries/:id/returns` answering 201 with `saved(fields)`; each body
 * sent goes into `sent`.
 */
export function saveReturnApi(
  saved: (fields: ReturnFields) => Saved,
  sent: ReturnFields[] = [],
) {
  return http.post('*/api/v1/entries/:id/returns', async ({ request }) => {
    const fields = (await request.json()) as ReturnFields;
    sent.push(fields);
    return savedAnswer(saved(fields), 201);
  });
}

export type GroceryCorrection = Schemas['GroceryCorrectionIn'];
export type FundInCorrection = Schemas['FundInCorrectionIn'];
export type BillCorrection = Schemas['BillCorrectionIn'];
/** Any correction's body: groceries, money put in or a bill paid. */
export type CorrectionFields =
  GroceryCorrection | FundInCorrection | BillCorrection;

export const CORRECTION_ID = '01a1fd00-0000-7000-8000-0000000e0c01';

/**
 * Maruf's correction of his ৳340 of eggs and bread to ৳430, waiting, with
 * any field changed.
 */
export function correctionEntry(fields: Partial<Entry> = {}): Entry {
  return entry({
    id: CORRECTION_ID,
    original_id: ENTRY_ID,
    original_kind: 'grocery',
    amount: '430.00',
    pocket_part: '430.00',
    previous_amount: '340.00',
    note: 'Eggs, bread',
    ...fields,
  });
}

/**
 * `POST /entries/:id/corrections` answering 201 with `saved(fields)`; each
 * body sent goes into `sent`.
 */
export function correctEntryApi(
  saved: (fields: CorrectionFields) => Saved,
  sent: CorrectionFields[] = [],
) {
  return http.post('*/api/v1/entries/:id/corrections', async ({ request }) => {
    const fields = (await request.json()) as CorrectionFields;
    sent.push(fields);
    return savedAnswer(saved(fields), 201);
  });
}

export const REFUND_ID = '01a1fd00-0000-7000-8000-0000000e0d01';

/**
 * Rabbi's refund of ৳2,000 to Hijam by bKash on 12 Dec, from the home fund
 * cash he holds, waiting for Hijam, with any field changed.
 */
export function refundEntry(fields: Partial<Entry> = {}): Entry {
  return entry({
    id: REFUND_ID,
    kind: 'refund',
    amount: '2000.00',
    pocket_part: '0.00',
    shared_part: '2000.00',
    shared_from: 'held',
    fund: HOME_FUND,
    member: HIJAM,
    holder: { id: ME_ID, name: 'Rabbi Hasan' },
    note: null,
    method: 'bkash',
    created_by: 'Rabbi Hasan',
    created_by_role: 'owner',
    waiting_for: HIJAM,
    ...fields,
  });
}

/**
 * `POST /entries/refund` answering 201 with `saved(fields)`; each body sent
 * goes into `sent`.
 */
export function saveRefundApi(
  saved: (fields: RefundFields) => Saved,
  sent: RefundFields[] = [],
) {
  return http.post('*/api/v1/entries/refund', async ({ request }) => {
    const fields = (await request.json()) as RefundFields;
    sent.push(fields);
    return savedAnswer(saved(fields), 201);
  });
}
