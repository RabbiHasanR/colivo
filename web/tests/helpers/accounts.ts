import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';
import { startingBills } from './bill-categories';
import { choices } from './choices';
import { billsToPay } from './bills';
import {
  entriesMonth,
  monthSummary,
  movesMonth,
  spends,
  whoCanPay,
} from './entries';
import { viewUrl } from './files';
import { homeSummary } from './home-summary';
import { mealDefaults, mealMonth, onlyRabbiToday } from './meals';
import { owner } from './members';

/**
 * Typed API bodies for accounts and the new home, shared by web tests.
 * Typed with the generated API types, so a changed contract fails `make lint`.
 */
type Schemas = components['schemas'];
export type MeBody = Schemas['StandardResponse_MeOut_'];
export type Me = Schemas['MeOut'];
export type Role = Me['membership']['role'];

type MeMembership = Me['membership'];

export const OUR_FLAT_ID = '01a1fd00-0000-7000-8000-000000000001';

/**
 * Who is logged in: Rabbi Hasan, owner of "Our Flat" (OF-4827), or Maruf
 * for a member. Details are checked unless `membership` says otherwise.
 */
export function me(
  role: Role = 'owner',
  membership: Partial<MeMembership> = {},
): Me {
  return {
    person: { phone: '+8801712345678', email: null },
    membership: {
      id: '01a1fd00-0000-7000-8000-000000000002',
      name: role === 'member' ? 'Maruf' : 'Rabbi Hasan',
      role,
      status: 'active',
      joined_on: role === 'member' ? '2026-09-01' : '2026-11-01',
      added_by_name: role === 'owner' ? null : 'Rabbi Hasan',
      details_checked: true,
      ...membership,
    },
    home: {
      id: OUR_FLAT_ID,
      code: 'OF-4827',
      name: 'Our Flat',
      address: 'Mirpur',
      first_month: '2026-11-01',
      setup_done: false,
    },
    other_homes: [],
  };
}

export function meBody(
  role: Role = 'owner',
  membership: Partial<MeMembership> = {},
): MeBody {
  return { success: true, message: 'Logged in', data: me(role, membership) };
}

export const notLoggedInBody: MeBody = {
  success: false,
  message: 'Log in first.',
  errors: ['Log in first.'],
};

export const codeSentBody: Schemas['StandardResponse_CodeSentOut_'] = {
  success: true,
  message: 'Code sent',
  data: { channel: 'sms', expires_in_seconds: 300 },
};

export const newHomeSetupBody: Schemas['StandardResponse_SetupOut_'] = {
  success: true,
  message: 'Setup checklist',
  data: {
    steps: [
      { key: 'home_created', done: true },
      { key: 'landlord', done: false },
      { key: 'members', done: false },
      { key: 'rooms', done: false },
      { key: 'rules', done: false },
      { key: 'bills', done: false },
    ],
  },
};

/** `GET /me` answers 401: nobody is logged in. */
export const notLoggedIn = http.get('*/api/v1/me', () =>
  HttpResponse.json(notLoggedInBody, { status: 401 }),
);

/** `GET /me` answers with someone logged in, as `role`. */
export function loggedInAs(
  role: Role = 'owner',
  membership: Partial<MeMembership> = {},
) {
  return http.get('*/api/v1/me', () =>
    HttpResponse.json(meBody(role, membership)),
  );
}

/**
 * What a new home's pages read: the checklist (owner and managers) and,
 * since Phase 3, today's meals with only Rabbi living there, no open
 * change or away requests (Meals, owner and managers) and no default meals
 * (My profile, Home rules); since Phase 4, no entries waiting (Home, owner
 * and managers), no funds (Home, Expenses), the month's meals with no
 * groceries (Home's stat cards) and none of my entries rejected or deleted
 * (Home's Your entries); since group 12, the members, only Rabbi
 * (Expenses' Whose money); since group 13, the summary with everything at
 * ৳0 (Home's stat cards); since group 14, no entries (Home's Add groceries);
 * since Phase 5's group 10, nothing to pay (Expenses), the two bills every
 * home starts with and no contacts (Add expense); since its group 12, no
 * money moved (Funds); since its group 14, nothing spent (Expenses' cards)
 * and only Rabbi to pay, with nothing to spend (Add expense); since its
 * group 18, those two bills and no contacts as Add expense's choices; since
 * its group 19, nothing in or out of the grocery fund (a keeper's Home).
 * One handler, so every test that starts with it
 * keeps working.
 */
