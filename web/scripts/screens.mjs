/**
 * Screenshots of every built page, to compare by eye with colivo-design/web
 * (specs/testing.md → "Layout is not test-driven, but it is not optional").
 *
 *   make web-screens            →  web/screens/<page>-<width>.png
 *
 * Starts the web app on its own port and answers its API calls with sample
 * data, so no backend is needed. Each phase adds its pages to PAGES and the
 * data they read to API.
 */
import { spawn } from 'node:child_process';
import { get } from 'node:http';
import { mkdir } from 'node:fs/promises';
import { chromium } from '@playwright/test';

const PORT = 4399;
const BASE = `http://localhost:${PORT}`;
const OUT = 'screens';
const WIDTHS = [390, 1440];

const home = {
  id: 'h1',
  code: 'OF-4827',
  name: 'Our Flat',
  address: 'Mirpur',
  first_month: '2026-11-01',
  setup_done: false,
};

/** Rabbi's homes: he owns Our Flat and is a member of Green House. */
const homes = [
  { id: 'h2', name: 'Green House', address: 'Dhanmondi', role: 'member' },
  { id: 'h1', name: 'Our Flat', address: 'Mirpur', role: 'owner' },
];

const owner = {
  person: { phone: '+8801712345678', email: null },
  membership: {
    id: 'm1',
    name: 'Rabbi Hasan',
    role: 'owner',
    status: 'active',
    joined_on: '2026-11-01',
    added_by_name: null,
    details_checked: true,
    room: {
      id: 'r1',
      name: 'Room A',
      since: '2026-11-01',
      leaves_on: null,
    },
    id_document_type: 'nid',
  },
  home,
  other_homes: homes.filter(({ id }) => id !== home.id),
};

function member(id, name, role, status, joinedOn, changes = {}) {
  return {
    id,
    name,
    phone: `+88017000000${id.slice(1)}`,
    email: null,
    role,
    status,
    joined_on: joinedOn,
    coming_room: null,
    move_from: '2026-11-01',
    shares_rent: false,
    contact_editable: status === 'active',
    id_document_type: null,
    photo_url: null,
    // Group 6: the money they still hold of the funds.
    still_holds: '0.00',
    ...changes,
  };
}

/** A document as the API sends it. */
function doc(id, filename, type, size) {
  return { id, filename, content_type: type, size_bytes: size };
}

/** A sample profile photo as a data URL: a head and shoulders. */
function samplePhoto() {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><rect width="64" height="64" fill="#9fc3b8"/><circle cx="32" cy="25" r="12" fill="#f1d3b5"/><ellipse cx="32" cy="60" rx="22" ry="16" fill="#0e6656"/></svg>`;
  return `data:image/svg+xml,${encodeURIComponent(svg)}`;
}

/** A sample image as a data URL (no storage needed): a tinted square. */
function sampleImage(colour, label) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="320" height="200"><rect width="320" height="200" fill="${colour}"/><text x="160" y="108" font-family="sans-serif" font-size="22" text-anchor="middle" fill="#17201d">${label}</text></svg>`;
  return `data:image/svg+xml,${encodeURIComponent(svg)}`;
}

/** A contact's phone or email as the API sends it. */
function method(kind, shown, label, primary) {
  return {
    kind,
    value: shown,
    shown,
    label,
    is_primary: primary,
  };
}

/** The two bills every home starts with, as the API marks them. */
const STARTING = { Household: 'household', 'Landlord rent': 'landlord_rent' };

/** A bill as the API sends it. */
function bill(id, name, billClass, estimate, paid, removable = true) {
  return {
    id,
    name,
    bill_class: billClass,
    starting: STARTING[name] ?? null,
    split: billClass === 'rent' ? 'by_room' : 'equal',
    default_estimate: estimate,
    paid_to: paid,
    removable,
  };
}

function paidTo(id, name, phone) {
  return { id, name, kind: 'cook', phone, left: false };
}

/** What the API answers, by path under /api/v1/. */
/**
 * Someone's meals today, lunch and dinner, as the API sends them; dinner
 * may be their default, with nothing set (B44).
 */
function todayMember(
  id,
  name,
  lunch,
  dinner,
  sureDinner = false,
  sureLunch = false,
) {
  const defaultDinner = sureDinner === 'default';
  return {
    membership_id: id,
    name,
    meals: [
      {
        meal_session_id: 's2',
        own: lunch,
        guests: '0.0',
        sure: sureLunch,
        is_default: false,
      },
      {
        meal_session_id: 's3',
        own: dinner,
        guests: '0.0',
        sure: sureDinner === true,
        is_default: defaultDinner,
      },
    ],
    total: String(Number(lunch) + Number(dinner)),
  };
}

/** December 2026's days, as the API writes them. */
const DECEMBER = Array.from(
  { length: 31 },
  (_, n) => `2026-12-${String(n + 1).padStart(2, '0')}`,
);

/** Who confirmed a session, and when, as the API sends it. */
const CONFIRMED = {
  confirmed_by: 'Rabbi Hasan',
  confirmed_at: '2026-12-06T14:10:00+06:00',
};

/**
 * December's meal grid on 6 Dec: Hijam and Rabbi all month, Maruf from
 * 3 Dec; meals logged up to today. Lunch is confirmed up to today, dinner
 * up to yesterday; dinner today waits, with 1 home guest. `openFrom` is
 * the first day each member's cells open for the one looking (`null`:
 * none); `locked` whether confirmed sessions are locked for them.
 */
function mealMonth(openFrom, locked = false) {
  const people = [
    ['m2', 'Hijam Shusil', '2026-12-01'],
    ['m3', 'Maruf', '2026-12-03'],
    ['m1', 'Rabbi Hasan', '2026-12-01'],
  ];
  const sessions = [
    { id: 's2', name: 'Lunch', is_on: true },
    { id: 's3', name: 'Dinner', is_on: true },
  ];
  const counts = [
    ['1.0', '0.0'],
    ['1.0', '1.0'],
    ['0.5', '0.0'],
    ['0.0', '0.0'],
  ];
  const entries = [];
  people.forEach(([id, , from], p) => {
    DECEMBER.filter((day) => day >= from && day <= '2026-12-06').forEach(
      (day, d) => {
        sessions.forEach((session, s) => {
          const [own, guests] = counts[(p + d + s) % counts.length];
          entries.push({
            membership_id: id,
            meal_session_id: session.id,
            served_on: day,
            own,
            guests,
            // Maruf answers every meal: ✓ eating, or ✗ with 0 (B58).
            sure: id === 'm3',
            // Rabbi's dinner today is his default: nothing set (B44).
            is_default:
              id === 'm1' && session.id === 's3' && day === '2026-12-06',
          });
        });
      },
    );
  });
  const sum = (list) =>
    list.reduce((all, each) => all + Number(each.own) + Number(each.guests), 0);
  const days = DECEMBER.filter((day) => day <= '2026-12-06').flatMap((day) => [
    {
      meal_session_id: 's2',
      served_on: day,
      home_guests: 0,
      ...CONFIRMED,
      locked,
    },
    day === '2026-12-06'
      ? {
          meal_session_id: 's3',
          served_on: day,
          home_guests: 1,
          confirmed_by: null,
          confirmed_at: null,
          locked: false,
        }
      : {
          meal_session_id: 's3',
          served_on: day,
          home_guests: 0,
          ...CONFIRMED,
          locked,
        },
  ]);
  const confirmed = entries.filter(
    (each) => each.meal_session_id === 's2' || each.served_on < '2026-12-06',
  );
  return {
    month: '2026-12-01',
    months: ['2026-11-01', '2026-12-01', '2027-01-01'],
    today: '2026-12-06',
    sessions,
    members: people.map(([id, name, from]) => {
      const lived = DECEMBER.filter((day) => day >= from);
      const first = openFrom?.[id];
      return {
        membership_id: id,
        name,
        lived_days: lived,
        open_days: first ? lived.filter((day) => day >= first) : [],
        billable: sum(
          confirmed.filter((each) => each.membership_id === id),
        ).toFixed(1),
        // Maruf is away 6-9 Dec (Phase 3c, B20): his cells are shaded.
        away:
          id === 'm3'
            ? [{ id: 'a1', first_day: '2026-12-06', last_day: '2026-12-09' }]
            : [],
      };
    }),
    entries,
    day_totals: DECEMBER.map((day) => ({
      served_on: day,
      total: sum(entries.filter((each) => each.served_on === day)).toFixed(1),
    })),
    column_totals: people.flatMap(([id]) =>
      sessions.map((session) => ({
        membership_id: id,
        meal_session_id: session.id,
        total: sum(
          entries.filter(
            (each) =>
              each.membership_id === id && each.meal_session_id === session.id,
          ),
        ).toFixed(1),
      })),
    ),
    total: sum(entries).toFixed(1),
    days,
    home_guests_total: 1,
    billable_meals: sum(confirmed).toFixed(1),
    // Phase 4: no groceries confirmed in this sample month.
    groceries: '0.00',
    cost_per_meal: null,
    cost_total: null,
  };
}

/** Who isn't a plain member, for who added an entry (group 16). */
const ROLES = { 'Rabbi Hasan': 'owner', 'Hijam Shusil': 'manager' };

/**
 * A grocery entry (Phase 4) as the API sends it: `who` is [membership id,
 * name], `may` what the person looking may do.
 */
function grocery(id, on, items, who, amount, status, changes = {}) {
  return {
    id,
    kind: 'grocery',
    occurred_on: on,
    amount,
    pocket_part: amount,
    shared_part: '0.00',
    shared_from: null,
    fund: null,
    member: { id: who[0], name: who[1] },
    holder: null,
    note: items,
    lines: [],
    receipt_id: `rc-${id}`,
    status,
    created_by: who[1],
    created_by_role: ROLES[who[1]] ?? 'member',
    created_at: `${on}T15:02:00Z`,
    updated_at: `${on}T15:02:00Z`,
    decided_by: status === 'waiting' ? null : 'Rabbi Hasan',
    decided_at: status === 'waiting' ? null : `${on}T18:00:00+06:00`,
    reject_reason: null,
    reject_note: null,
    waiting_for: null,
    can_confirm: false,
    can_withdraw: false,
    ...changes,
  };
}

const RABBI = ['m1', 'Rabbi Hasan'];
const HIJAM = ['m2', 'Hijam Shusil'];
const MARUF = ['m3', 'Maruf'];

/** The funds as an entry names them; the home made New sofa (Phase 5). */
const GROCERY_FUND = { id: 'f1', kind: 'grocery', name: 'Grocery fund' };
const HOME_FUND = { id: 'f2', kind: 'home', name: 'Home fund' };
const SOFA = { id: 'f3', kind: 'custom', name: 'New sofa' };
const STARTING_FUNDS = [GROCERY_FUND, HOME_FUND];

/** Groceries all paid from the grocery fund cash the buyer holds (group 4). */
const FROM_THE_FUND = (amount) => ({
  pocket_part: '0.00',
  shared_part: amount,
  shared_from: 'held',
  fund: GROCERY_FUND,
});

/** Money put in the grocery fund (group 4): `who` gave it to `holder`. */
function moneyIn(id, on, who, holder, amount, status, changes = {}) {
  return {
    ...grocery(id, on, null, who, amount, status),
    kind: 'fund_in',
    fund: GROCERY_FUND,
    holder: { id: holder[0], name: holder[1] },
    waiting_for:
      status === 'waiting' ? { id: holder[0], name: holder[1] } : null,
    ...changes,
  };
}

/** Cash given or handed over (groups 5 and 6), waiting (group 15). */
function moving(id, kind, who, holder, amount, changes = {}) {
  return {
    ...grocery(id, '2026-12-12', null, who, amount, 'waiting'),
    kind,
    shared_from: 'held',
    fund: GROCERY_FUND,
    holder: { id: holder[0], name: holder[1] },
    ...changes,
  };
}

/**
 * Someone holding `cash` of a fund (group 4), none of it locked in a
 * handover (group 6) unless `changes` say.
 */
function holder([id, name], role, cash, changes = {}) {
  return {
    id,
    name,
    role,
    cash,
    locked: '0.00',
    can_spend: cash,
    handing_to: [],
    ...changes,
  };
}

/** A fund (group 4) as the API sends it, empty unless `changes` say. */
function fund(ref, changes = {}) {
  return {
    ...ref,
    keepers: [],
    total: '0.00',
    holders: [],
    running_low: false,
    // Group 5: the money with shoppers.
    with_shoppers: [],
    waiting: [],
    with_shoppers_total: '0.00',
    ...changes,
  };
}

/** Grocery money left with `who` (group 5), none of it spent yet. */
function shopper([id, name], left, changes = {}) {
  return {
    id,
    name,
    bill: null,
    given_for: null,
    not_spent: true,
    left,
    handing_back: '0.00',
    can_spend: left,
    ...changes,
  };
}

/** What December came to in a fund (Phase 5, group 19): nothing, unless
 * `changes` say. */
function fundTotals(fund_id, changes = {}) {
  return {
    fund_id,
    put_in: '0.00',
    spent: '0.00',
    refunded: '0.00',
    moved: '0.00',
    ...changes,
  };
}

