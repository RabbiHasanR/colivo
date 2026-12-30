import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';
import { member, owner, type Member } from './members';

/** Typed API bodies for funds (Phase 4, group 3), shared by web tests. */
type Schemas = components['schemas'];
export type Fund = Schemas['FundOut'];
export type KeepersFields = Schemas['KeepersIn'];
export type FundTotals = Schemas['FundTotalsOut'];
export type InOutRow = Schemas['InOutRowOut'];

export const GROCERY_FUND_ID = '01a1fd00-0000-7000-8000-0000000f0001';
export const HOME_FUND_ID = '01a1fd00-0000-7000-8000-0000000f0002';

/** Hijam Shusil, a manager; Maruf and Shusil, members. */
export const HIJAM: Member = member({
  id: '01a1fd00-0000-7000-8000-0000000003b2',
  name: 'Hijam Shusil',
  role: 'manager',
});
export const MARUF: Member = member({
  id: '01a1fd00-0000-7000-8000-0000000003b1',
});
export const SHUSIL: Member = member({
  id: '01a1fd00-0000-7000-8000-0000000003b3',
  name: 'Shusil',
});
/** Our Flat's people, as the owner reads them. */
export const PEOPLE: Member[] = [owner, HIJAM, MARUF, SHUSIL];

/** A fund nobody keeps, holding nothing. */
const EMPTY = {
  keepers: [],
  total: '0.00',
  with_shoppers_total: '0.00',
  holders: [],
  running_low: false,
  with_shoppers: [],
  waiting: [],
};

/** Our Flat's grocery fund, empty, with any field changed. */
export function groceryFund(fields: Partial<Fund> = {}): Fund {
  return { id: GROCERY_FUND_ID, kind: 'grocery', ...EMPTY, ...fields };
}

/** Our Flat's home fund, empty, with any field changed. */
export function homeFund(fields: Partial<Fund> = {}): Fund {
  return { id: HOME_FUND_ID, kind: 'home', ...EMPTY, ...fields };
}

/** What a month came to in a fund: nothing, unless `fields` says so. */
export function fundTotals(
  fund_id: string,
  fields: Partial<FundTotals> = {},
): FundTotals {
  return {
    fund_id,
    put_in: '0.00',
    spent: '0.00',
    refunded: '0.00',
    ...fields,
  };
}

/** Someone as a fund's keeper. */
export const keeper = ({ id, name }: Member) => ({ id, name });

export type Holder = Fund['holders'][number];

/**
 * Someone holding `cash` of a fund, as a keeper unless `role` says, with
 * none of it locked in a handover (group 6).
 */
export function holder(
  { id, name }: { id: string; name: string },
  cash = '0.00',
  role: Holder['role'] = 'keeper',
): Holder {
  return {
    id,
    name,
    role,
    cash,
    locked: '0.00',
    can_spend: cash,
    handing_to: [],
  };
}

/**
 * `GET /funds` answering `funds`, and `PUT /funds/:id/keepers` answering the
 * fund with the keepers sent (named from `PEOPLE`); each body sent goes into
 * `sent`, by fund id.
 */
export function fundsApi(
  funds: Fund[] = [groceryFund(), homeFund()],
  sent: Record<string, string[]> = {},
) {
  return [
    http.get('*/api/v1/funds', () =>
      HttpResponse.json({ success: true, message: 'Funds', data: funds }),
    ),
    http.put('*/api/v1/funds/:id/keepers', async ({ params, request }) => {
      const id = String(params['id']);
      const { membership_ids } = (await request.json()) as KeepersFields;
      sent[id] = membership_ids;
      const fund = funds.find((each) => each.id === id) ?? groceryFund();
      const keepers = PEOPLE.filter((each) => membership_ids.includes(each.id))
        .map(keeper)
        .sort((a, b) => a.name.localeCompare(b.name));
      return HttpResponse.json({
        success: true,
        message: 'Fund keepers saved',
        data: { ...fund, keepers },
      });
    }),
  ];
}

export type Shopper = Fund['with_shoppers'][number];

/**
 * Someone with `left` of the grocery money given to them, none of it spent,
 * with any field changed.
 */
export function shopper(
  { id, name }: { id: string; name: string },
  left = '500.00',
  fields: Partial<Shopper> = {},
): Shopper {
  return {
    id,
    name,
    bill: null,
    given_for: null,
    not_spent: true,
    left,
    handing_back: '0.00',
    can_spend: left,
    ...fields,
  };
}

/** Maruf's ৳2,000 put in the grocery fund on 9 Dec, as Home's in and out
 * has it, with any field changed. */
export function inOutRow(fields: Partial<InOutRow> = {}): InOutRow {
  return {
    id: '01a1fd00-0000-7000-8000-0000000e0a01',
    occurred_on: '2026-12-09',
    kind: 'put_in',
    what: null,
    who: MARUF.name,
    amount: '2000.00',
    left: null,
    ...fields,
  };
}

/** `GET /funds/:id/in-out` answering `rows`, whichever fund is asked for. */
export function inOutApi(rows: InOutRow[] = []) {
  return http.get('*/api/v1/funds/:id/in-out', () =>
    HttpResponse.json({ success: true, message: 'In and out', data: rows }),
  );
}
