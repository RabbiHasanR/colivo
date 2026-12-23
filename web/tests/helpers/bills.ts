import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';
import { billCategory, paidToRahima } from './bill-categories';

/** Typed API bodies for bills the home owes (Phase 5, group 3). */
type Schemas = components['schemas'];
export type Bill = Schemas['BillOut'];
export type BillPage = Schemas['BillPageOut'];
export type BillsMonth = Schemas['BillsOut'];
export type BillsToPay = Schemas['BillsToPayOut'];
export type ToPayLine = Schemas['ToPayLine'];
export type BillFields = Schemas['BillIn'];
export type BillEditFields = Schemas['BillEditIn'];
export type BillRemoveFields = Schemas['BillRemoveIn'];
export type BillPaymentFields = Schemas['BillPaymentIn'];
type SavedEntry = Schemas['SavedEntryOut'];
type Entry = Schemas['EntryOut'];

export const COOK_BILL_ID = '01a1fd00-0000-7000-8000-0000000b0001';

/** The cook's December salary, as money given names it (B23). */
export const COOK_BILL_REF: Schemas['BillRef'] = {
  id: COOK_BILL_ID,
  name: 'Cook',
  month: '2026-12-01',
  due_on: '2026-12-31',
  note: 'December salary',
};

/** The cook as a bill's category: Cook, Postpaid. */
const cook = billCategory();
export const COOK: Schemas['BillCategoryRef'] = {
  id: cook.id,
  name: cook.name,
  bill_class: 'postpaid',
};

/** The cook's ৳2,500 December salary, due 31 Dec, nothing paid yet. */
export function bill(fields: Partial<Bill> = {}): Bill {
  return {
    id: COOK_BILL_ID,
    bill_category: COOK,
    month: '2026-12-01',
    amount: '2500.00',
    due_on: '2026-12-31',
    note: 'December salary',
    paid_to: paidToRahima,
    paid: '0.00',
    waiting: '0.00',
    left: '2500.00',
    status: 'not_paid',
    created_by: 'Rabbi Hasan',
    removed_at: null,
    can_edit: true,
    ...fields,
  };
}

/** The cook's bill on its page: no payments and no history, unless given. */
export function billPage(fields: Partial<BillPage> = {}): BillPage {
  return { ...bill(), payments: [], history: [], ...fields };
}

/** December's bills: none, unless `fields` gives some. */
export function billsMonth(fields: Partial<BillsMonth> = {}): BillsMonth {
  return { month: '2026-12-01', bills: [], total: '0.00', ...fields };
}

/** Bills to pay's line for the cook's bill: ৳2,500 left. */
export function toPayLine(fields: Partial<ToPayLine> = {}): ToPayLine {
  return {
    bill_id: COOK_BILL_ID,
    bill_category: COOK,
    month: '2026-12-01',
    due_on: '2026-12-31',
    note: 'December salary',
    paid_to: paidToRahima,
    amount: '2500.00',
    estimated: false,
    ...fields,
  };
}

/** December's Bills to pay: nothing owed, nothing paid, unless given. */
export function billsToPay(fields: Partial<BillsToPay> = {}): BillsToPay {
  return {
    month: '2026-12-01',
    months: ['2026-11-01', '2026-12-01'],
    lines: [],
    earlier: [],
    by_class: [
      { bill_class: 'rent', total: '0.00' },
      { bill_class: 'prepaid', total: '0.00' },
      { bill_class: 'postpaid', total: '0.00' },
      { bill_class: 'other', total: '0.00' },
    ],
    total: '0.00',
    free_to_spend: '0.00',
    short_by: null,
    already_paid: [],
    can_pay: false,
    ...fields,
  };
}

const answer = (data: unknown, status = 200) =>
  HttpResponse.json({ success: true, message: 'Bills', data }, { status });

/** `GET /bills` answering `month`, whichever month is asked for. */
export function billsApi(month: BillsMonth = billsMonth()) {
  return http.get('*/api/v1/bills', () => answer(month));
}

/** `GET /bills/to-pay` answering `toPay`, whichever month is asked for. */
export function billsToPayApi(toPay: BillsToPay = billsToPay()) {
  return http.get('*/api/v1/bills/to-pay', () => answer(toPay));
}

/** `GET /bills/:id` answering `page`. */
export function billApi(page: BillPage = billPage()) {
  return http.get('*/api/v1/bills/:id', () => answer(page));
}

/** `POST /bills` answering 201 with `saved(fields)`; each body goes in `sent`. */
export function addBillApi(
  saved: (fields: BillFields) => Bill,
  sent: BillFields[] = [],
) {
  return http.post('*/api/v1/bills', async ({ request }) => {
    const fields = (await request.json()) as BillFields;
    sent.push(fields);
    return answer(saved(fields), 201);
  });
}

/**
 * `POST /entries/bills` answering 201 with `saved(fields)`, no fund changed
 * unless it says so; each body goes in `sent`.
 */
export function payBillApi(
  saved: (fields: BillPaymentFields) => Entry & Partial<SavedEntry>,
  sent: BillPaymentFields[] = [],
) {
  return http.post('*/api/v1/entries/bills', async ({ request }) => {
    const fields = (await request.json()) as BillPaymentFields;
    sent.push(fields);
    return answer({ funds: null, spendable_by: null, ...saved(fields) }, 201);
  });
}

/** `PUT /bills/:id` answering `saved(fields)`; each body goes in `sent`. */
export function editBillApi(
  saved: (fields: BillEditFields) => Bill,
  sent: BillEditFields[] = [],
) {
  return http.put('*/api/v1/bills/:id', async ({ request }) => {
    const fields = (await request.json()) as BillEditFields;
    sent.push(fields);
    return answer(saved(fields));
  });
}

/** `POST /bills/:id/remove` answering `removed`; each body goes in `sent`. */
export function removeBillApi(removed: Bill, sent: BillRemoveFields[] = []) {
  return http.post('*/api/v1/bills/:id/remove', async ({ request }) => {
    sent.push((await request.json()) as BillRemoveFields);
    return answer(removed);
  });
}