/** A row of Home's in and out (Phase 5, group 19). */
function inOutRow(id, day, kind, what, [, who], amount, left = null) {
  return { id, occurred_on: day, kind, what, who, amount, left };
}

/** December's groceries as the owner sees them (WebExpenses.html). */
const GROCERIES = [
  grocery(
    'e1',
    '2026-12-12',
    'Rice, oil, chicken',
    RABBI,
    '1240.00',
    'confirmed',
  ),
  grocery(
    'e2',
    '2026-12-12',
    'Potatoes, onions, eggs',
    MARUF,
    '450.00',
    'waiting',
    {
      can_confirm: true,
    },
  ),
  grocery(
    'e3',
    '2026-12-10',
    'Vegetables, eggs',
    HIJAM,
    '620.00',
    'confirmed',
    FROM_THE_FUND('620.00'),
  ),
  grocery('e4', '2026-12-09', 'Eggs, bread', MARUF, '340.00', 'rejected', {
    reject_reason: 'amount_mismatch',
    reject_note: 'The receipt shows ৳300.',
  }),
  grocery(
    'e5',
    '2026-12-09',
    'Fish, dal',
    RABBI,
    '740.00',
    'waiting',
    FROM_THE_FUND('740.00'),
  ),
  grocery('e6', '2026-12-05', 'Chicken, spices', MARUF, '980.00', 'confirmed'),
];

/** Rabbi's own waiting groceries on their page, edited once (group 9). */
/** A photo of a receipt (group 11), drawn so the page has one to show. */
const RECEIPT_PHOTO = `data:image/svg+xml;utf8,${encodeURIComponent(
  '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="420">' +
    '<rect width="300" height="420" fill="#fffdf6"/>' +
    '<text x="150" y="46" font-family="monospace" font-size="20" text-anchor="middle">KARWAN BAZAR</text>' +
    '<text x="24" y="110" font-family="monospace" font-size="16">Rice 5kg      420</text>' +
    '<text x="24" y="140" font-family="monospace" font-size="16">Oil 2L        360</text>' +
    '<text x="24" y="170" font-family="monospace" font-size="16">Chicken 1.5kg 460</text>' +
    '<line x1="24" y1="196" x2="276" y2="196" stroke="#000" stroke-dasharray="4"/>' +
    '<text x="24" y="226" font-family="monospace" font-size="18" font-weight="bold">TOTAL        1240</text>' +
    '</svg>',
)}`;

const ENTRY_PAGE = grocery(
  'e1',
  '2026-12-12',
  'Rice, oil, chicken',
  RABBI,
  '1240.00',
  'waiting',
  {
    can_withdraw: true,
    can_edit: true,
    can_delete: true,
    history: [
      {
        at: '2026-12-12T15:02:00Z',
        by: 'Rabbi Hasan',
        action: 'edited',
        changes: [{ field: 'amount', old: '1420.00', new: '1240.00' }],
        reason: null,
        note: 'typo',
      },
      {
        at: '2026-12-12T14:40:00Z',
        by: 'Rabbi Hasan',
        action: 'created',
        changes: [],
        reason: null,
        note: null,
      },
    ],
    spendable: { funds: STARTING_FUNDS, cash: [] },
    receipt_url: RECEIPT_PHOTO,
    receipt_type: 'image/svg+xml',
  },
);

/** Rabbi's groceries, rejected by Hijam as Amount doesn't match (group 5). */
const REJECTED_ENTRY = {
  ...ENTRY_PAGE,
  status: 'rejected',
  decided_by: 'Hijam Shusil',
  decided_at: '2026-12-12T16:10:00Z',
  reject_reason: 'amount_mismatch',
  reject_note: 'The receipt shows ৳1,200.',
  can_delete: false,
  history: [
    {
      at: '2026-12-12T16:10:00Z',
      by: 'Hijam Shusil',
      action: 'rejected',
      changes: [],
      reason: 'amount_mismatch',
      note: 'The receipt shows ৳1,200.',
    },
    ...ENTRY_PAGE.history,
  ],
};

/** Maruf's ৳450 back for wire, a plug taken instead (group 6). */
const A_RETURN = {
  ...grocery('r1', '2026-12-14', 'Plug, 2-pin', MARUF, '450.00', 'confirmed'),
  kind: 'return',
  original_id: 'e1',
  original_kind: 'grocery',
  returned: '800.00',
  taken: '350.00',
  taken_receipt_id: 'rc-r1-taken',
  return_reason: 'wrong_item',
  money_back: null,
  history: [],
};

/**
 * Maruf's confirmed ৳1,240 of wire and more: ৳300 of grocery money given
 * to him and ৳940 of his pocket, with ৳450 back from a return (group 6).
 */
const RETURNED_ENTRY = {
  ...ENTRY_PAGE,
  note: 'Wire, 10 m and more',
  member: { id: MARUF[0], name: MARUF[1] },
  shared_part: '300.00',
  pocket_part: '940.00',
  shared_from: 'given',
  fund: GROCERY_FUND,
  status: 'confirmed',
  decided_by: 'Rabbi Hasan',
  decided_at: '2026-12-12T18:00:00+06:00',
  can_withdraw: false,
  can_edit: false,
  can_delete: false,
  money_back: '450.00',
  returns: [A_RETURN],
  left_to_return: '440.00',
  pocket_left: '490.00',
  can_return: true,
};

/** Maruf's confirmed ৳340: ৳200 of the grocery fund, his pocket (group 7). */
const CORRECTABLE = {
  ...ENTRY_PAGE,
  note: 'Eggs, bread',
  member: { id: MARUF[0], name: MARUF[1] },
  amount: '340.00',
  shared_part: '200.00',
  pocket_part: '140.00',
  shared_from: 'held',
  fund: GROCERY_FUND,
  status: 'confirmed',
  can_withdraw: false,
  can_edit: false,
  can_delete: false,
  can_return: true,
  can_correct: true,
  history: ENTRY_PAGE.history.slice(1).map((row) => ({ ...row, by: 'Maruf' })),
};

/** The same, once Maruf sent a correction to ৳430. */
const CORRECTED = {
  ...CORRECTABLE,
  can_correct: false,
  can_return: false,
  pending_correction: { id: 'k1', amount: '430.00' },
};

/** That correction, waiting for Rabbi. */
const CORRECTION = {
  ...CORRECTABLE,
  id: 'k1',
  original_id: 'e1',
  created_by: 'Maruf',
  amount: '430.00',
  previous_amount: '340.00',
  pocket_part: '230.00',
  status: 'waiting',
  can_confirm: true,
  can_correct: false,
  can_return: false,
  history: [
    {
      at: '2026-12-14T15:02:00Z',
      by: 'Maruf',
      action: 'corrected',
      changes: [
        { field: 'amount', old: '340.00', new: '430.00' },
        { field: 'receipt', old: 'rc1', new: 'rc2' },
      ],
      reason: null,
      note: 'Receipt says 430',
    },
    ...CORRECTABLE.history,
  ],
};

/** Maruf's confirmed rent, which Rabbi got (group 7). */
const CORRECTABLE_PAYMENT = {
  ...CORRECTABLE,
  id: 'p1',
  kind: 'fund_in',
  note: null,
  amount: '3887.50',
  shared_part: '0.00',
  pocket_part: '3887.50',
  shared_from: null,
  fund: HOME_FUND,
  holder: { id: RABBI[0], name: RABBI[1] },
  paid_for: 'rent',
  method: 'bkash',
  transaction_ref: '8F3K2Q',
  can_return: false,
};

/** Maruf's confirmed bulbs, paid on the spot under a bill (group 7). */
const CORRECTABLE_BILL = {
  ...CORRECTABLE,
  id: 'b1',
  kind: 'bill',
  note: 'Bulbs',
  shared_from: 'given',
  fund: HOME_FUND,
  bill: null,
  bill_name: 'Bulbs',
  bill_category: {
    id: 'b8',
    name: 'Household',
    bill_class: 'other',
    starting: 'household',
  },
  spendable: {
    funds: STARTING_FUNDS,
    cash: [{ fund_id: 'f2', held: '0.00', given: '500.00' }],
  },
};

/** Rabbi's ৳2,000 refund to Hijam by bKash, waiting for him (group 8). */
const REFUND = {
  ...CORRECTABLE_PAYMENT,
  id: 'x1',
  kind: 'refund',
  amount: '2000.00',
  shared_part: '2000.00',
  pocket_part: '0.00',
  shared_from: 'held',
  member: { id: 'm2', name: 'Hijam Shusil' },
  created_by: 'Rabbi Hasan',
  created_by_role: 'owner',
  paid_for: null,
  status: 'waiting',
  waiting_for: { id: 'm2', name: 'Hijam Shusil' },
  decided_by: null,
  decided_at: null,
  can_correct: false,
  can_withdraw: true,
};

