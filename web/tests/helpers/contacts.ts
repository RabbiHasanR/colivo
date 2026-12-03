import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';
import { documentFrom, uploadLog, viewUrl, type UploadLog } from './files';

/** Typed API bodies for the home's contacts (Phase 2), shared by web tests. */
type Schemas = components['schemas'];
export type Contact = Schemas['ContactOut'];
export type PublicContact = Schemas['ContactPublicOut'];
export type ContactMethod = Schemas['ContactMethodOut'];
type ContactFields = Schemas['ContactIn'];
type ContactChanges = Schemas['ContactPatch'];
type HomeDetails = Schemas['HomeDetailsOut'];
type PublicHome = Schemas['HomeDetailsPublicOut'];
export type Rent = Schemas['RentOut'];
type RentChange = Schemas['RentChangeIn'];

/** A phone as the API sends it: E.164, and as shown (national). */
export function phone(
  value: string,
  shown: string,
  fields: Partial<ContactMethod> = {},
): ContactMethod {
  return {
    kind: 'phone',
    value,
    shown,
    label: null,
    is_primary: true,
    ...fields,
  };
}

/** A contact of "Our Flat", with any field changed: Rahima, the cook. */
export function contact(fields: Partial<Contact> = {}): Contact {
  return {
    id: '01a1fd00-0000-7000-8000-0000000000c1',
    kind: 'cook',
    name: 'Rahima Begum',
    account_ref: null,
    note: 'Comes 11 am and 7 pm, off on Friday',
    started_on: '2026-10-01',
    ended_on: null,
    methods: [
      phone('+8801911223344', '01911-223344', { label: 'Mobile' }),
      {
        kind: 'email',
        value: 'rahima@example.com',
        shown: 'rahima@example.com',
        label: null,
        is_primary: true,
      },
    ],
    bills: [],
    photo_url: null,
    documents: [],
    ...fields,
  };
}

export const rahima = contact();

export const speedNet = contact({
  id: '01a1fd00-0000-7000-8000-0000000000c2',
  kind: 'internet',
  name: 'SpeedNet',
  account_ref: 'SN-20417',
  note: '40 Mbps',
  started_on: '2025-01-01',
  methods: [phone('+8809612000111', '09612-000111', { label: 'Support' })],
});

export const nurul = contact({
  id: '01a1fd00-0000-7000-8000-0000000000c0',
  kind: 'landlord',
  name: 'Nurul Hossain',
  note: null,
  started_on: '2025-01-01',
  methods: [
    phone('+8801711234567', '01711-234567', { label: 'Mobile' }),
    phone('+8801811765432', '01811-765432', {
      label: 'bKash',
      is_primary: false,
    }),
  ],
});

export const salma = contact({
  id: '01a1fd00-0000-7000-8000-0000000000c3',
  name: 'Salma Khatun',
  note: 'Left for her village',
  started_on: '2026-03-01',
  ended_on: '2026-09-30',
  methods: [phone('+8801311556677', '01311-556677', { label: 'Mobile' })],
});

/** A contact as a member sees it: name, kind and phones (FR-112). */
export function asPublic(full: Contact): PublicContact {
  return {
    id: full.id,
    kind: full.kind,
    name: full.name,
    phones: full.methods.filter((each) => each.kind === 'phone'),
    photo_url: full.photo_url,
  };
}

/** Methods as typed in a form: the API's answer shows them back. */
function methodsOut(fields: { methods?: ContactFields['methods'] | null }) {
  return (fields.methods ?? []).map((each, index) =>
    each.kind === 'phone'
      ? phone(each.value, each.value, {
          label: each.label ?? null,
          is_primary: each.is_primary ?? index === 0,
        })
      : {
          kind: 'email' as const,
          value: each.value.toLowerCase(),
          shown: each.value.toLowerCase(),
          label: each.label ?? null,
          is_primary: each.is_primary ?? true,
        },
  );
}

/**
 * `GET`, `POST`, `PATCH`, `/end` and `/reactivate` on `/contacts` over an
 * in-memory list, as the owner or a manager sees it: a change shows in the
 * next list. A contact added with files has those `log` saw uploaded.
 */
export function contactsApi(
  contacts: Contact[] = [],
  log: UploadLog = uploadLog(),
) {
  // Copies, so a change in one test never reaches the shared factories.
  const list = contacts.map((each) => structuredClone(each));
  const found = (id: unknown) => list.find((each) => each.id === id);
  const answer = (data: Contact | Contact[]) =>
    HttpResponse.json({ success: true, message: 'Contacts', data });
  return [
    http.get('*/api/v1/contacts', ({ request }) => {
      const past = new URL(request.url).searchParams.get('status') === 'past';
      return answer(list.filter((each) => (each.ended_on !== null) === past));
    }),
    http.post('*/api/v1/contacts', async ({ request }) => {
      const fields = (await request.json()) as ContactFields;
      const added = contact({
        id: `01a1fd00-0000-7000-8000-0000000001c${list.length}`,
        kind: fields.kind,
        name: fields.name,
        started_on: fields.started_on,
        account_ref: fields.account_ref ?? null,
        note: fields.note ?? null,
        methods: methodsOut(fields),
        photo_url: fields.photo_id ? viewUrl(fields.photo_id) : null,
        documents: (fields.document_ids ?? []).map((id) =>
          documentFrom(log, id),
        ),
      });
      list.push(added);
      return HttpResponse.json(
        { success: true, message: 'Contact added', data: added },
        { status: 201 },
      );
    }),
    http.patch('*/api/v1/contacts/:id', async ({ params, request }) => {
      const changed = found(params['id']);
      if (!changed) return HttpResponse.json({}, { status: 404 });
      const fields = (await request.json()) as ContactChanges;
      Object.assign(changed, {
        ...(fields.name ? { name: fields.name } : {}),
        ...(fields.kind ? { kind: fields.kind } : {}),
        ...('note' in fields ? { note: fields.note ?? null } : {}),
        ...('account_ref' in fields
          ? { account_ref: fields.account_ref ?? null }
          : {}),
        ...(fields.methods ? { methods: methodsOut(fields) } : {}),
      });
      return answer(changed);
    }),
    http.post('*/api/v1/contacts/:id/end', async ({ params, request }) => {
      const ended = found(params['id']);
      if (!ended) return HttpResponse.json({}, { status: 404 });
      ended.ended_on = (
        (await request.json()) as { ended_on: string }
      ).ended_on;
      return answer(ended);
    }),
    http.post('*/api/v1/contacts/:id/reactivate', ({ params }) => {
      const back = found(params['id']);
      if (!back) return HttpResponse.json({}, { status: 404 });
      back.ended_on = null;
      return answer(back);
    }),
  ];
}

