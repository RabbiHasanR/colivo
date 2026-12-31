import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';

/** Typed API bodies for bills (Phase 2), shared by web tests. */
type Schemas = components['schemas'];
export type BillCategory = Schemas['BillCategoryOut'];
type BillCategoryFields = Schemas['BillCategoryIn'];
type BillCategoryChanges = Schemas['BillCategoryPatch'];
export type PaidTo = Schemas['BillPaidToOut'];

/** A bill of "Our Flat", with any field changed: Cook, ৳2,500 every month. */
export function billCategory(fields: Partial<BillCategory> = {}): BillCategory {
  return {
    id: '01a1fd00-0000-7000-8000-0000000000d1',
    name: 'Cook',
    bill_class: 'postpaid',
    starting: null,
    split: 'equal',
    default_estimate: '2500.00',
    paid_to: null,
    removable: true,
    ...fields,
  };
}

/** Rahima Begum as a bill's Paid to. */
export const paidToRahima: PaidTo = {
  id: '01a1fd00-0000-7000-8000-0000000000c1',
  name: 'Rahima Begum',
  kind: 'cook',
  phone: '01911-223344',
  left: false,
};

export const household = billCategory({
  id: '01a1fd00-0000-7000-8000-0000000000d8',
  name: 'Household',
  bill_class: 'other',
  starting: 'household',
  default_estimate: null,
  removable: false,
});

export const landlordRent = billCategory({
  id: '01a1fd00-0000-7000-8000-0000000000d9',
  name: 'Landlord rent',
  bill_class: 'rent',
  starting: 'landlord_rent',
  split: 'by_room',
  default_estimate: null,
  removable: false,
});

/** The two bills every home starts with. */
export const startingBills = [household, landlordRent];

/**
 * `GET`, `POST`, `PATCH` and `DELETE /bill-categories` over an in-memory
 * list (copies of `bills`); `contacts` answer for a Paid to.
 */
export function billCategoriesApi(
  bills: BillCategory[] = startingBills,
  contacts: PaidTo[] = [],
) {
  const list = bills.map((each) => structuredClone(each));
  const found = (id: unknown) => list.find((each) => each.id === id);
  const paidTo = (id: string | null | undefined) =>
    contacts.find((each) => each.id === id) ?? null;
  const answer = (data: BillCategory | BillCategory[], status = 200) =>
    HttpResponse.json({ success: true, message: 'Bills', data }, { status });
  return [
    http.get('*/api/v1/bill-categories', () =>
      answer([...list].sort((a, b) => a.name.localeCompare(b.name))),
    ),
    http.post('*/api/v1/bill-categories', async ({ request }) => {
      const fields = (await request.json()) as BillCategoryFields;
      const added = billCategory({
        id: `01a1fd00-0000-7000-8000-0000000001d${list.length}`,
        name: fields.name,
        bill_class: fields.bill_class,
        split: fields.bill_class === 'rent' ? 'by_room' : 'equal',
        default_estimate:
          fields.default_estimate == null
            ? null
            : Number(fields.default_estimate).toFixed(2),
        paid_to: paidTo(fields.paid_to_contact_id),
      });
      list.push(added);
      return answer(added, 201);
    }),
    http.patch('*/api/v1/bill-categories/:id', async ({ params, request }) => {
      const changed = found(params['id']);
      if (!changed) return HttpResponse.json({}, { status: 404 });
      const fields = (await request.json()) as BillCategoryChanges;
      if (fields.name) changed.name = fields.name;
      if ('default_estimate' in fields) {
        changed.default_estimate =
          fields.default_estimate == null
            ? null
            : Number(fields.default_estimate).toFixed(2);
      }
      if ('paid_to_contact_id' in fields) {
        changed.paid_to = paidTo(fields.paid_to_contact_id);
      }
      return answer(changed);
    }),
    http.delete('*/api/v1/bill-categories/:id', ({ params }) => {
      const removed = found(params['id']);
      if (!removed) return HttpResponse.json({}, { status: 404 });
      list.splice(list.indexOf(removed), 1);
      return answer(removed);
    }),
  ];
}