const API = {
  // Phase 4: December's groceries, and Maruf's waiting for the owner.
  entries: {
    month: '2026-12-01',
    entries: GROCERIES,
    next_cursor: null,
    spent: null,
  },
  // Phase 5, group 14: Expenses' cards, and who paid.
  'entries/summary': {
    month: '2026-12-01',
    spent: { total: '3580.00', groceries: '3580.00', bills: '0.00' },
    payers: [HIJAM, MARUF, RABBI].map(([id, name]) => ({ id, name })),
    funds: STARTING_FUNDS,
  },
  // Phase 5, group 12: Funds' own list, empty unless a page gives some.
  'entries/moves': {
    month: '2026-12-01',
    entries: [],
    next_cursor: null,
    people: [],
    totals: [
      fundTotals('f1', { put_in: '2000.00', spent: '1360.00' }),
      fundTotals('f2'),
    ],
  },
  // Phase 5, group 19: Home's in and out, for the keeper (WebKeeperHome).
  'funds/f1/in-out': [
    inOutRow('e4', '2026-12-10', 'spent', 'Vegetables, eggs', HIJAM, '620.00'),
    inOutRow('e5', '2026-12-09', 'spent', 'Fish, dal', RABBI, '740.00'),
    inOutRow('e7', '2026-12-09', 'put_in', null, MARUF, '2000.00'),
    inOutRow('m1', '2026-12-02', 'given', null, RABBI, '1450.00', '0.00'),
  ],
  'entries/waiting': GROCERIES.filter((each) => each.can_confirm),
  'entries/e1': ENTRY_PAGE,
  // Group 10: none of my entries rejected or deleted, unless a page says.
  'entries/updates': [],
  // Phase 4, groups 3 and 4: Maruf keeps the grocery fund, running low;
  // nobody keeps the home fund, which holds nothing yet.
  funds: [
    fund(GROCERY_FUND, {
      keepers: [{ id: 'm3', name: 'Maruf' }],
      total: '140.00',
      running_low: true,
      // Keepers first, then the owner and managers, as the API lists them
      // (group 12).
      holders: [
        holder(MARUF, 'keeper', '140.00'),
        holder(HIJAM, 'manager', '0.00'),
        holder(RABBI, 'owner', '0.00'),
      ],
    }),
    fund(HOME_FUND, {
      holders: [
        holder(HIJAM, 'manager', '0.00'),
        holder(RABBI, 'owner', '0.00'),
      ],
    }),
  ],
  // A member's page reads their away days (Phase 3c, B11): none.
  'away-days': [],
  // Maruf asked to be away on days already past (Phase 3c, B15, B16).
  'away-days/requests': [
    {
      id: 'a3',
      membership_id: 'm3',
      first_day: '2026-12-03',
      last_day: '2026-12-04',
      note: 'At a wedding',
      status: 'pending',
      added_by: 'Maruf',
    },
  ],
  // And their stays (Phase 3b, B4): one each, since they joined.
  'members/m2/stays': {
    editable: true,
    stays: [{ id: 'st2', starts_on: '2026-09-01', ends_on: null }],
  },
  'members/m3/stays': {
    editable: true,
    stays: [{ id: 'st3', starts_on: '2026-10-15', ends_on: null }],
  },
  // Plan days lists these (B66): away for a weekend, and a few big lunches.
  'meal-entries/planned': [
    {
      id: '2026-12-08:not-eating',
      served_on: '2026-12-08',
      until: '2026-12-10',
      eating: false,
      sessions: [
        { meal_session_id: 's2', own: '0.0' },
        { meal_session_id: 's3', own: '0.0' },
      ],
    },
    {
      id: '2026-12-13:eating',
      served_on: '2026-12-13',
      until: '2026-12-14',
      eating: true,
      sessions: [
        { meal_session_id: 's2', own: '2.0' },
        { meal_session_id: 's3', own: '1.0' },
      ],
    },
  ],
  // The owner: every day of everyone's, from the home's first month.
  meals: mealMonth({ m1: '2026-12-01', m2: '2026-12-01', m3: '2026-12-01' }),
  'meals/today': {
    date: '2026-12-06',
    sessions: [
      {
        id: 's2',
        name: 'Lunch',
        closes_at: '12:00:00',
        cook_for: '2.0',
        home_guests: 0,
        ...CONFIRMED,
        locked: false,
        // Confirmed before lunch closes: the owner may still undo it (B38).
        can_undo: true,
        my_request: null,
      },
      {
        id: 's3',
        name: 'Dinner',
        closes_at: '18:00:00',
        cook_for: '4.0',
        home_guests: 1,
        confirmed_by: null,
        confirmed_at: null,
        locked: false,
        can_undo: false,
        my_request: null,
      },
    ],
    cook_for_total: '6.0',
    home_guests_total: 1,
    members: [
      todayMember('m2', 'Hijam Shusil', '1.0', '1.0'),
      // Maruf isn't eating lunch, and is eating dinner (B55, B56).
      todayMember('m3', 'Maruf', '0.0', '1.0', true, true),
      // Rabbi said he is eating lunch; his dinner is his default (B44).
      todayMember('m1', 'Rabbi Hasan', '1.0', '1.0', 'default', true),
    ],
    my_membership_id: 'm1',
    away: [],
    my_planned_until: null,
  },
  // Maruf asked to change his lunch after it closed (B40).
  'meal-change-requests': [
    {
      id: 'r1',
      membership_id: 'm3',
      name: 'Maruf',
      meal_session_id: 's2',
      session_name: 'Lunch',
      served_on: '2026-12-06',
      own: '1.0',
      guests: '1.0',
      was_own: '0.0',
      was_guests: '0.0',
      status: 'pending',
      requested_at: '2026-12-06T12:40:00+06:00',
    },
  ],
  me: owner,
  'me/homes': homes,
  // Home's stat cards (Phase 4, group 13): what Rabbi paid.
  'home/summary': {
    home_fund: {
      total: '300.00',
      holders: [
        { name: 'Rabbi Hasan', cash: '200.00' },
        { name: 'Maruf', cash: '100.00' },
      ],
    },
    cost_per_meal: '97.48',
    billable_meals: '107',
    groceries: '10430.00',
    i_paid: {
      total: '2440.00',
      fund: '2000.00',
      pocket: '440.00',
      waiting: '0.00',
    },
  },
  'home/setup': {
    steps: [
      { key: 'home_created', done: true },
      { key: 'landlord', done: false },
      { key: 'members', done: false },
      { key: 'rooms', done: false },
      { key: 'rules', done: false },
      { key: 'bills', done: false },
    ],
  },
  members: [
    member('m1', 'Rabbi Hasan', 'owner', 'active', '2026-11-01', {
      room: {
        id: 'r1',
        name: 'Room A',
        since: '2026-11-01',
        leaves_on: null,
      },
      id_document_type: 'nid',
    }),
    // Hijam is also in another home, so only he changes his log-in.
    member('m2', 'Hijam Shusil', 'manager', 'active', '2026-11-05', {
      contact_editable: false,
      room: {
        id: 'r2',
        name: 'Room B',
        since: '2026-11-01',
        leaves_on: null,
      },
      id_document_type: 'passport',
      photo_url: samplePhoto(),
    }),
    member('m3', 'Maruf', 'member', 'active', '2026-11-21', {
      email: 'maruf@example.com',
      // Away until 9 Dec (Phase 3c, B19).
      away_until: '2026-12-09',
      room: {
        id: 'r2',
        name: 'Room B',
        since: '2026-11-01',
        leaves_on: null,
      },
    }),
    member('m4', 'Nafis Islam', 'member', 'inactive', '2026-09-01'),
  ],
  // Phase 2: the October sheet's rooms (৳1,200 short of the landlord's rent).
  rooms: {
    rooms: [
      {
        id: 'r1',
        name: 'Room A',
        rent: '6670.00',
        beds: 1,
        people: [{ membership_id: 'm1', name: 'Rabbi Hasan' }],
        each_pays: '6670.00',
      },
      {
        id: 'r2',
        name: 'Room B',
        rent: '7775.00',
        beds: 2,
        people: [
          { membership_id: 'm2', name: 'Hijam' },
          { membership_id: 'm3', name: 'Maruf' },
        ],
        each_pays: '3887.50',
      },
    ],
    people: 3,
    rent_total: '14445.00',
    landlord_rent: '15645.00',
    rent_gap: '-1200.00',
    // Group 7: by room this month; Everyone equally saved for December.
    rent_basis: 'by_room',
    rent_basis_change: { rent_basis: 'equal', starts_on: '2026-12-01' },
    members: 3,
    share: null,
  },
  home: {
    name: 'Our Flat',
    code: 'OF-4827',
    address: 'House 12, Road 5, Mirpur 10, Dhaka',
    rents: [
      {
        starts_on: '2027-01-01',
        amount: '16645.00',
        difference: '1000.00',
        reason: 'Yearly increase',
        coming: true,
      },
      {
        starts_on: '2026-06-01',
        amount: '15645.00',
        difference: '-500.00',
        reason: 'The lift was broken for two months, so we agreed on less',
        coming: false,
      },
      {
        starts_on: '2025-01-01',
        amount: '16145.00',
        difference: null,
        reason: null,
        coming: false,
      },
    ],
    rent_change_months: ['2026-11-01', '2026-12-01', '2027-01-01'],
    lease_started_on: '2025-01-01',
    rent: '15645.00',
    rooms_total: '14445.00',
    rent_gap: '-1200.00',
    photos_max: 5,
    photos: [
      { id: 'p1', url: sampleImage('#e8e5dc', 'Front') },
      { id: 'p2', url: sampleImage('#dfe9e5', 'Kitchen') },
    ],
    landlord: {
      id: 'c0',
      photo_url: samplePhoto(),
      documents: [
        doc('d1', 'Lease agreement.pdf', 'application/pdf', 1258291),
        doc('d2', 'nid-front.jpg', 'image/jpeg', 412000),
        doc('d3', 'nid-back.jpg', 'image/jpeg', 398000),
      ],
      kind: 'landlord',
      name: 'Nurul Hossain',
      account_ref: null,
      note: null,
      started_on: '2025-01-01',
      ended_on: null,
      methods: [
        method('phone', '01711-234567', 'Mobile', true),
        method('phone', '01811-765432', 'bKash', false),
        method('email', 'nurul.hossain@example.com', null, true),
      ],
      bills: ['Landlord rent'],
    },
  },
  contacts: [
    {
      id: 'c0',
      kind: 'landlord',
      name: 'Nurul Hossain',
      account_ref: 'Lease no. 14/B',
      note: null,
      started_on: '2025-01-01',
      ended_on: null,
      methods: [
        method('phone', '01711-234567', 'Mobile', true),
        method('phone', '01811-765432', 'bKash', false),
        method('email', 'nurul.hossain@example.com', null, true),
      ],
      bills: ['Landlord rent'],
    },
    {
      id: 'c1',
      kind: 'cook',
      name: 'Rahima Begum',
      account_ref: null,
      note: 'Comes 11 am and 7 pm, off on Friday',
      started_on: '2026-10-01',
      ended_on: null,
      methods: [method('phone', '01911-223344', 'Mobile', true)],
      bills: ['Cook'],
    },
    {
      id: 'c2',
      kind: 'internet',
      name: 'SpeedNet',
      account_ref: 'SN-20417',
      note: '40 Mbps',
      started_on: '2025-01-01',
      ended_on: null,
      methods: [
        method('phone', '09612-000111', 'Support', true),
        method('phone', '01511-445566', 'Line man', false),
        method('email', 'support@speednet.example', null, true),
      ],
      bills: ['Internet'],
    },
  ],
  'contacts?past': [
    {
      id: 'c3',
      kind: 'cook',
      name: 'Salma Khatun',
      account_ref: null,
      note: 'Left for her village',
      started_on: '2026-03-01',
      ended_on: '2026-09-30',
      methods: [method('phone', '01311-556677', 'Mobile', true)],
      bills: [],
    },
  ],
  'bill-categories': [
    bill(
      'b1',
      'Cook',
      'postpaid',
      '2500.00',
      paidTo('c1', 'Rahima Begum', '01911-223344'),
    ),
    bill('b2', 'Electricity', 'prepaid', null, null),
    bill('b3', 'Gas', 'prepaid', null, null),
    bill('b4', 'Household', 'other', null, null, false),
    bill(
      'b5',
      'Internet',
      'prepaid',
      '1050.00',
      paidTo('c2', 'SpeedNet', '09612-000111'),
    ),
    bill(
      'b6',
      'Landlord rent',
      'rent',
      null,
      paidTo('c0', 'Nurul Hossain', '01711-234567'),
      false,
    ),
    bill('b7', 'Service charge', 'postpaid', null, null),
  ],
  // Your own NID, with the links that open its images (group 13).
  'me/id-document': {
    id: 'd1',
    doc_type: 'nid',
    number: '1234567890',
    front_url: sampleImage('#e7f1fb', 'NID front'),
    back_url: sampleImage('#f9eeda', 'NID back'),
    created_at: '2026-11-21T10:00:00Z',
  },
  // An upload "sent" to the app's own address, so no storage is needed.
  attachments: { id: 'a1', url: `${BASE}/api/v1/stored`, fields: {} },
  stored: null,
  'auth/codes': { channel: 'sms', expires_in_seconds: 300 },
  'me/contact/code': { channel: 'sms', expires_in_seconds: 300 },
  // The home's lunch is 1 for everyone; my own dinner is 1 (B44, B45).
  'meal-defaults': {
    uses_home_default: true,
    sessions: [
      {
        meal_session_id: 's0',
        name: 'Breakfast',
        is_on: false,
        home: '0.0',
        mine: null,
      },
      {
        meal_session_id: 's1',
        name: 'Lunch',
        is_on: true,
        home: '1.0',
        mine: null,
      },
      {
        meal_session_id: 's2',
        name: 'Dinner',
        is_on: true,
        home: '0.0',
        mine: '1.0',
      },
    ],
  },
  'meal-sessions': [
    {
      id: 's0',
      name: 'Breakfast',
      is_on: false,
      weight: '0.50',
      closes_at: '07:00:00',
    },
    {
      id: 's1',
      name: 'Lunch',
      is_on: true,
      weight: '1.00',
      closes_at: '12:00:00',
    },
    {
      id: 's2',
      name: 'Dinner',
      is_on: true,
      weight: '1.00',
      closes_at: '18:00:00',
    },
  ],
  'home/rules': {
    deposit_months: 2,
    notice_months: 2,
    rent_basis: 'by_room',
    rent_split: 'equal',
    rent_gap_policy: 'split_equally',
    starts_on: '2026-11-21',
    rent_basis_change: null,
  },
};

/** Every contact and room has these since group 6; none unless set above. */
function withFiles(contact) {
  return { photo_url: null, documents: [], ...contact };
}
API.contacts = API.contacts.map(withFiles);
API['contacts?past'] = API['contacts?past'].map(withFiles);
API.home.landlord = withFiles(API.home.landlord);
API.rooms.room_photos_max = 5;
API.rooms.room_months = ['2026-11-01', '2026-12-01'];
API.rooms.sharers_without_room = [];
API.rooms.rooms = API.rooms.rooms.map((room) => ({
  photos: [],
  coming: [],
  ...room,
  people: room.people.map((person) => ({
    since: '2026-11-01',
    leaves_on: null,
    photo_url: person.name === 'Hijam' ? samplePhoto() : null,
    ...person,
  })),
}));
// The landlord's and the cook's files, as Contacts shows them.
API.contacts[0] = {
  ...API.contacts[0],
  documents: API.home.landlord.documents,
};
API.contacts[1] = {
  ...API.contacts[1],
  photo_url: samplePhoto(),
  documents: [
    doc('d4', 'rahima-nid-front.jpg', 'image/jpeg', 350000),
    doc('d5', 'rahima-nid-back.jpg', 'image/jpeg', 340000),
  ],
};
API.rooms.rooms[1] = {
  ...API.rooms.rooms[1],
  photos: [
    { id: 'p3', url: sampleImage('#e7f1fb', 'Beds') },
    { id: 'p4', url: sampleImage('#dfe9e5', 'Window') },
  ],
};

/** Rooms once December comes: the landlord's ৳15,645 shared by 4. */
/** Room B with a third bed, so someone can be added. */
const ROOMS_WITH_A_FREE_BED = {
  ...API.rooms,
  rooms: API.rooms.rooms.map((room) =>
    room.id === 'r2' ? { ...room, beds: 3 } : room,
  ),
};

/** Room B with Maruf leaving after November, and Rabbi coming. */
const ROOMS_WITH_PLANS = {
  ...API.rooms,
  rooms: API.rooms.rooms.map((room) =>
    room.id === 'r2'
      ? {
          ...room,
          people: room.people.map((person) =>
            person.name === 'Maruf'
              ? { ...person, leaves_on: '2026-12-01' }
              : person,
          ),
          coming: [
            {
              membership_id: 'm1',
              name: 'Rabbi Hasan',
              since: '2026-12-01',
              leaves_on: null,
              photo_url: null,
            },
          ],
        }
      : room,
  ),
};

const ROOMS_EQUAL = {
  ...API.rooms,
  rooms: API.rooms.rooms.map((room) => ({ ...room, each_pays: '3911.25' })),
  rent_gap: null,
  rent_basis: 'equal',
  rent_basis_change: null,
  members: 4,
  share: '3911.25',
};