/** `GET /contacts` as a member sees it: current, not the landlord. */
export function publicContactsApi(contacts: Contact[] = []) {
  return [
    http.get('*/api/v1/contacts', () =>
      HttpResponse.json({
        success: true,
        message: 'Contacts',
        data: contacts
          .filter((each) => each.ended_on === null && each.kind !== 'landlord')
          .map(asPublic),
      }),
    ),
  ];
}

/** Our Flat on Home & landlord: rent ৳15,645, the rooms ৳14,445. */
export function homeDetails(fields: Partial<HomeDetails> = {}): HomeDetails {
  return {
    name: 'Our Flat',
    code: 'OF-4827',
    address: null,
    lease_started_on: null,
    rent: null,
    rooms_total: '0.00',
    rent_gap: null,
    rents: [],
    rent_change_months: [],
    landlord: null,
    photos: [],
    photos_max: 5,
    ...fields,
  };
}

/** Our Flat on Home & landlord as a member sees it: the landlord's name only. */
export function publicHome(fields: Partial<PublicHome> = {}): PublicHome {
  return {
    name: 'Our Flat',
    code: 'OF-4827',
    address: 'House 12, Road 5, Mirpur',
    lease_started_on: '2025-01-01',
    rent: '15645.00',
    rents: [],
    landlord_name: 'Nurul Hossain',
    photos: [],
    ...fields,
  };
}

/** `GET /home` as a member sees it. */
export function publicHomeApi(home: PublicHome = publicHome()) {
  return http.get('*/api/v1/home', () =>
    HttpResponse.json({ success: true, message: 'Home', data: home }),
  );
}

/**
 * `GET` and `PATCH /home`, and `PUT /home/landlord`, over one home: each save
 * shows in the next answer, and the landlord's start date follows the lease's.
 */
export function homeSavesApi(details: HomeDetails = homeDetails()) {
  const home = structuredClone(details);
  const answer = () =>
    HttpResponse.json({ success: true, message: 'Home', data: home });
  return [
    http.get('*/api/v1/home', answer),
    http.patch('*/api/v1/home', async ({ request }) => {
      const changes = (await request.json()) as Schemas['HomeDetailsPatch'];
      Object.assign(home, changes);
      if (changes.rent) home.rent = Number(changes.rent).toFixed(2);
      if (changes.lease_started_on && home.landlord) {
        home.landlord.started_on = changes.lease_started_on;
      }
      return answer();
    }),
    http.put('*/api/v1/home/landlord', async ({ request }) => {
      const fields = (await request.json()) as Schemas['LandlordIn'];
      home.landlord = {
        ...(home.landlord ?? { ...nurul, methods: [] }),
        name: fields.name,
        methods: methodsOut(fields),
      };
      return HttpResponse.json({
        success: true,
        message: 'Landlord saved',
        data: home.landlord,
      });
    }),
  ];
}

/** The landlord's ৳20,000 since November 2026, with any field changed. */
export function rent(fields: Partial<Rent> = {}): Rent {
  return {
    starts_on: '2026-11-01',
    amount: '20000.00',
    difference: null,
    reason: null,
    coming: false,
    ...fields,
  };
}

/** Our Flat paying ৳20,000, whose rent may change from December or January. */
export function homeWithRent(fields: Partial<HomeDetails> = {}): HomeDetails {
  return homeDetails({
    rent: '20000.00',
    rents: [rent()],
    rent_change_months: ['2026-12-01', '2027-01-01'],
    ...fields,
  });
}

/**
 * `GET /home`, and adding and removing a rent change that is still to come:
 * each change shows in the next answer, as on the real API.
 */
export function rentChangesApi(details: HomeDetails = homeWithRent()) {
  const home = structuredClone(details);
  const answer = (status = 200) =>
    HttpResponse.json(
      { success: true, message: 'Home', data: home },
      { status },
    );
  return [
    http.get('*/api/v1/home', () => answer()),
    http.post('*/api/v1/home/rent-changes', async ({ request }) => {
      const { amount, starts_on, reason } =
        (await request.json()) as RentChange;
      const before = Number(home.rents[0]?.amount ?? 0);
      home.rents.unshift({
        starts_on,
        amount: Number(amount).toFixed(2),
        difference: (Number(amount) - before).toFixed(2),
        reason,
        coming: true,
      });
      return answer(201);
    }),
    http.delete('*/api/v1/home/rent-changes/:month', ({ params }) => {
      home.rents = home.rents.filter(
        (each) => each.starts_on !== params['month'],
      );
      return answer();
    }),
  ];
}
