import { module, test } from 'qunit';
import type { components } from 'colivo-web/data/types/api.generated';
import {
  filterEntries,
  historyReason,
  historyText,
  itemsText,
  linesSum,
  paidFromOptions,
  paidFromText,
  paidParts,
  sourceFilters,
  updateText,
  waitingText,
  type EntryFilters,
} from 'colivo-web/utils/entries';
import { holdText } from 'colivo-web/utils/funds';
import { moveSavedText, moveText } from 'colivo-web/utils/moves';
import { purposeText } from 'colivo-web/utils/payments';
import { household } from 'colivo-web/tests/helpers/bill-categories';
import {
  HIJAM,
  ME_ID,
  cashOf,
  correctionEntry,
  entry,
  historyRow,
  refundEntry,
  type Entry,
  type History,
  fundInEntry,
  handoverEntry,
} from 'colivo-web/tests/helpers/entries';
import { fish } from 'colivo-web/tests/helpers/parts';
import {
  GROCERY_FUND,
  HOME_FUND,
  SOFA,
  holder,
  newSofa,
} from 'colivo-web/tests/helpers/funds';

const MARUF_ID = '01a1fd00-0000-7000-8000-0000000003b1';
const SHUSIL_ID = '01a1fd00-0000-7000-8000-0000000003b3';