/** What Maruf, a member, gets: the same home without private details (B79). */
const MEMBER = {
  // Maruf paid ৳3,000, and ৳200 more waits (group 13).
  'home/summary': {
    ...API['home/summary'],
    i_paid: {
      total: '3000.00',
      fund: '2000.00',
      pocket: '1000.00',
      waiting: '200.00',
    },
  },
  // Hijam's ৳1,000 put in waits for Maruf, who got it (group 4).
  'entries/waiting': [
    moneyIn('e8', '2026-12-11', HIJAM, MARUF, '1000.00', 'waiting', {
      can_confirm: true,
    }),
  ],
  // Maruf sees everyone's groceries; he may withdraw his waiting one.
  entries: {
    ...API.entries,
    entries: GROCERIES.map((each) => ({
      ...each,
      can_confirm: false,
      can_withdraw: each.id === 'e2',
    })),
  },
  // Maruf: his own days, from today.
  meals: mealMonth({ m3: '2026-12-06' }, true),
  'meals/today': {
    ...API['meals/today'],
    sessions: API['meals/today'].sessions.map((session) => ({
      ...session,
      locked: Boolean(session.confirmed_by),
      can_undo: false,
    })),
    my_membership_id: 'm3',
  },
  me: {
    ...owner,
    membership: {
      ...owner.membership,
      id: 'm3',
      name: 'Maruf',
      role: 'member',
      added_by_name: 'Rabbi Hasan',
      room: {
        id: 'r2',
        name: 'Room B',
        since: '2026-11-01',
        leaves_on: null,
      },
    },
    homes: [{ ...homes[1], role: 'member' }],
  },
  home: {
    name: API.home.name,
    code: API.home.code,
    address: API.home.address,
    lease_started_on: API.home.lease_started_on,
    rent: API.home.rent,
    rents: API.home.rents,
    landlord_name: API.home.landlord.name,
    photos: API.home.photos ?? [],
  },
  members: API.members
    .filter((each) => each.status === 'active')
    .map(({ id, name, role, joined_on, room, photo_url, away_until }) => ({
      id,
      name,
      role,
      joined_on,
      room,
      photo_url,
      away_until,
    })),
  'bill-categories': API['bill-categories'].map((bill) =>
    bill.paid_to?.name === API.home.landlord.name
      ? { ...bill, paid_to: { ...bill.paid_to, phone: null } }
      : bill,
  ),
  contacts: API.contacts
    .filter((each) => each.kind !== 'landlord')
    .map(({ id, kind, name, methods, photo_url }) => ({
      id,
      kind,
      name,
      phones: methods.filter((method) => method.kind === 'phone'),
      photo_url,
    })),
};

/**
 * Maruf away today until 9 Dec, Hijam until 7 Dec (Phase 3c, B4, B6):
 * their meals today are Not eating; Maruf's own I'm away list.
 */
const AWAY = {
  ...MEMBER,
  'meals/today': {
    ...MEMBER['meals/today'],
    members: MEMBER['meals/today'].members.map((member) =>
      member.membership_id === 'm3'
        ? { ...member, away_until: '2026-12-09' }
        : member.membership_id === 'm2'
          ? { ...member, away_until: '2026-12-07' }
          : member,
    ),
    // Home's line and Maruf's buttons (B21-B23).
    away: [
      {
        id: 'a3',
        membership_id: 'm2',
        first_day: '2026-12-05',
        last_day: '2026-12-07',
      },
      {
        id: 'a1',
        membership_id: 'm3',
        first_day: '2026-12-06',
        last_day: '2026-12-09',
      },
      {
        id: 'a2',
        membership_id: 'm3',
        first_day: '2026-12-20',
        last_day: '2026-12-22',
      },
    ],
    my_planned_until: '2026-12-12',
  },
  'away-days': [
    {
      id: 'a2',
      membership_id: 'm3',
      first_day: '2026-12-20',
      last_day: '2026-12-22',
      note: null,
      status: 'approved',
      added_by: 'Maruf',
    },
    {
      id: 'a1',
      membership_id: 'm3',
      first_day: '2026-12-06',
      last_day: '2026-12-09',
      note: 'Visiting family in Sylhet',
      status: 'approved',
      added_by: 'Maruf',
    },
  ],
};

/** Maruf's away days as the owner sees them on his page (Phase 3c, B11). */
const STAFF_AWAY = [
  { ...AWAY['away-days'][0], added_by: 'Rabbi Hasan' },
  AWAY['away-days'][1],
];

/**
 * Group 5, as the keeper Maruf sees it (WebGroceryFund.html,
 * WebKeeperHome.html): he holds ৳140 and gave Hijam ৳500.
 */
const GIVEN_FUNDS = [
  {
    ...API.funds[0],
    total: '640.00',
    with_shoppers: [shopper(HIJAM, '500.00')],
    with_shoppers_total: '500.00',
  },
  API.funds[1],
];

/**
 * Group 5, as the shopper Maruf sees it (WebMemberHome.html): Hijam and
 * Rabbi hold the grocery fund; Maruf was given ৳500 and spent ৳420.
 */
const SHOPPER_FUNDS = [
  {
    ...API.funds[0],
    keepers: [],
    total: '640.00',
    running_low: false,
    holders: [
      holder(HIJAM, 'manager', '560.00'),
      holder(RABBI, 'owner', '0.00'),
    ],
    with_shoppers: [shopper(MARUF, '80.00', { not_spent: false })],
    with_shoppers_total: '80.00',
  },
  API.funds[1],
];

/**
 * Group 6, as Maruf, who keeps both funds, sees it (WebHandover.html,
 * WebKeeperHome.html): he holds ৳140 of the grocery fund and ৳1,000 of the
 * home fund; Rabbi holds ৳3,120 of the home fund.
 */
const HANDOVER_FUNDS = [
  {
    ...API.funds[0],
    running_low: false,
  },
  fund(HOME_FUND, {
    keepers: [{ id: 'm3', name: 'Maruf' }],
    total: '4120.00',
    holders: [
      holder(MARUF, 'keeper', '1000.00'),
      holder(HIJAM, 'manager', '0.00'),
      holder(RABBI, 'owner', '3120.00'),
    ],
  }),
];

/** The same, with Maruf's ৳1,000 handing to Rabbi, waiting (B30, B34). */
const HANDING_FUNDS = [
  HANDOVER_FUNDS[0],
  {
    ...HANDOVER_FUNDS[1],
    holders: [
      holder(MARUF, 'keeper', '1000.00', {
        locked: '1000.00',
        can_spend: '0.00',
        handing_to: [{ id: 'm1', name: 'Rabbi Hasan' }],
      }),
      holder(HIJAM, 'manager', '0.00'),
      holder(RABBI, 'owner', '3120.00'),
    ],
  },
];

/**
 * Group 15, as the keeper Maruf sees it: he gave Hijam ৳100, Rabbi hands him
 * ৳3,120 of the home fund and put ৳1,000 in, and Maruf recorded ৳500 of
 * Hijam's that Rabbi got; all wait.
 */
const WAITING_FUNDS = [
  {
    ...API.funds[0],
    holders: [
      holder(HIJAM, 'manager', '0.00'),
      holder(MARUF, 'keeper', '140.00', {
        locked: '100.00',
        can_spend: '40.00',
        handing_to: [{ id: 'm2', name: 'Hijam Shusil' }],
      }),
      holder(RABBI, 'owner', '0.00'),
    ],
    waiting: [
      moneyIn('w1', '2026-12-12', HIJAM, RABBI, '500.00', 'waiting', {
        created_by: 'Maruf',
        created_by_role: 'member',
        waiting_for: { id: 'm2', name: 'Hijam Shusil' },
        can_withdraw: true,
      }),
      moneyIn('w2', '2026-12-11', RABBI, MARUF, '1000.00', 'waiting', {
        can_confirm: true,
      }),
      moving('w3', 'give', HIJAM, MARUF, '100.00', {
        waiting_for: { id: 'm2', name: 'Hijam Shusil' },
        can_withdraw: true,
      }),
    ],
  },
  {
    ...API.funds[1],
    waiting: [
      moving('w4', 'handover', RABBI, MARUF, '3120.00', {
        fund: HOME_FUND,
        waiting_for: { id: 'm3', name: 'Maruf' },
        can_confirm: true,
      }),
    ],
  },
];

/** Hijam hands Rabbi ৳1,500 of the home fund, waiting for him. */
const HANDED_TO_ME = moving('v2', 'handover', HIJAM, RABBI, '1500.00', {
  fund: HOME_FUND,
  waiting_for: { id: 'm1', name: 'Rabbi Hasan' },
  can_confirm: true,
});

/**
 * Phase 5, group 11 (the Expenses and Funds mockup): both funds with cash
 * held and given, and December's money that moved.
 */
const FUNDS_PAGE = {
  funds: [
    fund(GROCERY_FUND, {
      total: '1720.00',
      holders: [
        holder(HIJAM, 'manager', '720.00'),
        holder(RABBI, 'owner', '500.00'),
      ],
      with_shoppers: [shopper(MARUF, '500.00')],
    }),
    fund(HOME_FUND, {
      total: '6950.00',
      holders: [
        holder(HIJAM, 'manager', '1500.00', {
          locked: '1500.00',
          can_spend: '0.00',
          handing_to: [{ id: 'm1', name: 'Rabbi Hasan' }],
        }),
        holder(RABBI, 'owner', '5450.00'),
      ],
      waiting: [HANDED_TO_ME],
    }),
  ],
  'entries/moves': {
    month: '2026-12-01',
    entries: [
      HANDED_TO_ME,
      moving('v1', 'give', MARUF, HIJAM, '500.00', {
        status: 'confirmed',
        created_by: 'Hijam Shusil',
      }),
      moving('v3', 'refund', HIJAM, RABBI, '500.00', {
        fund: HOME_FUND,
        status: 'confirmed',
        method: 'bkash',
        created_by: 'Rabbi Hasan',
      }),
      moneyIn('v4', '2026-12-06', MARUF, HIJAM, '2000.00', 'confirmed'),
      moneyIn('v5', '2026-12-02', MARUF, RABBI, '7500.00', 'confirmed', {
        fund: HOME_FUND,
        paid_for: 'rent',
        method: 'bkash',
        created_by: 'Rabbi Hasan',
      }),
      moneyIn('v6', '2026-12-01', RABBI, RABBI, '7500.00', 'confirmed', {
        fund: HOME_FUND,
        paid_for: 'rent',
        method: 'cash',
      }),
    ],
    next_cursor: null,
    people: [HIJAM, MARUF, RABBI].map(([id, name]) => ({ id, name })),
    totals: [
      fundTotals('f1', { put_in: '6000.00', spent: '4280.00' }),
      fundTotals('f2', {
        put_in: '23000.00',
        spent: '15550.00',
        refunded: '500.00',
      }),
    ],
  },
};

/**
 * Group 21: Rabbi made New sofa, which Maruf keeps, with ৳3,000 of the home
 * fund moved into it and ৳1,000 put in.
 */
const SOFA_PAGE = {
  funds: [
    ...FUNDS_PAGE.funds,
    fund(SOFA, {
      keepers: [{ id: 'm3', name: 'Maruf' }],
      total: '4000.00',
      holders: [
        holder(MARUF, 'keeper', '1000.00'),
        holder(HIJAM, 'manager', '0.00'),
        holder(RABBI, 'owner', '3000.00'),
      ],
    }),
  ],
  'entries/moves': {
    ...FUNDS_PAGE['entries/moves'],
    entries: [
      moving('v8', 'handover', RABBI, RABBI, '3000.00', {
        fund: HOME_FUND,
        to_fund: SOFA,
        status: 'confirmed',
      }),
      moneyIn('v9', '2026-12-12', HIJAM, MARUF, '1000.00', 'confirmed', {
        fund: SOFA,
        method: 'bkash',
      }),
      ...FUNDS_PAGE['entries/moves'].entries,
    ],
    totals: [
      fundTotals('f1', { put_in: '6000.00', spent: '4280.00' }),
      fundTotals('f2', {
        put_in: '23000.00',
        spent: '15550.00',
        refunded: '500.00',
        moved: '-3000.00',
      }),
      fundTotals('f3', { put_in: '1000.00', moved: '3000.00' }),
    ],
  },
};

/**
 * Group 23: New sofa, ৳600 of it given to Maruf for curtains, who was given
 * ৳500 of the grocery fund too.
 */
const ANY_FUND = {
  ...SOFA_PAGE,
  funds: [
    SHOPPER_FUNDS[0],
    SOFA_PAGE.funds[1],
    fund(SOFA, {
      ...SOFA_PAGE.funds[2],
      with_shoppers: [shopper(MARUF, '600.00', { given_for: 'Curtains' })],
      with_shoppers_total: '600.00',
    }),
  ],
};

/**
 * Phase 5, group 24: five funds the home made: one I (Rabbi) hold some of, one
 * with Maruf, one two people hold, one with a long name given out, one empty.
 */
const MANY_FUNDS = {
  ...SOFA_PAGE,
  funds: [
    ...SOFA_PAGE.funds,
    fund(
      { id: 'f4', kind: 'custom', name: 'Eid' },
      { total: '1200.00', holders: [holder(MARUF, 'keeper', '1200.00')] },
    ),
    fund(
      { id: 'f5', kind: 'custom', name: 'Fridge' },
      {
        total: '2500.50',
        holders: [
          holder(HIJAM, 'manager', '1500.50'),
          holder(MARUF, 'keeper', '1000.00'),
        ],
      },
    ),
    fund(
      { id: 'f6', kind: 'custom', name: 'Curtains for the big front room' },
      {
        total: '600.00',
        with_shoppers: [shopper(MARUF, '600.00', { given_for: 'Curtains' })],
        with_shoppers_total: '600.00',
      },
    ),
    fund({ id: 'f7', kind: 'custom', name: 'Trip' }, {}),
  ],
};