export const newHomeSetup = http.get(
  /\/api\/v1\/(bill-categories|contacts|home\/setup|home\/summary|meals\/today|meals|meal-change-requests|meal-defaults|away-days\/requests|entries|entries\/choices|entries\/moves|entries\/spendable|entries\/summary|entries\/waiting|entries\/updates|bills\/to-pay|funds|funds\/[^/]+\/in-out|members)$/,
  ({ request }) => {
    const path = new URL(request.url).pathname;
    if (path.endsWith('/home/summary')) {
      return HttpResponse.json({
        success: true,
        message: 'Home summary',
        data: homeSummary(),
      });
    }
    if (path.endsWith('/entries')) {
      return HttpResponse.json({
        success: true,
        message: 'Entries',
        data: entriesMonth(),
      });
    }
    if (path.endsWith('/entries/summary')) {
      return HttpResponse.json({
        success: true,
        message: 'Entries',
        data: monthSummary(),
      });
    }
    if (path.endsWith('/entries/choices')) {
      return HttpResponse.json({
        success: true,
        message: 'Choices',
        data: choices(),
      });
    }
    if (path.endsWith('/entries/spendable')) {
      return HttpResponse.json({
        success: true,
        message: 'Entries',
        data: whoCanPay([spends(owner)]),
      });
    }
    if (path.endsWith('/entries/moves')) {
      return HttpResponse.json({
        success: true,
        message: 'Money moved',
        data: movesMonth(),
      });
    }
    if (path.endsWith('/entries/updates')) {
      return HttpResponse.json({
        success: true,
        message: 'Entry updates',
        data: [],
      });
    }
    if (path.endsWith('/entries/waiting')) {
      return HttpResponse.json({
        success: true,
        message: 'Entries waiting',
        data: [],
      });
    }
    if (path.endsWith('/bill-categories')) {
      return HttpResponse.json({
        success: true,
        message: 'Bills',
        data: startingBills,
      });
    }
    if (path.endsWith('/contacts')) {
      return HttpResponse.json({
        success: true,
        message: 'Contacts',
        data: [],
      });
    }
    if (path.endsWith('/bills/to-pay')) {
      return HttpResponse.json({
        success: true,
        message: 'Bills to pay',
        data: billsToPay(),
      });
    }
    if (path.endsWith('/funds') || path.endsWith('/in-out')) {
      return HttpResponse.json({ success: true, message: 'Funds', data: [] });
    }
    if (path.endsWith('/members')) {
      return HttpResponse.json({
        success: true,
        message: 'Members',
        data: [owner],
      });
    }
    if (path.endsWith('/meal-defaults')) {
      return HttpResponse.json({
        success: true,
        message: 'Meal defaults',
        data: mealDefaults(),
      });
    }
    if (path.endsWith('/meals')) {
      return HttpResponse.json({
        success: true,
        message: 'Meals',
        data: mealMonth(),
      });
    }
    if (path.endsWith('/meals/today')) {
      return HttpResponse.json({
        success: true,
        message: "Today's meals",
        data: onlyRabbiToday,
      });
    }
    if (path.endsWith('/away-days/requests')) {
      return HttpResponse.json({
        success: true,
        message: 'Away requests',
        data: [],
      });
    }
    if (path.endsWith('/meal-change-requests')) {
      return HttpResponse.json({
        success: true,
        message: 'Change requests',
        data: [],
      });
    }
    return HttpResponse.json(newHomeSetupBody);
  },
);

// --- A person in two homes (Phase 1b) -------------------------------------

export type HomeChoice = Schemas['HomeChoiceOut'];
export type LogInBody = Schemas['StandardResponse_LogInOut_'];

export const GREEN_HOUSE_ID = '01a1fd00-0000-7000-8000-0000000000a2';

/** "Our Flat" as a home to choose, where Rabbi is the owner. */
export const ourFlat: HomeChoice = {
  id: OUR_FLAT_ID,
  name: 'Our Flat',
  address: 'Mirpur',
  role: 'owner',
};

/** Rabbi's homes: owner of "Our Flat", member of "Green House". */
export const twoHomes: HomeChoice[] = [
  { id: GREEN_HOUSE_ID, name: 'Green House', address: null, role: 'member' },
  ourFlat,
];

/** Who Rabbi is in one of `twoHomes`. */
export function meIn(
  homeId: string,
  homes: HomeChoice[] = twoHomes,
  membership: Partial<MeMembership> = {},
): Me {
  const choice = homes.find((home) => home.id === homeId)!;
  const base = me(choice.role, { name: 'Rabbi Hasan', ...membership });
  return {
    ...base,
    home: {
      ...base.home,
      id: choice.id,
      name: choice.name,
      address: choice.address,
    },
    other_homes: homes.filter((home) => home.id !== homeId),
  };
}