module('Unit | Utils | entries', function () {
  // Rabbi's (mine) confirmed, Maruf's waiting, and Hijam's paid from
  // somewhere other than his pocket (later groups' grocery fund).
  const mine = entry({
    id: 'mine',
    member: { id: ME_ID, name: 'Rabbi Hasan' },
    status: 'confirmed',
  });
  const marufs = entry({ id: 'marufs' });
  const hijams = entry({
    id: 'hijams',
    member: HIJAM,
    pocket_part: '0.00',
    shared_from: 'held',
    fund: GROCERY_FUND,
    status: 'confirmed',
  });
  const any: EntryFilters = { member: '', source: '', status: '' };

  const cases: Array<[string, Partial<EntryFilters>, string[]]> = [
    ['no filter', {}, ['mine', 'marufs', 'hijams']],
    ['Maruf', { member: MARUF_ID }, ['marufs']],
    ['own pocket', { source: 'pocket' }, ['mine', 'marufs']],
    ['waiting', { status: 'waiting' }, ['marufs']],
    [
      'all three',
      { member: ME_ID, source: 'pocket', status: 'confirmed' },
      ['mine'],
    ],
  ];
  for (const [name, chosen, kept] of cases) {
    test(`the filters keep the rows chosen (${name})`, function (assert) {
      // GIVEN my confirmed entry, Maruf's waiting one, and Hijam's not from
      //       his pocket
      // WHEN  the rows are filtered by ${JSON.stringify(chosen)}
      // THEN  they are ${kept.join(', ')}
      const rows = filterEntries([mine, marufs, hijams], { ...any, ...chosen });

      assert.deepEqual(
        rows.map((each) => each.id),
        kept,
      );
    });
  }

  const paid: Array<[string, Partial<Entry>, string[]]> = [
    [
      'the grocery fund and my pocket',
      {
        member: { id: ME_ID, name: 'Rabbi Hasan' },
        pocket_part: '440.00',
        shared_part: '800.00',
        shared_from: 'held',
        fund: GROCERY_FUND,
      },
      ['Grocery fund 800.00', 'My pocket 440.00'],
    ],
    [
      "money given and another buyer's pocket",
      {
        member: HIJAM,
        pocket_part: '440.00',
        shared_part: '800.00',
        shared_from: 'given',
        fund: GROCERY_FUND,
      },
      ['Grocery fund money given 800.00', "Hijam's pocket 440.00"],
    ],
    [
      'the home fund alone',
      {
        pocket_part: '0.00',
        shared_part: '1240.00',
        shared_from: 'held',
        fund: HOME_FUND,
      },
      ['Home fund 1240.00'],
    ],
    [
      "a bill paid from home fund money given and the payer's pocket",
      {
        kind: 'bill',
        member: HIJAM,
        pocket_part: '440.00',
        shared_part: '800.00',
        shared_from: 'given',
        fund: HOME_FUND,
      },
      ['Home fund money given 800.00', "Hijam's pocket 440.00"],
    ],
    [
      'my pocket alone',
      {
        member: { id: ME_ID, name: 'Rabbi Hasan' },
        pocket_part: '1240.00',
        shared_part: '0.00',
      },
      ['My pocket 1240.00'],
    ],
  ];
  for (const [name, fields, parts] of paid) {
    test(`an entry's parts say what each source paid (${name})`, function (assert) {
      // GIVEN ৳1,240 of groceries paid from ${name}
      // WHEN  what each source paid is listed
      // THEN  it is ${parts.join(', ')}; a source that paid nothing isn't
      const bought = entry({ amount: '1240.00', ...fields });

      assert.deepEqual(
        paidParts(bought, ME_ID).map(
          ({ source, amount }) => `${source} ${amount}`,
        ),
        parts,
      );
    });
  }

  test('Paid from names home fund money given for a bill paid from it', function (assert) {
    // GIVEN Hijam's ৳1,240 bill paid from home fund money given, alone or
    //       with his pocket
    // WHEN  its Paid from is shown
    // THEN  it reads "Home fund money given", or "… + pocket"
    const given = {
      kind: 'bill',
      shared_from: 'given',
      fund: HOME_FUND,
    } as const;
    const alone = entry({ ...given, member: HIJAM, pocket_part: '0.00' });
    const withPocket = entry({ ...given, member: HIJAM, pocket_part: '40.00' });

    assert.strictEqual(paidFromText(alone, ME_ID), 'Home fund money given');
    assert.strictEqual(
      paidFromText(withPocket, ME_ID),
      'Home fund money given + pocket',
    );
  });

  test('Paid from says "My pocket" for my entries and "Their pocket" for others\'', function (assert) {
    // GIVEN my groceries and Maruf's, both from the buyer's pocket
    // WHEN  their Paid from is shown to me
    // THEN  mine reads "My pocket", Maruf's "Their pocket"
    assert.strictEqual(paidFromText(mine, ME_ID), 'My pocket');
    assert.strictEqual(paidFromText(marufs, ME_ID), 'Their pocket');
  });
  const given = [
    // [the case, the entry's pocket part of ৳450, its Paid from]
    ['all from the money given', '0.00', 'Grocery fund money given'],
    ['with the pocket', '50.00', 'Grocery fund money given + pocket'],
  ] as const;
  for (const [name, pocketPart, words] of given) {
    test(`Paid from and the source filter read grocery money given (${name})`, function (assert) {
      // GIVEN Maruf's ৳450 of groceries paid from money given to him, with
      //       ৳${pocketPart} from his pocket; and my own from my pocket
      // WHEN  Paid from is shown, and the rows are filtered by given money
      // THEN  it reads "${words}"; the filter offers my pocket, Money given,
      //       of any fund, then the funds, and keeps only Maruf's
      const marufsGiven = entry({
        id: 'marufs-given',
        pocket_part: pocketPart,
        shared_from: 'given',
        fund: GROCERY_FUND,
      });

      assert.strictEqual(paidFromText(marufsGiven, ME_ID), words);
      assert.deepEqual(
        sourceFilters([SOFA, HOME_FUND, GROCERY_FUND]).map(
          (each) => each.label,
        ),
        [
          'Any source',
          'Own pocket',
          'Money given',
          'Grocery fund',
          'Home fund',
          'New sofa',
        ],
      );
      assert.deepEqual(
        filterEntries([mine, marufsGiven, hijams], {
          ...any,
          source: 'given',
        }).map((each) => each.id),
        ['marufs-given'],
      );
    });
  }

  const choices = [
    // [whose, what they can spend, the choices]
    [
      'mine, of every fund',
      true,
      [
        cashOf(GROCERY_FUND, { held: '1550.00', given: '300.00' }),
        cashOf(HOME_FUND, { held: '3000.00' }),
        cashOf(SOFA, { held: '900.00', given: '600.00' }),
      ],
      [
        'My pocket',
        'Grocery fund (৳1,550)',
        'Home fund (৳3,000)',
        'New sofa (৳900)',
        'Grocery fund money given (৳300)',
        'New sofa money given (৳600)',
      ],
    ],
    [
      "another's, with only money given",
      false,
      [cashOf(SOFA, { given: '600.00' })],
      [
        'Their pocket',
        'Grocery fund (৳0 to spend), not to be chosen',
        'Home fund (৳0 to spend), not to be chosen',
        'New sofa money given (৳600)',
      ],
    ],
    [
      'with nothing to spend',
      true,
      [],
      [
        'My pocket',
        'Grocery fund (৳0 to spend), not to be chosen',
        'Home fund (৳0 to spend), not to be chosen',
      ],
    ],
  ] as const;
  for (const [whose, mine, cash, listed] of choices) {
    test(`Paid from lists the pocket, the funds, then money given (${whose})`, function (assert) {
      // GIVEN the home has New sofa beside the starting two funds
      // WHEN  Paid from is listed: ${whose}
      // THEN  it is ${listed.join('; ')}
      const funds = [GROCERY_FUND, HOME_FUND, SOFA];

      const options = paidFromOptions(mine, { funds, cash });

      assert.deepEqual(
        options.map(({ label, disabled }) =>
          disabled ? `${label}, not to be chosen` : label,
        ),
        [...listed],
      );
    });
  }

  const homeFund = [
    // [the case, the entry's pocket part of ৳450, its Paid from]
    ['all from the home fund', '0.00', 'Home fund'],
    ['with the pocket', '50.00', 'Home fund + pocket'],
  ] as const;
  for (const [name, pocketPart, words] of homeFund) {
    test(`Paid from and the source filter read the home fund (${name})`, function (assert) {
      // GIVEN Hijam's ৳450 of groceries paid from the home fund cash they
      //       hold, with ৳${pocketPart} from their pocket; my own from my
      //       pocket; and Maruf's from the grocery fund
      // WHEN  Paid from is shown, and the rows are filtered by the home fund
      // THEN  it reads "${words}", and the filter keeps only Hijam's
      const hijamsHome = entry({
        id: 'hijams-home',
        member: HIJAM,
        pocket_part: pocketPart,
        shared_from: 'held',
        fund: HOME_FUND,
      });
      const marufsFund = entry({
        id: 'marufs-fund',
        pocket_part: '0.00',
        shared_from: 'held',
        fund: GROCERY_FUND,
      });

      assert.strictEqual(paidFromText(hijamsHome, ME_ID), words);
      assert.deepEqual(
        filterEntries([mine, hijamsHome, marufsFund], {
          ...any,
          source: HOME_FUND.id,
        }).map((each) => each.id),
        ['hijams-home'],
      );
    });
  }

  const handovers = [
    // [what is handed, the entry, Needs you's words]
    [
      'cash of a fund',
      entry({
        kind: 'handover',
        member: HIJAM,
        amount: '1000.00',
        shared_from: 'held',
        fund: HOME_FUND,
      }),
      'Hijam Shusil hands over ৳1,000 of the home fund',
    ],
    [
      'cash to the other fund',
      entry({
        kind: 'handover',
        member: { id: ME_ID, name: 'Rabbi Hasan' },
        amount: '300.00',
        shared_from: 'held',
        fund: GROCERY_FUND,
        to_fund: HOME_FUND,
      }),
      'Rabbi Hasan moves ৳300 from the grocery fund to the home fund',
    ],
    [
      "a shopper's leftover",
      entry({
        kind: 'handover',
        amount: '80.00',
        shared_from: 'given',
        fund: GROCERY_FUND,
      }),
      'Maruf hands back ৳80 of grocery money',
    ],
    [
      'home fund money given for a bill, handed back',
      entry({
        kind: 'handover',
        amount: '1500.00',
        shared_from: 'given',
        fund: HOME_FUND,
      }),
      'Maruf hands back ৳1,500 of home fund money',
    ],
    [
      "a new fund's money given, handed back",
      entry({
        kind: 'handover',
        amount: '300.00',
        shared_from: 'given',
        fund: SOFA,
      }),
      'Maruf hands back ৳300 of New sofa money',
    ],
  ] as const;
  for (const [what, handover, words] of handovers) {
    test(`Needs you says what a handover hands (${what})`, function (assert) {
      // GIVEN a handover of ${what}, waiting
      // WHEN  Needs you lists it
      // THEN  it reads "${words}"
      assert.strictEqual(waitingText(handover), words);
    });
  }

  const sums: Array<[string, string[], string]> = [
    ['no items', [], '0.00'],
    ['three items', ['300', '180.50', '420'], '900.50'],
    ['paisa that floats get wrong', ['0.10', '0.20'], '0.30'],
    ['a blank or unreadable price', ['300', '', 'abc', '20.5'], '320.50'],
  ];
  for (const [what, prices, sum] of sums) {
    test(`linesSum adds the prices to the paisa: ${what}`, function (assert) {
      // GIVEN the prices typed so far  WHEN they are summed  THEN the sum
      assert.strictEqual(linesSum(prices), sum);
    });
  }

  const lines = [
    { name: 'Rice', price: '300.00' },
    { name: 'Oil', price: '180.50' },
    { name: 'Chicken', price: '420.00' },
  ];
  const named: Array<[string, Parameters<typeof itemsText>[0], string]> = [
    ['items written out', entry(), 'Potatoes, onions, eggs'],
    ['priced items', entry({ note: null, lines }), 'Rice, Oil, Chicken'],
  ];
  for (const [what, each, words] of named) {
    test(`itemsText names an entry's items: ${what}`, function (assert) {
      // GIVEN an entry  WHEN its items are named  THEN the words
      assert.strictEqual(itemsText(each), words);
    });
  }

  test("Needs you's words name priced items", function (assert) {
    // GIVEN Maruf's ৳900.50 of groceries as three priced items
    // WHEN  Needs you words them
    // THEN  it reads "Maruf · ৳900.50 · Rice, Oil, Chicken"
    const priced = entry({ amount: '900.50', note: null, lines });

    assert.strictEqual(
      waitingText(priced),
      'Maruf · ৳900.50 · Rice, Oil, Chicken',
    );
  });

  const rice = { name: 'Rice', price: '300.00' };
  const histories: Array<[string, Partial<History>, string, string]> = [
    // [the case, the history row, its Change, its Reason]
    ['created', {}, 'Created', ''],
    [
      'the amount',
      {
        action: 'edited',
        changes: [{ field: 'amount', old: '1420.00', new: '1240.00' }],
        note: 'typo',
      },
      'Amount ৳1,420 → ৳1,240',
      '"typo"',
    ],
    [
      'the date',
      {
        action: 'edited',
        changes: [
          { field: 'occurred_on', old: '2026-12-12', new: '2026-12-11' },
        ],
      },
      'Date 12 Dec → 11 Dec',
      '',
    ],
    [
      'items written out become priced',
      {
        action: 'edited',
        changes: [
          { field: 'items', old: 'Rice, oil', new: null },
          {
            field: 'lines',
            old: [],
            new: [rice, { name: 'Oil', price: '200.00' }],
          },
        ],
      },
      'Items Rice, oil → Rice ৳300, Oil ৳200',
      '',
    ],
    [
      'a price',
      {
        action: 'edited',
        changes: [
          {
            field: 'lines',
            old: [rice, { name: 'Oil', price: '180.00' }],
            new: [rice, { name: 'Oil', price: '200.00' }],
          },
        ],
      },
      'Items Rice ৳300, Oil ৳180 → Rice ৳300, Oil ৳200',
      '',
    ],
    [
      'the receipt and Paid from',
      {
        action: 'edited',
        changes: [
          { field: 'receipt', old: 'one', new: 'two' },
          {
            field: 'paid_from',
            old: { paid_from: 'pocket', fund: null, with_pocket: false },
            new: { paid_from: 'held', fund: GROCERY_FUND, with_pocket: true },
          },
        ],
      },
      'Receipt replaced · Paid from My pocket → Grocery fund + pocket',
      '',
    ],
    [
      'the shared part',
      {
        action: 'edited',
        changes: [{ field: 'shared_part', old: '450.00', new: '500.00' }],
      },
      'Shared part ৳450 → ৳500',
      '',
    ],
    [
      "a payment's purpose, method, transaction ID and who got it",
      {
        action: 'edited',
        changes: [
          { field: 'paid_for', old: 'rent', new: 'general' },
          { field: 'method', old: 'bkash', new: 'cash' },
          { field: 'transaction_ref', old: '8F3K2Q', new: null },
          { field: 'holder', old: 'Rabbi Hasan', new: 'Hijam Shusil' },
        ],
      },
      'Purpose Rent → General payment · Method bKash → Cash · Transaction ID 8F3K2Q → — · Who got the money Rabbi Hasan → Hijam Shusil',
      '',
    ],
    [
      'sent again',
      {
        action: 'sent_again',
        changes: [
          { field: 'amount', old: '450.00', new: '400.00' },
          { field: 'receipt', old: 'one', new: 'two' },
        ],
      },
      'Sent again · Amount ৳450 → ৳400 · Receipt replaced',
      '',
    ],
    [
      "a bill paid's note and Paid to",
      {
        action: 'edited',
        changes: [
          { field: 'note', old: 'Bulbs', new: 'Bulbs and a switch' },
          { field: 'paid_to', old: null, new: 'Rahima' },
        ],
      },
      'Note Bulbs → Bulbs and a switch · Paid to — → Rahima',
      '',
    ],
    [
      'corrected',
      {
        action: 'corrected',
        changes: [
          { field: 'amount', old: '340.00', new: '430.00' },
          { field: 'bill_category', old: 'Household', new: 'Repairs' },
        ],
        note: 'Receipt says 430',
      },
      'Correction · Amount ৳340 → ৳430 · Bill Household → Repairs',
      '"Receipt says 430"',
    ],
    [
      'rejected',
      {
        action: 'rejected',
        reason: 'amount_mismatch',
        note: 'Receipt shows ৳850',
      },
      'Rejected',
      'Amount doesn\'t match · "Receipt shows ৳850"',
    ],
    [
      'deleted',
      { action: 'deleted', reason: 'entered_twice' },
      'Deleted',
      'Entered twice',
    ],
  ];
  for (const [name, fields, change, reason] of histories) {
    test(`a history row says what changed and why (${name})`, function (assert) {
      // GIVEN a history row of my entry: ${name}
      // WHEN  its Change and Reason are written
      // THEN  they read "${change}" and "${reason}"
      const row = historyRow(fields);

      assert.strictEqual(historyText(row, true), change);
      assert.strictEqual(historyReason(row), reason);
    });
  }

  type PaidFrom = components['schemas']['PaidFromOut'];
  const pocket: PaidFrom = {
    paid_from: 'pocket',
    fund: null,
    with_pocket: false,
  };
  const givenOf = (fund: typeof SOFA, with_pocket = false): PaidFrom => ({
    paid_from: 'given',
    fund,
    with_pocket,
  });
  const moved = [
    // [Paid from before, after, whether the entry is mine, the words]
    [
      givenOf(HOME_FUND),
      givenOf(HOME_FUND, true),
      true,
      'Home fund money given → Home fund money given + pocket',
    ],
    [
      { paid_from: 'held', fund: GROCERY_FUND, with_pocket: false },
      { paid_from: 'held', fund: SOFA, with_pocket: true },
      true,
      'Grocery fund → New sofa + pocket',
    ],
    [givenOf(SOFA), pocket, false, 'New sofa money given → Their pocket'],
  ] as Array<[PaidFrom, PaidFrom, boolean, string]>;
  for (const [before, after, mine, words] of moved) {
    test(`an entry's history names the fund it was paid from: ${words}`, function (assert) {
      // GIVEN an edit moved an entry's Paid from
      // WHEN  its Change is written
      // THEN  it reads "Paid from ${words}"
      const row = historyRow({
        action: 'edited',
        changes: [{ field: 'paid_from', old: before, new: after }],
      });

      assert.strictEqual(historyText(row, mine), `Paid from ${words}`);
    });
  }

  type PartPaid = components['schemas']['PartPaidOut'];
  const paidOf = (
    member: string,
    amount: string,
    from: Partial<PartPaid> = {},
  ): PartPaid => ({ member, amount, paid_from: 'pocket', fund: null, ...from });
  const partsNow: Array<[string, PartPaid[], PartPaid[], string]> = [
    [
      'one payer to two people',
      [paidOf('Maruf', '150.00')],
      [paidOf('Maruf', '100.00'), paidOf('Hijam Shusil', '50.00')],
      'Paid by Maruf ৳150 → Maruf ৳100, Hijam ৳50',
    ],
    [
      "from a fund's cash, and from money given",
      [
        paidOf('Maruf', '100.00'),
        paidOf('Maruf', '50.00', { paid_from: 'held', fund: GROCERY_FUND }),
      ],
      [
        paidOf('Maruf', '100.00'),
        paidOf('Maruf', '50.00', { paid_from: 'given', fund: SOFA }),
      ],
      'Paid by Maruf ৳100, Maruf ৳50 (Grocery fund) → Maruf ৳100, Maruf ৳50 (New sofa money given)',
    ],
  ];
  for (const [name, before, after, words] of partsNow) {
    test(`an expense's history says who paid what before and after (${name})`, function (assert) {
      // GIVEN an edit changed who paid an expense: ${name}
      // WHEN  its Change is written
      // THEN  it reads "${words}"
      const row = historyRow({
        action: 'edited',
        changes: [{ field: 'parts', old: before, new: after }],
      });

      assert.strictEqual(historyText(row, true), words);
    });
  }

  const RABBI = 'Rabbi Hasan';
  const hijamsPart = (fields: Partial<Entry>) =>
    fish({
      amount: '50.00',
      pocket_part: '50.00',
      member: HIJAM,
      created_by: RABBI,
      ...fields,
    });
  const told: Array<[string, Entry, string]> = [
    [
      'added',
      hijamsPart({ status: 'waiting' }),
      'Rabbi added ৳50 you paid for Fish',
    ],
    [
      'added and counted at once',
      hijamsPart({ status: 'confirmed', decided_by: RABBI }),
      'Rabbi added ৳50 you paid for Fish',
    ],
    [
      'confirmed by another',
      hijamsPart({
        status: 'confirmed',
        created_by: 'Maruf',
        decided_by: RABBI,
      }),
      'Rabbi confirmed ৳50 you paid for Fish',
    ],
    [
      'rejected',
      hijamsPart({
        status: 'rejected',
        created_by: 'Maruf',
        decided_by: RABBI,
        reject_reason: 'receipt_unclear',
      }),
      'Rabbi rejected ৳50 you paid for Fish · Receipt not clear',
    ],
    [
      'a bill',
      hijamsPart({ kind: 'bill', note: null, bill_name: 'Internet' }),
      'Rabbi added ৳50 you paid for Internet',
    ],
    [
      'to whoever added it, all of it',
      hijamsPart({
        member: { id: MARUF_ID, name: 'Maruf' },
        status: 'confirmed',
        created_by: HIJAM.name,
        decided_by: RABBI,
      }),
      'Rabbi confirmed Fish ৳150 you added',
    ],
    [
      'to whoever added it and paid some',
      hijamsPart({
        status: 'rejected',
        created_by: HIJAM.name,
        decided_by: RABBI,
        reject_reason: 'receipt_unclear',
      }),
      'Rabbi rejected Fish ৳150 you added · Receipt not clear',
    ],
  ];
  for (const [what, update, text] of told) {
    test(`updateText tells what I paid of an expense in parts (${what})`, function (assert) {
      // GIVEN fish for ৳150, ৳50 of it Hijam's (me): ${what}
      // WHEN  Home's Your entries writes it
      // THEN  it reads "${text}"
      assert.strictEqual(updateText(update, HIJAM.id), text);
    });
  }

  test('updateText says who rejected or deleted my entry, what it was and why', function (assert) {
    // GIVEN my groceries, money put in, money given, a handover and a
    //       hand-back, rejected or deleted by someone else
    // WHEN  Home's Your entries writes them
    // THEN  each names who decided, what it was with its amount, and the
    //       reason
    const rejected = (fields: Partial<Entry>) =>
      entry({
        status: 'rejected',
        decided_by: 'Hijam Shusil',
        reject_reason: 'receipt_unclear',
        ...fields,
      });
    const cases = [
      {
        entry: rejected({}),
        text: 'Hijam rejected your groceries ৳450 · Receipt not clear',
      },
      {
        entry: entry({
          status: 'deleted',
          decided_by: 'Rabbi Hasan',
          delete_reason: 'entered_twice',
        }),
        text: 'Rabbi deleted your groceries ৳450 · Entered twice',
      },
      {
        entry: rejected({
          kind: 'fund_in',
          amount: '1000.00',
          fund: GROCERY_FUND,
          reject_reason: 'not_received',
        }),
        text: 'Hijam rejected your money put in ৳1,000 · Money not received',
      },
      {
        entry: rejected({
          kind: 'give',
          amount: '500.00',
          fund: GROCERY_FUND,
          shared_from: 'held',
          reject_reason: 'not_received',
        }),
        text: 'Hijam rejected your money given ৳500 · Money not received',
      },
      {
        entry: rejected({
          kind: 'handover',
          amount: '500.00',
          fund: HOME_FUND,
          reject_reason: 'not_received',
        }),
        text: 'Hijam rejected your handover ৳500 · Money not received',
      },
      {
        entry: rejected({
          kind: 'handover',
          amount: '80.00',
          fund: GROCERY_FUND,
          shared_from: 'given',
          reject_reason: 'not_received',
        }),
        text: 'Hijam rejected your hand-back ৳80 · Money not received',
      },
    ];

    for (const { entry: each, text } of cases) {
      assert.strictEqual(updateText(each, MARUF_ID), text, text);
    }
  });

  test('updateText says who rejected my return, its money back and why', function (assert) {
    // GIVEN my return of wire, ৳450 back, rejected by Rabbi: the amount
    //       doesn't match
    // WHEN  Home's Your entries writes it
    // THEN  it reads "Rabbi rejected your return ৳450 · Amount doesn't
    //       match"
    const rejected = entry({
      kind: 'return',
      original_id: '01a1fd00-0000-7000-8000-0000000e0001',
      original_kind: 'grocery',
      returned: '800.00',
      taken: '350.00',
      status: 'rejected',
      decided_by: 'Rabbi Hasan',
      reject_reason: 'amount_mismatch',
    });

    assert.strictEqual(
      updateText(rejected, MARUF_ID),
      "Rabbi rejected your return ৳450 · Amount doesn't match",
    );
  });

  test('updateText says who recorded groceries or money put in for me', function (assert) {
    // GIVEN groceries Rabbi recorded as bought by me, and money put in
    //       Shusil recorded as mine, waiting or confirmed
    // WHEN  Home's Your entries writes them
    // THEN  each names who recorded it, what it was and its amount
    const cases = (['waiting', 'confirmed'] as const).flatMap((status) => [
      {
        entry: entry({ status, created_by: 'Rabbi Hasan' }),
        text: 'Rabbi added groceries for you ৳450',
      },
      {
        entry: entry({
          status,
          kind: 'fund_in',
          amount: '1000.00',
          fund: GROCERY_FUND,
          created_by: 'Shusil',
        }),
        text: 'Shusil recorded ৳1,000 you put in the grocery fund',
      },
    ]);

    for (const { entry: each, text } of cases) {
      assert.strictEqual(
        updateText(each, MARUF_ID),
        text,
        `${each.status}: ${text}`,
      );
    }
  });

  test('updateText says what became of groceries recorded for someone else', function (assert) {
    // GIVEN groceries Maruf recorded for Hijam, and groceries Maruf recorded
    //       for Shusil, confirmed or rejected by Rabbi
    // WHEN  Home's Your entries writes them for Maruf (the sender) and for
    //       Shusil (the buyer)
    // THEN  Maruf reads whom they were for; Shusil reads who added them; a
    //       rejection gives its reason
    const decided = (status: 'confirmed' | 'rejected', member = HIJAM) =>
      entry({
        member,
        status,
        decided_by: 'Rabbi Hasan',
        reject_reason: status === 'rejected' ? 'amount_mismatch' : null,
      });
    const shusil = { id: SHUSIL_ID, name: 'Shusil' };
    const cases = [
      {
        entry: decided('confirmed'),
        me: MARUF_ID,
        text: 'Rabbi confirmed your groceries for Hijam ৳450',
      },
      {
        entry: decided('rejected'),
        me: MARUF_ID,
        text: "Rabbi rejected your groceries for Hijam ৳450 · Amount doesn't match",
      },
      {
        entry: decided('confirmed', shusil),
        me: SHUSIL_ID,
        text: 'Rabbi confirmed groceries Maruf added for you ৳450',
      },
      {
        entry: decided('rejected', shusil),
        me: SHUSIL_ID,
        text: "Rabbi rejected groceries Maruf added for you ৳450 · Amount doesn't match",
      },
    ];

    for (const { entry: each, me, text } of cases) {
      assert.strictEqual(updateText(each, me), text, text);
    }
  });

  const corrections = [
    // [what is corrected, its fields, Needs you's words]
    ['groceries', {}, 'Maruf sent a correction "Eggs, bread" ৳340 → ৳430'],
    [
      'a bill paid',
      {
        kind: 'bill',
        note: 'Bulbs',
        bill_category: { id: 'c1', name: 'Household', bill_class: 'other' },
      },
      'Maruf sent a correction "Household" ৳340 → ৳430',
    ],
    [
      'rent',
      { kind: 'fund_in', note: null, fund: HOME_FUND, paid_for: 'rent' },
      'Maruf sent a correction "Rent" ৳340 → ৳430',
    ],
    [
      'the same amount',
      { previous_amount: '430.00' },
      'Maruf sent a correction "Eggs, bread" ৳430',
    ],
  ] as const;
  for (const [what, fields, words] of corrections) {
    test(`Needs you says what a correction changes (${what})`, function (assert) {
      // GIVEN Maruf's waiting correction of ${what} from ৳340 to ৳430
      // WHEN  Needs you lists it
      // THEN  it reads "${words}"
      assert.strictEqual(
        waitingText(correctionEntry(fields as Partial<Entry>)),
        words,
      );
    });
  }

  test('updateText says what became of my correction, and who corrected mine', function (assert) {
    // GIVEN my ৳430 correction, rejected by Rabbi: the amount doesn't
    //       match; and Rabbi's corrections of my groceries, my bill paid
    //       and my rent from ৳860 to ৳680
    // WHEN  Home's Your entries writes them
    // THEN  each names who, what and the amounts
    const byRabbi = (fields: Partial<Entry>) =>
      correctionEntry({
        status: 'confirmed',
        created_by: 'Rabbi Hasan',
        previous_amount: '860.00',
        amount: '680.00',
        ...fields,
      });
    const cases = [
      {
        entry: correctionEntry({
          status: 'rejected',
          decided_by: 'Rabbi Hasan',
          reject_reason: 'amount_mismatch',
        }),
        text: "Rabbi rejected your correction ৳430 · Amount doesn't match",
      },
      {
        entry: byRabbi({}),
        text: 'Rabbi corrected your groceries ৳860 → ৳680',
      },
      {
        entry: byRabbi({ kind: 'bill' }),
        text: 'Rabbi corrected your bill paid ৳860 → ৳680',
      },
      {
        entry: byRabbi({ kind: 'fund_in', fund: HOME_FUND, paid_for: 'rent' }),
        text: 'Rabbi corrected your money put in ৳860 → ৳680',
      },
    ];

    for (const { entry: each, text } of cases) {
      assert.strictEqual(updateText(each, MARUF_ID), text, text);
    }
  });

  const refunds = [
    // [who is looking, whether they confirm it, the words]
    ['the member', true, 'Did you get ৳2,000 back? · Refund from Rabbi'],
    ['others', false, 'Rabbi Hasan refunds Hijam Shusil ৳2,000'],
  ] as const;
  for (const [who, can_confirm, words] of refunds) {
    test(`a waiting refund asks the member and tells the others (${who})`, function (assert) {
      // GIVEN Rabbi's ৳2,000 refund to Hijam, waiting for him
      // WHEN  it is listed for ${who}
      // THEN  it reads "${words}"
      assert.strictEqual(waitingText(refundEntry({ can_confirm })), words);
    });
  }

  test('updateText says who rejected my refund and why', function (assert) {
    // GIVEN Rabbi's ৳2,000 refund, answered Not received by Hijam
    // WHEN  Rabbi's Your entries writes it
    // THEN  it reads "Hijam rejected your refund ৳2,000 · Money not
    //       received"
    const rejected = refundEntry({
      status: 'rejected',
      waiting_for: null,
      decided_by: 'Hijam Shusil',
      reject_reason: 'not_received',
    });

    assert.strictEqual(
      updateText(rejected, ME_ID),
      'Hijam rejected your refund ৳2,000 · Money not received',
    );
  });

  test("a bill that isn't in our bills reads by its own name", function (assert) {
    // GIVEN Maruf's ৳800 under Household, "Door lock repair"
    // WHEN  it waits on Needs you, is corrected, is rejected on Your
    //       entries, or shows on its own page
    // THEN  each says "Door lock repair", not Household
    const repair: Partial<Entry> = {
      kind: 'bill',
      amount: '800.00',
      note: 'Door lock repair',
      bill_category: {
        id: household.id,
        name: household.name,
        bill_class: 'other',
        starting: 'household',
      },
      bill_name: 'Door lock repair',
    };

    assert.strictEqual(
      waitingText(entry(repair)),
      'Maruf paid ৳800 · Door lock repair',
    );
    assert.strictEqual(
      waitingText(correctionEntry({ ...repair, previous_amount: '900.00' })),
      'Maruf sent a correction "Door lock repair" ৳900 → ৳800',
    );
    assert.strictEqual(
      updateText(
        entry({
          ...repair,
          status: 'rejected',
          decided_by: 'Rabbi Hasan',
          reject_reason: 'amount_mismatch',
        }),
        MARUF_ID,
      ),
      "Rabbi rejected your bill paid ৳800 · Door lock repair · Amount doesn't match",
    );
    assert.strictEqual(purposeText(entry(repair)), 'Door lock repair');
  });

  const rabbi = { id: ME_ID, name: 'Rabbi Hasan' };
  const toSofa = handoverEntry({
    amount: '500.00',
    member: rabbi,
    to_fund: SOFA,
  });
  const movedAtOnce = [
    // [the funds it moved between, what Funds says]
    [
      { fund: HOME_FUND, to_fund: SOFA },
      '৳1,000 moved from the home fund to New sofa.',
    ],
    [
      { fund: SOFA, to_fund: GROCERY_FUND },
      '৳1,000 moved from New sofa to the grocery fund.',
    ],
  ] as const;
  for (const [funds, said] of movedAtOnce) {
    test(`cash moved between funds and saved at once names both: ${said}`, function (assert) {
      // GIVEN Hijam moved ৳1,000 between two funds and keeps it, so nobody
      //       has to confirm it
      // WHEN  Funds says it is saved
      // THEN  it reads "${said}"
      const moved = handoverEntry({
        member: HIJAM,
        status: 'confirmed',
        waiting_for: null,
        ...funds,
      });
      assert.strictEqual(moveSavedText(moved), said);
    });
  }

  const putInSofa = fundInEntry({ amount: '3000.00', fund: SOFA });
  const sofaWords: Array<[string, () => string, string]> = [
    [
      'Needs you, of cash moved into it',
      () => waitingText(toSofa),
      'Rabbi Hasan moves ৳500 from the home fund to New sofa',
    ],
    [
      'Needs you, of money put in it',
      () => waitingText(putInSofa),
      'Maruf put ৳3,000 in New sofa',
    ],
    ['the moves', () => moveText(toSofa), 'Moved to New sofa'],
    [
      'the forms',
      () =>
        holdText(newSofa({ holders: [holder(HIJAM, '3000.00')] }), HIJAM.id),
      'You hold ৳3,000 of New sofa.',
    ],
  ];
  for (const [what, words, said] of sofaWords) {
    test(`a fund the home made goes by its name: ${what}`, function (assert) {
      // GIVEN money in New sofa, a fund the home made
      // WHEN  it is said by ${what}
      // THEN  it reads "${said}"
      assert.strictEqual(words(), said);
    });
  }
});