/** Money given to Maruf, and his own that Hijam recorded (group 15). */
const ASKS_MARUF = [
  moving('w5', 'give', MARUF, HIJAM, '500.00', {
    created_by: 'Hijam Shusil',
    waiting_for: { id: 'm3', name: 'Maruf' },
    can_confirm: true,
  }),
  moneyIn('w6', '2026-12-12', MARUF, RABBI, '1000.00', 'waiting', {
    created_by: 'Hijam Shusil',
    created_by_role: 'manager',
    waiting_for: { id: 'm3', name: 'Maruf' },
    can_confirm: true,
  }),
];

/** Maruf, as the owner reads him, still holding ৳1,140 (B32). */
const MARUF_HOLDS = API.members.map((each) =>
  each.id === 'm3' ? { ...each, still_holds: '1140.00' } : each,
);

/** Answers a page can give a path: none yet, or a failure (group 14). */
const HELD = Symbol('held');
const FAILS = Symbol('fails');

/** Every answer Home's cards wait for, as `answer`. */
const homeCards = (answer) =>
  Object.fromEntries(
    [
      'home/summary',
      'home/setup',
      'meals/today',
      'entries/waiting',
      'entries/updates',
      'funds',
    ].map((path) => [path, answer]),
  );

/** Who can pay, A to Z, and what each can spend, from the sample funds. */
function spendableBy(funds) {
  const of = (people, id) =>
    people.find((each) => each.id === id)?.can_spend ?? '0.00';
  const cashOf = (id) =>
    funds
      .map((each) => ({
        fund_id: each.id,
        held: of(each.holders, id),
        given: of(each.with_shoppers, id),
      }))
      .filter(({ held, given }) => Number(held) || Number(given));
  return {
    funds: funds.map(({ id, kind, name }) => ({ id, kind, name })),
    members: [HIJAM, MARUF, RABBI].map(([id, name]) => ({
      id,
      name,
      cash: cashOf(id),
    })),
  };
}

/** What Add expense chooses from (Phase 5, group 18): names, never phones. */
function choicesFrom(contacts, bills) {
  const asPayee = ({ id, name, kind }) => ({ id, name, kind });
  return {
    payees: contacts.map(asPayee),
    bills: bills.map(({ id, name, starting, paid_to }) => ({
      id,
      name,
      starting,
      paid_to: paid_to && !paid_to.left ? asPayee(paid_to) : null,
    })),
  };
}

/** A member's Home settings page. */
function asMember(name, path) {
  return { name: `member-${name}`, path, loggedIn: true, api: MEMBER };
}

/**
 * Each page: its name, its URL, whether someone is logged in, and what to
 * click (a tab), fill (a field, as [selector, text]) or select (a choice,
 * as [selector, value]) first, if anything;
 * `widths` and `height` when not the usual ones.
 */
/**
 * Phase 5, group 4 (WebGiveMoney.html, WebPayBill.html, WebMemberHome.html):
 * Rabbi holds the home fund; he gave Maruf ৳581 for October's service
 * charge, due 5 Nov. The cook's ৳2,500 is due this month.
 */
const SERVICE_CHARGE = {
  id: 'bl2',
  name: 'Service charge',
  month: '2026-10-01',
  due_on: '2026-11-05',
  note: null,
};
const BILL_FUNDS = [
  SHOPPER_FUNDS[0],
  fund(HOME_FUND, {
    total: '5581.00',
    holders: [holder(RABBI, 'owner', '5000.00')],
    with_shoppers: [
      shopper(MARUF, '581.00', {
        bill: SERVICE_CHARGE,
      }),
    ],
    with_shoppers_total: '581.00',
  }),
];
const toPayLine = (billId, category, month, dueOn, amount) => ({
  bill_id: billId,
  name: category.name,
  bill_category: {
    id: category.id,
    name: category.name,
    bill_class: category.bill_class,
    starting: category.starting,
  },
  month,
  due_on: dueOn,
  note: null,
  paid_to: category.paid_to,
  amount,
  estimated: false,
});
const [COOK_CATEGORY] = API['bill-categories'];
const SERVICE_CATEGORY = API['bill-categories'][6];
const BILLS_TO_PAY = {
  month: '2026-12-01',
  months: ['2026-11-01', '2026-12-01'],
  lines: [
    toPayLine('bl1', COOK_CATEGORY, '2026-12-01', '2026-12-31', '2500.00'),
  ],
  earlier: [
    {
      month: '2026-10-01',
      lines: [
        toPayLine(
          'bl2',
          SERVICE_CATEGORY,
          '2026-10-01',
          '2026-11-05',
          '581.00',
        ),
      ],
    },
  ],
  total: '3081.00',
  free_to_spend: '5500.00',
  short_by: null,
  can_pay: true,
};

/** Expenses reads what is still to pay (group 10); a member only looks. */
API['bills/to-pay'] = BILLS_TO_PAY;
MEMBER['bills/to-pay'] = { ...BILLS_TO_PAY, can_pay: false };

/** A bill paid on Expenses: `category` as the API's bills list it. */
const paidBill = (id, on, name, category, who, amount, changes = {}) =>
  grocery(id, on, null, who, amount, 'confirmed', {
    kind: 'bill',
    bill: null,
    bill_name: name,
    bill_category: {
      id: category.id,
      name: category.name,
      bill_class: category.bill_class,
      starting: category.starting,
    },
    paid_to: null,
    ...changes,
  });

/** December's groceries, bills and household things (group 10). */
const [, ELECTRICITY, , HOUSEHOLD, INTERNET] = API['bill-categories'];
const EXPENSES = {
  ...API.entries,
  entries: [
    paidBill('x1', '2026-12-13', 'Electricity', ELECTRICITY, RABBI, '1840.00', {
      pocket_part: '0.00',
      shared_part: '1840.00',
      shared_from: 'held',
      fund: HOME_FUND,
    }),
    ...GROCERIES,
    paidBill(
      'x2',
      '2026-12-04',
      'LED bulbs, extension cord',
      HOUSEHOLD,
      MARUF,
      '620.00',
    ),
    paidBill('x3', '2026-12-02', 'Internet', INTERNET, RABBI, '1050.00', {
      note: 'New router',
    }),
    // Group 12: these two count nowhere, so their amounts are struck through.
    grocery('x4', '2026-12-02', 'Rice', MARUF, '760.00', 'rejected', {
      reject_reason: 'amount_mismatch',
      reject_note: 'The receipt says 670.',
    }),
    grocery('x5', '2026-12-01', 'Soap', MARUF, '90.00', 'withdrawn'),
  ],
};
/**
 * Expenses with those rows, and what the server says was spent: the month's
 * in the summary, a filter's with its rows (groups 14 and 18).
 */
const spending = (total, groceries, bills, changes = {}) => ({
  entries: { ...EXPENSES, spent: { total, groceries, bills }, ...changes },
  'entries/summary': {
    ...API['entries/summary'],
    spent: { total, groceries, bills },
  },
});
const ALL_SPENDING = ['7090.00', '3580.00', '3510.00'];

/** To pay with a worked-out bill, and less cash than the bills (group 10). */
const TO_PAY_SHORT = {
  ...BILLS_TO_PAY,
  lines: [
    ...BILLS_TO_PAY.lines,
    {
      ...toPayLine(
        null,
        API['bill-categories'][5],
        '2026-12-01',
        null,
        '15645.00',
      ),
      estimated: true,
    },
  ],
  total: '18726.00',
  free_to_spend: '5500.00',
  short_by: '13226.00',
};
/** Rabbi adds an expense: he holds ৳5,000 of the home fund. */
const ADDS = {
  ...spending(...ALL_SPENDING),
  funds: BILL_FUNDS,
  'bills/to-pay': TO_PAY_SHORT,
};

/** One part of an expense paid by several people (group 25). */
const part = (id, who, amount, changes = {}) => ({
  id,
  member: { id: who[0], name: who[1] },
  amount,
  pocket_part: amount,
  shared_from: null,
  fund: null,
  money_back: '0.00',
  pending_correction: null,
  ...changes,
});
const FISH_PARTS = [
  part('p1', MARUF, '50.00'),
  part('p2', MARUF, '50.00', FROM_THE_FUND('50.00')),
  part('p3', HIJAM, '50.00'),
];
/** ৳150 of fish: Maruf's pocket and the grocery fund's cash, and Hijam's. */
const fish = (status, changes = {}, parts = FISH_PARTS) =>
  grocery('p1', '2026-12-13', 'Fish', MARUF, '50.00', status, {
    bill_name: null,
    split: { amount: '150.00', kept: '150.00', parts },
    history: [
      {
        at: '2026-12-13T15:02:00Z',
        by: 'Maruf',
        action: 'edited',
        changes: [
          {
            field: 'parts',
            old: [
              {
                member: 'Maruf',
                paid_from: 'pocket',
                fund: null,
                amount: '100.00',
              },
              {
                member: 'Hijam Shusil',
                paid_from: 'pocket',
                fund: null,
                amount: '50.00',
              },
            ],
            new: [
              {
                member: 'Maruf',
                paid_from: 'pocket',
                fund: null,
                amount: '50.00',
              },
              {
                member: 'Maruf',
                paid_from: 'held',
                fund: GROCERY_FUND,
                amount: '50.00',
              },
              {
                member: 'Hijam Shusil',
                paid_from: 'pocket',
                fund: null,
                amount: '50.00',
              },
            ],
          },
        ],
        reason: null,
        note: null,
      },
    ],
    receipt_url: RECEIPT_PHOTO,
    receipt_type: 'image/svg+xml',
    ...changes,
  });
/** Confirmed, Hijam's part with some returned and a correction waiting. */
const FISH_SINCE = fish('confirmed', {}, [
  ...FISH_PARTS.slice(0, 2),
  part('p3', HIJAM, '50.00', {
    money_back: '10.00',
    pending_correction: { id: 'c9', amount: '40.00' },
  }),
]);
const SPLIT_ROW = {
  ...spending(...ALL_SPENDING),
  entries: {
    ...EXPENSES,
    entries: [FISH_SINCE, ...EXPENSES.entries.slice(0, 4)],
  },
};