/** The log-in answer: `me` for one home, or the homes to choose from (B96). */
export function logInBody(homes: HomeChoice[], loggedIn: Me | null): LogInBody {
  return {
    success: true,
    message: 'Logged in',
    data: loggedIn ? { me: loggedIn } : { homes },
  };
}

/** A refusal of the home a request named (or didn't), with its reason. */
export function homeRefusal(
  status: 403 | 409,
  reason: 'not_in_home' | 'choose_home',
) {
  const message =
    reason === 'choose_home'
      ? 'Choose a home.'
      : "You're no longer a member of this home.";
  return HttpResponse.json(
    { success: false, message, errors: [message], data: { reason } },
    { status },
  );
}

/**
 * The API for Rabbi in `homes`, answering each request for the home its
 * `X-Colivo-Home` header names, as the backend does: no header with several
 * homes is 409 choose_home; a home not in `homes` is 403 not_in_home.
 * `homes` may be changed by the test (removed from a home). Nobody is
 * logged in until `POST /auth/log-in`, unless `loggedIn` says so; the
 * homes in `unchecked` still have their first log-in check to do.
 */
export function homesApi(
  homes: HomeChoice[] = [...twoHomes],
  {
    loggedIn = false,
    unchecked = [],
  }: { loggedIn?: boolean; unchecked?: string[] } = {},
) {
  let session = loggedIn;
  const loggedOut = () => HttpResponse.json(notLoggedInBody, { status: 401 });
  return [
    http.post('*/api/v1/auth/codes', () => HttpResponse.json(codeSentBody)),
    http.post('*/api/v1/auth/log-in', () => {
      session = true;
      return HttpResponse.json(
        logInBody(homes, homes.length === 1 ? meIn(homes[0]!.id, homes) : null),
      );
    }),
    http.post('*/api/v1/auth/log-out', () => {
      session = false;
      return HttpResponse.json({ success: true, message: 'Logged out' });
    }),
    http.get('*/api/v1/me/homes', () =>
      session
        ? HttpResponse.json({
            success: true,
            message: 'Your homes',
            data: homes,
          })
        : loggedOut(),
    ),
    http.get('*/api/v1/me', ({ request }) => {
      if (!session) return loggedOut();
      const homeId = request.headers.get('X-Colivo-Home');
      if (!homeId && homes.length > 1) return homeRefusal(409, 'choose_home');
      const chosen = homeId ?? homes[0]?.id;
      if (!homes.some((home) => home.id === chosen)) {
        return homeRefusal(403, 'not_in_home');
      }
      return HttpResponse.json({
        success: true,
        message: 'Logged in',
        data: meIn(chosen!, homes, {
          details_checked: !unchecked.includes(chosen!),
        }),
      });
    }),
  ];
}

type MePerson = Schemas['MePersonOut'];

/** `GET` an ID document, yours or a member's (group 13): a NID. */
export function idDocumentApi() {
  const nid: Schemas['IdDocumentOut'] = {
    id: '01a1fd00-0000-7000-8000-0000000d0001',
    doc_type: 'nid',
    number: '1234567890',
    front_url: viewUrl('front'),
    back_url: viewUrl('back'),
    created_at: '2026-11-21T10:00:00Z',
  };
  const answer = () =>
    HttpResponse.json({ success: true, message: 'ID document', data: nid });
  return [
    http.get('*/api/v1/me/id-document', answer),
    http.get('*/api/v1/members/:id/id-document', answer),
  ];
}

/**
 * `POST /me/contact/code`, `PUT /me/contact` and `DELETE /me/contact/:channel`
 * over one person starting as `person` (Phase 1c): any code is accepted, and
 * a contact with "@" is an email.
 */
export function myContactApi(
  person: MePerson = { phone: '+8801712345678', email: null },
) {
  const me = { ...person };
  const answer = () =>
    HttpResponse.json({ success: true, message: 'Log-in changed', data: me });
  return [
    http.post('*/api/v1/me/contact/code', () =>
      HttpResponse.json(codeSentBody),
    ),
    http.put('*/api/v1/me/contact', async ({ request }) => {
      const { contact } = (await request.json()) as Schemas['ContactChangeIn'];
      if (contact.includes('@')) me.email = contact;
      else me.phone = contact;
      return answer();
    }),
    http.delete('*/api/v1/me/contact/:channel', ({ params }) => {
      if (params['channel'] === 'email') me.email = null;
      else me.phone = null;
      return answer();
    }),
  ];
}