const PAGES = [
  // Phase 5, group 25: an expense paid by several people.
  {
    name: 'split-row',
    path: '/expenses',
    loggedIn: true,
    api: SPLIT_ROW,
    click: '[data-test-show-parts]',
  },
  {
    name: 'split-add',
    path: '/expenses?add=groceries',
    loggedIn: true,
    height: 1100,
    api: ADDS,
    click: '[data-test-add-part]',
    fill: ['[data-test-groceries-amount]', '150'],
    then: '[data-test-add-part]',
  },
  {
    name: 'split-entry',
    path: '/expenses/entries/p1',
    loggedIn: true,
    api: {
      'entries/p1': fish('waiting', {
        can_confirm: true,
        can_edit: true,
        can_delete: true,
      }),
    },
  },
  {
    name: 'split-edit',
    path: '/expenses/entries/p1',
    loggedIn: true,
    height: 1200,
    api: { 'entries/p1': fish('waiting', { can_edit: true }) },
    click: '[data-test-edit-entry]',
  },
  {
    name: 'split-part-edit',
    path: '/expenses/entries/p1',
    loggedIn: true,
    api: {
      'entries/p1': fish('confirmed', {
        can_correct: true,
        can_return: true,
        can_delete: true,
        spendable: { funds: STARTING_FUNDS, cash: [] },
      }),
    },
    click: '[data-test-edit-entry]',
  },
  {
    name: 'split-home',
    path: '/',
    loggedIn: true,
    api: {
      'entries/waiting': [fish('waiting', { can_confirm: true })],
      'entries/updates': [
        fish('confirmed', {
          member: { id: 'm1', name: 'Rabbi Hasan' },
          created_by: 'Maruf',
          decided_by: 'Hijam Shusil',
        }),
      ],
    },
  },
  // Phase 5, group 10: Expenses in one place, and its one form.
  {
    name: 'expenses-all',
    path: '/expenses',
    loggedIn: true,
    api: spending(...ALL_SPENDING),
  },
  // Group 14: a month with more expenses than one page.
  {
    name: 'expenses-long',
    path: '/expenses',
    loggedIn: true,
    api: spending(...ALL_SPENDING, { next_cursor: 'more' }),
  },
  // Group 13: the cards follow the filters.
  {
    name: 'expenses-of-maruf',
    path: '/expenses',
    loggedIn: true,
    api: spending('1600.00', '980.00', '620.00'),
    select: ['[data-test-filter-member]', 'm3'],
  },
  {
    name: 'expenses-rejected',
    path: '/expenses',
    loggedIn: true,
    api: spending('1100.00', '1100.00', '0.00'),
    select: ['[data-test-filter-status]', 'rejected'],
  },
  {
    name: 'expenses-to-pay',
    path: '/expenses?tab=to-pay',
    loggedIn: true,
    api: ADDS,
  },
  asMember('expenses-to-pay', '/expenses?tab=to-pay'),
  // Group 18: saved from a tab that doesn't list it.
  {
    name: 'expenses-saved',
    path: '/expenses?tab=groceries&add=household',
    loggedIn: true,
    api: {
      ...ADDS,
      ...spending(...ALL_SPENDING),
      files: { id: 'f9', url: '/api/v1/storage', fields: {} },
      storage: null,
      'entries/bills': EXPENSES.entries.find(({ id }) => id === 'x2'),
    },
    save: {
      fields: [
        ['[data-test-expense-note]', 'LED bulbs, extension cord'],
        ['[data-test-expense-amount]', '620'],
      ],
      button: '[data-test-save-expense]',
    },
  },
  {
    name: 'expense-groceries',
    path: '/expenses?add=groceries',
    loggedIn: true,
    height: 1000,
    api: ADDS,
  },
  {
    name: 'expense-items',
    path: '/expenses?add=groceries',
    loggedIn: true,
    height: 1000,
    api: ADDS,
    click: '[data-test-add-line]',
    fill: ['[data-test-line-price]', '1240'],
  },
  {
    name: 'expense-bill',
    path: '/expenses?add=bill',
    loggedIn: true,
    height: 1000,
    api: ADDS,
  },
  {
    name: 'expense-new-bill',
    path: '/expenses?add=bill',
    loggedIn: true,
    height: 1100,
    api: ADDS,
    select: ['[data-test-expense-bill]', 'another'],
    then: '[data-test-expense-save-bill]',
  },
  {
    name: 'expense-bill-unpaid',
    path: '/expenses?add=bill',
    loggedIn: true,
    height: 1000,
    api: ADDS,
    select: ['[data-test-expense-bill]', 'b2'],
    then: '[data-test-expense-paid="no"]',
  },
  {
    name: 'expense-mark-paid',
    path: '/expenses?tab=to-pay&add=bill&bill=bl1',
    loggedIn: true,
    height: 1000,
    api: ADDS,
    select: ['[data-test-expense-paid-from]', 'f2'],
  },
  {
    name: 'expense-mark-estimated',
    path: '/expenses?tab=to-pay&add=bill&bill=b6.2026-12-01',
    loggedIn: true,
    height: 1000,
    api: ADDS,
  },
  {
    ...asMember('expense-household', '/expenses?add=household'),
    height: 1000,
  },
  // Phase 5, group 16: Paid to on every expense, and someone new.
  {
    name: 'expense-someone-new',
    path: '/expenses?add=groceries',
    loggedIn: true,
    height: 1100,
    api: ADDS,
    select: ['[data-test-expense-paid-to]', 'new'],
  },
  // Phase 5, group 15: Something else, saved to our bills by the owner.
  {
    name: 'expense-other',
    path: '/expenses?add=other',
    loggedIn: true,
    height: 1000,
    api: ADDS,
    fill: ['[data-test-expense-bill-name]', 'Eid party'],
    then: '[data-test-expense-save-bill]',
  },
  {
    ...asMember('expense-other', '/expenses?add=other'),
    height: 1000,
  },
  // Phase 4, group 2: Expenses' groceries, the reject dialog, and Meals'
  // cost per meal once groceries are confirmed.
  { name: 'expenses', path: '/expenses', loggedIn: true, height: 1000 },
  {
    name: 'expenses-reject',
    path: '/expenses',
    loggedIn: true,
    click: '[data-test-reject-entry="e2"]',
  },
  { ...asMember('expenses', '/expenses'), height: 1000 },
  // Phase 4, group 3: who keeps each fund.
  { name: 'keepers', path: '/settings/funds', loggedIn: true },
  asMember('keepers', '/settings/funds'),
  // Phase 5, group 11: Funds, and Move money's Put money in; the grocery
  // fund says what it is for, and Something else asks for the words.
  { name: 'funds', path: '/funds', loggedIn: true, api: FUNDS_PAGE },
  { ...asMember('funds', '/funds'), height: 1300 },
  // Phase 5, group 17: a month with more moves than one page.
  {
    name: 'funds-long',
    path: '/funds',
    loggedIn: true,
    api: {
      ...FUNDS_PAGE,
      'entries/moves': { ...FUNDS_PAGE['entries/moves'], next_cursor: 'more' },
    },
  },
  {
    name: 'funds-put',
    path: '/funds?move=put',
    loggedIn: true,
    api: FUNDS_PAGE,
  },
  asMember('funds-put', '/funds?move=put&fund=grocery'),
  {
    ...asMember('funds-put-other', '/funds?move=put&fund=home'),
    click: '[data-test-payment-purpose="other"]',
  },
  // Phase 4, group 4: Add groceries paid from the fund and the pocket.
  {
    ...asMember('expense-fund-part', '/expenses?add=groceries'),
    height: 1000,
    select: ['[data-test-groceries-paid-from]', 'f1'],
  },
  // Phase 4, group 5: money given for groceries, on Funds, Give money and
  // Home, for the keeper who gave it and the shopper.
  {
    name: 'funds-given',
    path: '/funds',
    loggedIn: true,
    height: 1400,
    api: { funds: GIVEN_FUNDS },
  },
  {
    ...asMember('funds-give', '/funds?move=give'),
    api: { ...MEMBER, funds: GIVEN_FUNDS },
  },
  {
    ...asMember('home-keeper-given', '/'),
    height: 1200,
    api: { ...MEMBER, funds: GIVEN_FUNDS },
  },
  {
    ...asMember('home-given', '/'),
    height: 1200,
    api: { ...MEMBER, 'entries/waiting': [], funds: SHOPPER_FUNDS },
  },
  {
    ...asMember('funds-hand-back', '/funds?move=hand&fund=grocery-given'),
    api: { ...MEMBER, 'entries/waiting': [], funds: SHOPPER_FUNDS },
  },
  // Phase 5, group 4: money given for a bill, on Give money, Add expense
  // and Maruf's Home.
  {
    name: 'funds-give-bill',
    path: '/funds?move=give&bill=bl1',
    loggedIn: true,
    height: 1100,
    api: { funds: BILL_FUNDS, 'bills/to-pay': BILLS_TO_PAY },
  },
  {
    name: 'funds-give-new-bill',
    path: '/funds?move=give&bill=bl1',
    loggedIn: true,
    height: 1100,
    api: { funds: BILL_FUNDS, 'bills/to-pay': BILLS_TO_PAY },
    select: ['[data-test-give-bill]', 'another'],
    then: '[data-test-expense-save-bill]',
  },
  {
    ...asMember(
      'expense-pay-given',
      '/expenses?add=bill&bill=bl2&from=home-given',
    ),
    height: 1000,
    api: { ...MEMBER, funds: BILL_FUNDS },
  },
  {
    ...asMember('home-given-bill', '/'),
    height: 1200,
    api: { ...MEMBER, 'entries/waiting': [], funds: BILL_FUNDS },
  },
  {
    ...asMember('funds-shopper', '/funds'),
    height: 1300,
    api: { ...MEMBER, 'entries/waiting': [], funds: SHOPPER_FUNDS },
  },
  {
    ...asMember('expense-given-part', '/expenses?add=groceries'),
    height: 1000,
    api: { ...MEMBER, 'entries/waiting': [], funds: SHOPPER_FUNDS },
    select: ['[data-test-groceries-paid-from]', 'f1-given'],
  },
  // Phase 4, group 6: Hand over cash, for a keeper and for the owner
  // moving cash between the funds; Home's home fund card and stat cards; a
  // handover on Funds; and removing someone who still holds.
  {
    ...asMember('funds-hand', '/funds?move=hand&fund=home'),
    api: { ...MEMBER, funds: HANDOVER_FUNDS },
    fill: ['[data-test-hand-amount]', '1000'],
    select: ['[data-test-hand-to]', 'm1'],
  },
  {
    name: 'funds-hand-move',
    path: '/funds?move=hand',
    loggedIn: true,
    api: { funds: HANDOVER_FUNDS },
    click: '[data-test-hand-where="f1"]',
  },
  // Phase 5, group 21: a fund the home made, on Funds, Put money in, Hand
  // over cash and Fund keepers, with its Rename and Close popups.
  { name: 'new-fund', path: '/funds', loggedIn: true, api: SOFA_PAGE },
  {
    ...asMember('new-fund', '/funds?move=put'),
    api: { ...MEMBER, ...SOFA_PAGE },
  },
  {
    name: 'new-fund-put',
    path: '/funds?move=put',
    loggedIn: true,
    api: SOFA_PAGE,
    click: '[data-test-put-in-fund="new"]',
    fill: ['[data-test-new-fund-name]', 'Trip to Sylhet'],
  },
  {
    name: 'new-fund-hand',
    path: '/funds?move=hand&fund=home',
    loggedIn: true,
    api: SOFA_PAGE,
    click: '[data-test-hand-where="new"]',
    fill: ['[data-test-new-fund-name]', 'Trip to Sylhet'],
  },
  {
    name: 'new-fund-keepers',
    path: '/settings/funds',
    loggedIn: true,
    api: SOFA_PAGE,
  },
  {
    ...asMember('new-fund-keepers', '/settings/funds'),
    api: { ...MEMBER, ...SOFA_PAGE },
  },
  {
    name: 'new-fund-rename',
    path: '/settings/funds',
    loggedIn: true,
    api: SOFA_PAGE,
    click: '[data-test-rename-fund]',
  },
  {
    name: 'new-fund-close',
    path: '/settings/funds',
    loggedIn: true,
    api: SOFA_PAGE,
    click: '[data-test-close-fund]',
  },
  // Phase 5, group 24: many funds, a line each, and one open.
  { name: 'many-funds', path: '/funds', loggedIn: true, api: MANY_FUNDS },
  {
    name: 'many-funds-open',
    path: '/funds',
    loggedIn: true,
    api: MANY_FUNDS,
    click: '[data-test-fund-card="f3"] summary',
  },
  // Phase 5, group 23: money from any fund, on Give money, Home, Add expense
  // and the page of an entry a closed fund paid.
  {
    name: 'any-fund-give',
    path: '/funds?move=give',
    loggedIn: true,
    height: 1000,
    api: ANY_FUND,
  },
  {
    name: 'any-fund-give-other',
    path: '/funds?move=give',
    loggedIn: true,
    height: 1000,
    api: ANY_FUND,
    click: '[data-test-give-for="other"]',
  },
  {
    ...asMember('any-fund-home', '/'),
    height: 1300,
    api: { ...MEMBER, 'entries/waiting': [], ...ANY_FUND },
  },
  {
    ...asMember(
      'any-fund-pay',
      '/expenses?add=bill&name=Curtains&from=f3-given',
    ),
    height: 1100,
    api: { ...MEMBER, ...ANY_FUND },
  },
  {
    name: 'any-fund-closed',
    path: '/expenses/entries/e1',
    loggedIn: true,
    api: {
      'entries/e1': {
        ...ENTRY_PAGE,
        status: 'confirmed',
        pocket_part: '0.00',
        shared_part: '1240.00',
        shared_from: 'held',
        fund: SOFA,
        can_withdraw: false,
        can_edit: false,
        can_delete: false,
        spendable: null,
        cant_change: "New sofa is closed, so what it paid for can't change.",
      },
    },
  },
  {
    ...asMember('home-handing', '/'),
    height: 1300,
    api: { ...MEMBER, funds: HANDING_FUNDS },
  },
  {
    name: 'funds-handing',
    path: '/funds',
    loggedIn: true,
    height: 1400,
    api: { funds: HANDING_FUNDS },
  },
  // Phase 4, group 15: whose turn it is on Funds, and what a member
  // is asked to confirm on Home.
  {
    ...asMember('funds-waiting', '/funds'),
    height: 1400,
    api: { ...MEMBER, funds: WAITING_FUNDS },
  },
  {
    ...asMember('home-asked-to-confirm', '/'),
    height: 1200,
    api: { ...MEMBER, 'entries/waiting': ASKS_MARUF },
  },
  {
    ...asMember('reject-my-money', '/'),
    api: { ...MEMBER, 'entries/waiting': ASKS_MARUF },
    click: '[data-test-reject-entry="w6"]',
  },
  {
    name: 'member-deactivate-holds',
    path: '/members/m3',
    loggedIn: true,
    api: { members: MARUF_HOLDS },
    click: '[data-test-deactivate="Maruf"]',
  },
  {
    name: 'keepers-holds',
    path: '/settings/funds',
    loggedIn: true,
    api: { funds: HANDOVER_FUNDS, members: MARUF_HOLDS },
  },
  {
    name: 'meals-cost',
    path: '/meals',
    loggedIn: true,
    height: 1400,
    api: {
      meals: {
        ...API.meals,
        groceries: '3580.00',
        cost_per_meal: (3580 / Number(API.meals.billable_meals)).toFixed(2),
        cost_total: '3580.00',
        members: API.meals.members.map((each) => ({
          ...each,
          cost: (
            (Number(each.billable) * 3580) /
            Number(API.meals.billable_meals)
          ).toFixed(2),
        })),
      },
    },
  },
  // Phase 4, group 9: an entry's page (WebEntryHistory.html), with its
  // Edit form and Delete dialog.
  { name: 'entry', path: '/expenses/entries/e1', loggedIn: true },
  {
    name: 'entry-edit',
    path: '/expenses/entries/e1',
    loggedIn: true,
    click: '[data-test-edit-entry]',
  },
  {
    name: 'entry-delete',
    path: '/expenses/entries/e1',
    loggedIn: true,
    click: '[data-test-delete-entry]',
  },
  // Phase 5, group 5: a rejected entry has Fix and send again for its
  // sender, opening its form with a new receipt required.
  ...['entry-rejected', 'entry-fix'].map((name) => ({
    name,
    path: '/expenses/entries/e1',
    loggedIn: true,
    ...(name === 'entry-fix' ? { click: '[data-test-fix-entry]' } : {}),
    api: { 'entries/e1': REJECTED_ENTRY },
  })),
  // Phase 5, group 6: an entry with a return, its Return or exchange
  // (WebReturn.html) with something taken instead, and the return's page.
  {
    name: 'entry-returns',
    path: '/expenses/entries/e1',
    loggedIn: true,
    api: { 'entries/e1': RETURNED_ENTRY },
  },
  {
    name: 'return-page',
    path: '/expenses/entries/e1/return',
    loggedIn: true,
    click: '[data-test-return-took]',
    api: { 'entries/e1': RETURNED_ENTRY },
  },
  {
    name: 'entry-return',
    path: '/expenses/entries/r1',
    loggedIn: true,
    api: { 'entries/r1': A_RETURN },
  },
  // Phase 5, group 7: a member's Send correction, its correction pending
  // on the entry and in Expenses, the correction's own page, the replaced
  // version, and the owner's Edit of a payment and a bill paid.
  ...['entry-confirmed', 'entry-correct'].map((name) => ({
    ...asMember(name, '/expenses/entries/e1'),
    ...(name === 'entry-correct' ? { click: '[data-test-correct-entry]' } : {}),
    api: { ...MEMBER, 'entries/e1': CORRECTABLE },
  })),
  {
    ...asMember('entry-correction-pending', '/expenses/entries/e1'),
    api: { ...MEMBER, 'entries/e1': CORRECTED },
  },
  {
    name: 'expenses-correction-pending',
    path: '/expenses',
    loggedIn: true,
    height: 1000,
    api: {
      entries: { ...API.entries, entries: [CORRECTED, ...GROCERIES.slice(1)] },
    },
  },
  {
    name: 'entry-correction',
    path: '/expenses/entries/k1',
    loggedIn: true,
    api: { 'entries/k1': CORRECTION },
  },
  {
    name: 'entry-replaced',
    path: '/expenses/entries/e1',
    loggedIn: true,
    api: {
      'entries/e1': { ...CORRECTED, status: 'replaced', replaced_by: 'k1' },
    },
  },
  {
    name: 'home-correction',
    path: '/',
    loggedIn: true,
    api: { 'entries/waiting': [CORRECTION] },
  },
  {
    ...asMember('home-corrected', '/'),
    api: {
      ...MEMBER,
      'entries/updates': [
        {
          ...CORRECTION,
          amount: '680.00',
          previous_amount: '860.00',
          status: 'confirmed',
          created_by: 'Rabbi Hasan',
        },
      ],
    },
  },
  {
    name: 'entry-correct-payment',
    path: '/expenses/entries/p1',
    loggedIn: true,
    click: '[data-test-edit-entry]',
    api: { 'entries/p1': CORRECTABLE_PAYMENT },
  },
  {
    name: 'entry-correct-bill',
    path: '/expenses/entries/b1',
    loggedIn: true,
    click: '[data-test-edit-entry]',
    api: { 'entries/b1': CORRECTABLE_BILL },
  },
  // Phase 5, group 8: Refund a member, over Funds' list with a refund
  // waiting and one not received, and on the member's Home.
  {
    name: 'funds-refund',
    path: '/funds?move=refund',
    loggedIn: true,
    api: {
      funds: FUNDS_PAGE.funds,
      entries: {
        ...API.entries,
        entries: [
          REFUND,
          CORRECTABLE_PAYMENT,
          {
            ...REFUND,
            id: 'x2',
            status: 'rejected',
            waiting_for: null,
            reject_reason: 'not_received',
            can_withdraw: false,
          },
        ],
      },
    },
  },
  {
    ...asMember('home-refund', '/'),
    api: {
      ...MEMBER,
      'entries/waiting': [
        { ...REFUND, can_confirm: true, can_withdraw: false },
      ],
    },
  },
  {
    ...asMember('home-refund-not-received', '/'),
    click: '[data-test-reject-entry="x1"]',
    api: {
      ...MEMBER,
      'entries/waiting': [
        { ...REFUND, can_confirm: true, can_withdraw: false },
      ],
    },
  },
  // Group 11: a PDF receipt shows as a tile.
  {
    name: 'entry-pdf',
    path: '/expenses/entries/e1',
    loggedIn: true,
    api: {
      'entries/e1': {
        ...ENTRY_PAGE,
        receipt_url: null,
        receipt_type: 'application/pdf',
      },
    },
  },
  {
    name: 'entry-deleted',
    path: '/expenses/entries/e1',
    loggedIn: true,
    api: {
      'entries/e1': {
        ...ENTRY_PAGE,
        status: 'deleted',
        delete_reason: 'entered_twice',
        delete_note: 'Same as the 11 Dec one.',
        can_withdraw: false,
        can_edit: false,
        can_delete: false,
        spendable: null,
        history: [
          {
            at: '2026-12-12T16:10:00Z',
            by: 'Rabbi Hasan',
            action: 'deleted',
            changes: [],
            reason: 'entered_twice',
            note: 'Same as the 11 Dec one.',
          },
          ...ENTRY_PAGE.history,
        ],
      },
    },
  },
  // Phase 4, group 10: Home's Quick actions → Add expense, and a
  // member's Your entries.
  {
    name: 'home-quick-add',
    path: '/',
    loggedIn: true,
    click: '[data-test-quick-add-expense]',
  },
  {
    name: 'member-home-updates',
    path: '/',
    loggedIn: true,
    api: {
      ...MEMBER,
      'entries/updates': [
        grocery(
          'e2',
          '2026-12-12',
          'Potatoes, onions, eggs',
          MARUF,
          '450.00',
          'rejected',
          {
            decided_by: 'Hijam Shusil',
            reject_reason: 'receipt_unclear',
            reject_note: 'The total is cut off in the photo.',
          },
        ),
        grocery('e6', '2026-12-10', 'Fish', MARUF, '620.00', 'deleted', {
          delete_reason: 'entered_twice',
          delete_note: null,
        }),
        // Group 11: groceries Rabbi recorded as bought by Maruf.
        grocery('e9', '2026-12-13', 'Eggs, dal', MARUF, '380.00', 'confirmed', {
          created_by: 'Rabbi Hasan',
          decided_by: 'Rabbi Hasan',
        }),
      ],
    },
  },
  { name: 'log-in', path: '/log-in', loggedIn: false },
  {
    name: 'create-home',
    path: '/log-in',
    loggedIn: false,
    click: '[data-test-auth-tab="create-home"]',
  },
  {
    name: 'log-in-code',
    path: '/log-in',
    loggedIn: false,
    fill: ['[data-test-log-in-contact]', '01712 345678'],
    then: '[data-test-log-in-send-code]',
  },
  {
    name: 'create-home-code',
    path: '/log-in',
    loggedIn: false,
    click: '[data-test-auth-tab="create-home"]',
    fill: ['[data-test-sign-up-contact]', '01712 345678'],
    then: '[data-test-sign-up-send-code]',
  },
  {
    name: 'log-in-code-expired',
    path: '/log-in',
    loggedIn: false,
    fill: ['[data-test-log-in-contact]', '01712 345678'],
    then: '[data-test-log-in-send-code]',
    pass: '05:00',
  },
  { name: 'home', path: '/', loggedIn: true },
  {
    name: 'home-meal-cell',
    path: '/',
    loggedIn: true,
    click: '[data-test-meal-open]',
  },
  {
    name: 'home-home-guests',
    path: '/',
    loggedIn: true,
    click: '[data-test-home-guests-open]',
  },
  {
    name: 'home-plan-days',
    path: '/',
    loggedIn: true,
    click: '[data-test-plan-days]',
  },
  {
    name: 'home-alone',
    path: '/',
    loggedIn: true,
    api: {
      'meals/today': {
        ...API['meals/today'],
        sessions: API['meals/today'].sessions.map((session) => ({
          ...session,
          cook_for: '0.0',
        })),
        cook_for_total: '0.0',
        members: [todayMember('m1', 'Rabbi Hasan', '0.0', '0.0')],
      },
    },
  },
  { name: 'meals', path: '/meals', loggedIn: true, height: 1400 },
  {
    name: 'meals-cell',
    path: '/meals',
    loggedIn: true,
    click: '[data-test-cell="m3:s2:2026-12-04"]',
  },
  {
    name: 'meals-guests',
    path: '/meals',
    loggedIn: true,
    click: '[data-test-home-guests="2026-12-06"]',
  },
  {
    // Plan days on Meals, for chosen members (B77, B78).
    name: 'meals-plan-days',
    path: '/meals',
    loggedIn: true,
    click: '[data-test-plan-days]',
    then: '[data-test-plan-whose="chosen"]',
  },
  { ...asMember('meals', '/meals'), height: 1400 },
  {
    // Lunch has closed and nobody confirmed it (B36).
    name: 'member-home-closed',
    path: '/',
    loggedIn: true,
    api: {
      ...MEMBER,
      'meals/today': {
        ...MEMBER['meals/today'],
        sessions: MEMBER['meals/today'].sessions.map((session) =>
          session.name === 'Lunch'
            ? { ...session, confirmed_by: null, confirmed_at: null }
            : session,
        ),
      },
    },
  },
  {
    // Maruf asked to change his closed lunch; nobody has decided (B40).
    name: 'member-home-asked',
    path: '/',
    loggedIn: true,
    api: {
      ...MEMBER,
      'meals/today': {
        ...MEMBER['meals/today'],
        sessions: MEMBER['meals/today'].sessions.map((session) =>
          session.name === 'Lunch'
            ? {
                ...session,
                confirmed_by: null,
                confirmed_at: null,
                my_request: 'pending',
              }
            : session,
        ),
      },
    },
  },
  // Maruf and Hijam are away today (Phase 3c, B4, B6).
  { name: 'member-home-away', path: '/', loggedIn: true, api: AWAY },
  {
    // The I'm away popup, with his away days (B1).
    name: 'member-home-away-dialog',
    path: '/',
    loggedIn: true,
    click: '[data-test-away-days]',
    api: AWAY,
  },
  {
    // His request waiting and one declined, with their tags (B15).
    name: 'member-home-away-requests',
    path: '/',
    loggedIn: true,
    click: '[data-test-away-days]',
    api: {
      ...AWAY,
      'away-days': [
        ...AWAY['away-days'],
        { ...API['away-days/requests'][0] },
        {
          ...API['away-days/requests'][0],
          id: 'a4',
          first_day: '2026-11-28',
          last_day: '2026-11-28',
          note: null,
          status: 'declined',
        },
      ],
    },
  },
  {
    // The Ask to change popup on his closed lunch (B40).
    name: 'member-home-ask',
    path: '/',
    loggedIn: true,
    click: '[data-test-ask-change="s2"]',
    api: {
      ...MEMBER,
      'meals/today': {
        ...MEMBER['meals/today'],
        sessions: MEMBER['meals/today'].sessions.map((session) =>
          session.name === 'Lunch'
            ? { ...session, confirmed_by: null, confirmed_at: null }
            : session,
        ),
      },
    },
  },
  { name: 'choose-home', path: '/choose-home', loggedIn: true },
  {
    name: 'home-switcher',
    path: '/',
    loggedIn: true,
    click: '[data-test-home-switcher]:visible',
  },
  { name: 'members', path: '/members', loggedIn: true },
  {
    name: 'members-add',
    path: '/members',
    loggedIn: true,
    click: '[data-test-add-member]',
  },
  { name: 'member-page', path: '/members/m2', loggedIn: true },
  { name: 'member-page-no-id', path: '/members/m3', loggedIn: true },
  {
    // Maruf's Away days card, one added by Rabbi (Phase 3c, B11).
    name: 'member-page-away',
    path: '/members/m3',
    loggedIn: true,
    api: { 'away-days': STAFF_AWAY },
  },
  {
    // Add away days on his card, past days allowed (B12).
    name: 'member-page-away-add',
    path: '/members/m3',
    loggedIn: true,
    click: '[data-test-away-add]',
    api: { 'away-days': STAFF_AWAY },
  },
  {
    name: 'member-page-photo',
    path: '/members/m2',
    loggedIn: true,
    click: '[data-test-view-person-photo]',
  },
  {
    name: 'member-page-room',
    path: '/members/m3',
    loggedIn: true,
    click: '[data-test-change-room]',
  },
  {
    name: 'member-page-id',
    path: '/members/m2',
    loggedIn: true,
    click: '[data-test-change-id]',
  },
  {
    name: 'member-edit',
    path: '/members',
    loggedIn: true,
    click: '[data-test-edit-member="Maruf"]',
  },
  { name: 'profile', path: '/profile', loggedIn: true },
  {
    name: 'profile-edit',
    path: '/profile',
    loggedIn: true,
    click: '[data-test-edit-profile]',
  },
  {
    name: 'profile-new-phone',
    path: '/profile',
    loggedIn: true,
    click: '[data-test-change-my-contact]',
    fill: ['[data-test-contact-input="phone"]', '01912345678'],
  },
  {
    name: 'profile-code',
    path: '/profile',
    loggedIn: true,
    click: '[data-test-change-my-contact]',
    fill: ['[data-test-contact-input="phone"]', '01912345678'],
    then: '[data-test-contact-send-code="phone"]',
  },
  { name: 'rules', path: '/settings/rules', loggedIn: true },
  {
    // The "Add a session" popup on the Meal sessions card (B50).
    name: 'rules-add-session',
    path: '/settings/rules',
    loggedIn: true,
    click: '[data-test-add-session]',
  },
  {
    // Remove asks first (B53).
    name: 'rules-remove-session',
    path: '/settings/rules',
    loggedIn: true,
    click: '[data-test-remove-session="s0"]',
  },
  { name: 'rooms', path: '/settings/rooms', loggedIn: true },
  {
    name: 'rules-equal',
    path: '/settings/rules',
    loggedIn: true,
    click:
      '[data-test-rule="rent_basis"] label:has([data-test-choice="equal"])',
  },
  { name: 'home-landlord', path: '/settings/home', loggedIn: true },
  {
    name: 'home-edit',
    path: '/settings/home',
    loggedIn: true,
    click: '[data-test-edit-home]',
  },
  {
    name: 'landlord-edit',
    path: '/settings/home',
    loggedIn: true,
    click: '[data-test-edit-landlord]',
  },
  {
    name: 'home-landlord-new',
    path: '/settings/home',
    loggedIn: true,
    api: {
      home: {
        ...API.home,
        address: null,
        lease_started_on: null,
        rent: null,
        rents: [],
        rent_change_months: [],
        landlord: null,
        photos: [],
      },
    },
  },
  {
    name: 'rent-change',
    path: '/settings/home',
    loggedIn: true,
    click: '[data-test-change-rent]',
  },
  {
    name: 'home-photo-view',
    path: '/settings/home',
    loggedIn: true,
    click: '[data-test-view-photo]',
  },
  {
    name: 'landlord-photo-view',
    path: '/settings/home',
    loggedIn: true,
    click: '[data-test-landlord-photo]',
  },
  {
    name: 'home-photo-remove',
    path: '/settings/home',
    loggedIn: true,
    click: '[data-test-remove-photo]',
  },
  {
    name: 'rent-change-remove',
    path: '/settings/home',
    loggedIn: true,
    click: '[data-test-remove-rent-change]',
  },
  {
    name: 'rules-waiting',
    path: '/settings/rules',
    loggedIn: true,
    api: {
      'home/rules': {
        ...API['home/rules'],
        rent_basis: 'equal',
        rent_basis_change: { rent_basis: 'equal', starts_on: '2026-12-01' },
      },
    },
  },
  { name: 'bills', path: '/settings/bills', loggedIn: true },
  {
    name: 'bill-add',
    path: '/settings/bills',
    loggedIn: true,
    click: '[data-test-add-bill]',
  },
  { name: 'contacts', path: '/contacts', loggedIn: true },
  {
    name: 'contacts-past',
    path: '/contacts',
    loggedIn: true,
    click: '[data-test-contacts-tab="past"]',
  },
  {
    name: 'contact-return',
    path: '/contacts',
    loggedIn: true,
    click: '[data-test-contacts-tab="past"]',
    then: '[data-test-reactivate-contact]',
  },
  {
    name: 'contact-add-files',
    path: '/contacts',
    loggedIn: true,
    click: '[data-test-add-contact]',
    upload: ['[data-test-add-document] input', 'contract.pdf'],
  },
  { name: 'contact-page', path: '/contacts/c1', loggedIn: true },
  { name: 'contact-page-landlord', path: '/contacts/c0', loggedIn: true },
  {
    name: 'contact-edit',
    path: '/contacts',
    loggedIn: true,
    click: '[data-test-edit-contact="Rahima Begum"]',
  },
  {
    name: 'rooms-equal',
    path: '/settings/rooms',
    loggedIn: true,
    api: { rooms: ROOMS_EQUAL },
  },
  {
    name: 'room-edit-equal',
    path: '/settings/rooms',
    loggedIn: true,
    click: '[data-test-edit-room="Room B"]',
    api: { rooms: ROOMS_EQUAL },
  },
  {
    name: 'room-edit',
    path: '/settings/rooms',
    loggedIn: true,
    click: '[data-test-edit-room="Room B"]',
  },
  {
    name: 'room-add',
    path: '/settings/rooms',
    loggedIn: true,
    click: '[data-test-add-room]',
    then: '[data-test-add-person]',
  },
  { name: 'room-page', path: '/settings/rooms/r2', loggedIn: true },
  {
    name: 'room-page-equal',
    path: '/settings/rooms/r1',
    loggedIn: true,
    api: { rooms: ROOMS_EQUAL },
  },
  {
    name: 'room-page-edit',
    path: '/settings/rooms/r2',
    loggedIn: true,
    click: '[data-test-edit-this-room]',
  },
  {
    name: 'room-page-person',
    path: '/settings/rooms/r2',
    loggedIn: true,
    api: { rooms: ROOMS_WITH_A_FREE_BED },
    click: '[data-test-add-person]',
  },
  {
    name: 'room-page-plans',
    path: '/settings/rooms/r2',
    loggedIn: true,
    api: { rooms: ROOMS_WITH_PLANS },
  },
  {
    name: 'room-page-remove',
    path: '/settings/rooms/r2',
    loggedIn: true,
    api: { rooms: ROOMS_EQUAL },
    click: '[data-test-remove-person="Maruf"]',
  },
  {
    name: 'member-no-room',
    path: '/members/m3',
    loggedIn: true,
    api: {
      rooms: { ...ROOMS_EQUAL, sharers_without_room: ['Maruf'] },
      members: API.members.map((each) =>
        each.name === 'Maruf'
          ? { ...each, room: null, shares_rent: true }
          : each.name === 'Hijam Shusil'
            ? {
                ...each,
                room: { ...each.room, leaves_on: '2026-12-01' },
                coming_room: {
                  id: 'r1',
                  name: 'Room A',
                  since: '2026-12-01',
                  leaves_on: null,
                },
              }
            : each,
      ),
    },
    click: '[data-test-change-room]',
  },
  {
    name: 'room-page-new-person',
    path: '/settings/rooms/r2',
    loggedIn: true,
    api: { rooms: ROOMS_WITH_A_FREE_BED },
    click: '[data-test-add-person]',
    then: '[data-test-new-person]',
  },
  {
    name: 'profile-id-view',
    path: '/profile',
    loggedIn: true,
    click: '[data-test-id-document-view]',
  },
  {
    name: 'first-check',
    path: '/welcome',
    loggedIn: true,
    api: {
      me: {
        ...owner,
        membership: {
          ...owner.membership,
          name: 'Maruf',
          role: 'member',
          added_by_name: 'Rabbi Hasan',
          details_checked: false,
          room: {
            id: 'r2',
            name: 'Room B',
            since: '2026-11-01',
            leaves_on: null,
          },
        },
      },
    },
  },
  {
    name: 'member-edit-locked',
    path: '/members',
    loggedIn: true,
    click: '[data-test-edit-member="Hijam Shusil"]',
  },
  asMember('home', '/'),
  // Phase 4, group 14: Home before its cards are answered, and when they
  // can't load.
  { name: 'home-loading', path: '/', loggedIn: true, api: homeCards(HELD) },
  { name: 'home-failing', path: '/', loggedIn: true, api: homeCards(FAILS) },
  {
    ...asMember('home-failing', '/'),
    api: { ...MEMBER, ...homeCards(FAILS) },
  },
  asMember('home-landlord', '/settings/home'),
  asMember('rooms', '/settings/rooms'),
  asMember('room-page', '/settings/rooms/r2'),
  asMember('members', '/members'),
  asMember('member-page', '/members/m2'),
  asMember('rules', '/settings/rules'),
  asMember('bills', '/settings/bills'),
  asMember('contacts', '/contacts'),
  {
    name: 'menu-open',
    path: '/settings/rooms',
    loggedIn: true,
    click: '[data-test-menu-button]',
    widths: [390],
  },
  {
    name: 'sidebar-short-screen',
    path: '/settings/rooms',
    loggedIn: true,
    widths: [1440],
    height: 480,
    fullPage: false,
  },
];

// `make web-screens ONLY=member` takes only the pages whose name has it.
const ONLY = process.env.ONLY ?? '';

function json(status, body) {
  return {
    status,
    contentType: 'application/json',
    body: JSON.stringify(body),
  };
}

/**
 * Answer the app's API calls from API, with a page's own answers first;
 * /me is 401 when nobody is logged in.
 */
async function answerApi(page, loggedIn, overrides = {}) {
  const answers = { ...API, ...overrides };
  const toPay = answers['bills/to-pay'];
  const lines = [toPay, ...toPay.earlier].flatMap((each) => each.lines);
  const to_pay = { total: toPay.total, count: lines.length };
  answers['entries/summary'] = { ...answers['entries/summary'], to_pay };
  if (Array.isArray(answers.funds)) {
    answers['entries/spendable'] = spendableBy(answers.funds);
  }
  answers['entries/choices'] = choicesFrom(
    answers.contacts,
    answers['bill-categories'],
  );
  await page.route('**/api/v1/**', (route) => {
    const url = new URL(route.request().url());
    const past = url.searchParams.get('status') === 'past' ? '?past' : '';
    const path = url.pathname.replace('/api/v1/', '') + past;
    if (path === 'me' && !loggedIn) {
      return route.fulfill(
        json(401, { success: false, message: 'Log in first.', errors: [] }),
      );
    }
    if (!(path in answers)) {
      return route.fulfill(
        json(404, { success: false, message: `No sample for ${path}` }),
      );
    }
    if (answers[path] === HELD) return undefined;
    if (answers[path] === FAILS) {
      return route.fulfill(
        json(500, { success: false, message: 'Something went wrong.' }),
      );
    }
    return route.fulfill(
      json(200, { success: true, message: 'ok', data: answers[path] }),
    );
  });
}

/** Whether the web app answers yet. */
function isUp() {
  return new Promise((resolve) => {
    get(BASE, (response) => {
      response.resume();
      resolve(true);
    }).on('error', () => resolve(false));
  });
}

async function waitForServer() {
  for (let attempt = 0; attempt < 60; attempt += 1) {
    if (await isUp()) return;
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`The web app did not start on ${BASE}`);
}

/**
 * Wait for what a click opens: the network can be idle since before it, so
 * give the page a moment to draw or to ask for something.
 */
async function settle(page) {
  await page.waitForTimeout(100);
  await page.waitForLoadState('networkidle');
}

async function main() {
  await mkdir(OUT, { recursive: true });
  const server = spawn(
    'pnpm',
    ['exec', 'vite', '--port', String(PORT), '--strictPort'],
    {
      stdio: 'ignore',
      detached: true,
    },
  );
  const browser = await chromium.launch();
  try {
    await waitForServer();
    for (const one of PAGES.filter(({ name }) => name.includes(ONLY))) {
      const { name, path, loggedIn, click, fill, then, api } = one;
      const { pass, upload, select, save } = one;
      const { widths = WIDTHS, height = 900, fullPage = true } = one;
      for (const width of widths) {
        const page = await browser.newPage({ viewport: { width, height } });
        await answerApi(page, loggedIn, api);
        // A clock that can jump, e.g. to when a code has expired.
        if (pass) await page.clock.install();
        const held = Object.values(api ?? {}).includes(HELD);
        await page.goto(`${BASE}${path}`, {
          waitUntil: held ? 'load' : 'networkidle',
        });
        if (held) await page.waitForSelector('[data-test-loading]');
        if (click) {
          await page.click(click);
          await settle(page);
        }
        if (fill) await page.fill(...fill);
        if (select) await page.selectOption(...select);
        // A click after the fill, e.g. Send code once the phone is typed.
        if (then) {
          await page.click(then);
          await settle(page);
        }
        if (upload) {
          const [input, name] = upload;
          const file = { name, mimeType: 'application/pdf' };
          await page.setInputFiles(input, {
            ...file,
            buffer: Buffer.from('%'),
          });
          await page.waitForSelector('[data-test-pending-document]');
        }
        // A form filled in, with a receipt, and saved.
        if (save) {
          for (const field of save.fields) await page.fill(...field);
          await page.setInputFiles('[data-test-receipt] input', {
            name: 'receipt.png',
            mimeType: 'image/png',
            buffer: Buffer.from('%'),
          });
          await page.waitForLoadState('networkidle');
          await page.click(save.button);
          await page.waitForSelector('[data-test-saved]');
        }
        if (pass) await page.clock.fastForward(pass);
        const file = `${OUT}/${name}-${width}.png`;
        await page.screenshot({ path: file, fullPage });
        console.log(file);
        await page.close();
      }
    }
  } finally {
    await browser.close();
    process.kill(-server.pid);
  }
}

await main();
