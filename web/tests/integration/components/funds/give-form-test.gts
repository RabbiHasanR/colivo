import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  fillIn,
  find,
  findAll,
  render,
  select,
} from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  COOK_BILL_ID,
  billsToPay,
  billsToPayApi,
  toPayLine,
} from 'colivo-web/tests/helpers/bills';
import {
  type GiveFields,
  giveEntry,
  saveGiveApi,
} from 'colivo-web/tests/helpers/entries';
import {
  GROCERY_FUND_ID,
  HIJAM,
  HOME_FUND_ID,
  MARUF,
  PEOPLE,
  SHUSIL,
  SOFA_ID,
  groceryFund,
  holder,
  homeFund,
  newSofa,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import GiveForm from 'colivo-web/components/funds/give-form';

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

/**
 * Rabbi (owner) holds both funds, ৳3,120 of the home fund with ৳120 of it
 * locked; Shusil keeps the grocery fund and Maruf the home fund.
 */
const funds = [
  groceryFund({
    holders: [holder(owner, '500.00', 'owner'), holder(SHUSIL, '1500.00')],
  }),
  homeFund({
    holders: [
      {
        ...holder(owner, '3120.00', 'owner'),
        locked: '120.00',
        can_spend: '3000.00',
      },
      holder(MARUF, '1000.00'),
    ],
  }),
];

/** The cook's ৳1,500 this month and ৳300 from November; Gas is estimated. */
const toPay = billsToPay({
  lines: [
    toPayLine({ amount: '1500.00' }),
    toPayLine({
      bill_id: null,
      name: 'Gas',
      amount: '1080.00',
      estimated: true,
    }),
  ],
  earlier: [
    {
      month: '2026-11-01',
      lines: [
        toPayLine({
          bill_id: 'november-cook',
          month: '2026-11-01',
          amount: '300.00',
        }),
      ],
    },
  ],
});

/** 10 am in Dhaka on 12 Dec 2026. */
const now = new Date('2026-12-12T04:00:00Z');

module('Integration | Component | funds/give-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks, billsToPayApi(toPay));

  const sofa = newSofa({ holders: [holder(owner, '900.00', 'owner')] });
  const sofaOnly = newSofa({ holders: [holder(SHUSIL, '900.00')] });
  const starts = [
    // [who gives, the home's funds, the funds listed, for groceries, a bill
    //  and something else]
    [
      'the owner, who holds them all',
      owner,
      [...funds, sofa],
      [
        'Grocery fund · you hold ৳500',
        'Home fund · you hold ৳3,000',
        'New sofa · you hold ৳900',
      ],
      [GROCERY_FUND_ID, HOME_FUND_ID, HOME_FUND_ID],
    ],
    [
      'a home fund keeper',
      MARUF,
      [...funds, sofa],
      ['Home fund · you hold ৳1,000'],
      [HOME_FUND_ID, HOME_FUND_ID, HOME_FUND_ID],
    ],
    [
      "a new fund's keeper",
      SHUSIL,
      [groceryFund(), homeFund(), sofaOnly],
      ['New sofa · you hold ৳900'],
      [SOFA_ID, SOFA_ID, SOFA_ID],
    ],
  ] as const;
  for (const [who, person, all, listed, starting] of starts) {
    test(`Which fund? lists the funds I hold cash of, and starts by what it is for: ${who}`, async function (assert) {
      // GIVEN ${who}
      // WHEN  they open Give money, and choose each purpose in turn
      // THEN  What is it for? always offers three, starting on Groceries;
      //       Which fund? lists the funds they hold cash of, starting on the
      //       grocery fund for groceries and on the home fund otherwise, if
      //       they hold cash of it, else on the first
      this.owner.lookup('service:session').me = me(
        person === owner ? 'owner' : 'member',
        { id: person.id, name: person.name },
      );
      const homeFunds = [...all];
      await render(
        <template>
          <GiveForm @funds={{homeFunds}} @members={{PEOPLE}} />
        </template>,
      );
      assert.deepEqual(texts('[data-test-give-for]'), [
        'Groceries',
        'A bill',
        'Something else',
      ]);
      assert.dom('[data-test-give-for="groceries"] input').isChecked();
      assert.deepEqual(texts('[data-test-fund-choice]'), [...listed]);

      const chosen: string[] = [];
      for (const purpose of ['groceries', 'bill', 'other']) {
        await click(`[data-test-give-for="${purpose}"]`);
        const input = find('[data-test-fund-choice] input:checked');
        chosen.push((input as HTMLInputElement).value);
      }

      assert.deepEqual(chosen, [...starting]);
    });
  }

  test('a fund I picked stays when I change what it is for', async function (assert) {
    // GIVEN Rabbi (owner) holds the grocery fund, the home fund and New sofa
    // WHEN  he picks New sofa for groceries, then says it is for a bill
    // THEN  Which fund? is still New sofa
    const all = [...funds, sofa];
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    await render(
      <template><GiveForm @funds={{all}} @members={{PEOPLE}} /></template>,
    );

    await click(`[data-test-fund-choice="${SOFA_ID}"]`);
    await click('[data-test-give-for="bill"]');

    assert.dom(`[data-test-fund-choice="${SOFA_ID}"] input`).isChecked();
  });

  test('with no cash of any fund, Give money says so', async function (assert) {
    // GIVEN Shusil keeps the grocery fund, with ৳0 of it
    // WHEN  he opens Give money
    // THEN  it says he holds no cash to give, with no form
    const empty = [groceryFund({ holders: [holder(SHUSIL)] }), homeFund()];
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: SHUSIL.name,
    });

    await render(
      <template><GiveForm @funds={{empty}} @members={{PEOPLE}} /></template>,
    );

    assert
      .dom('[data-test-no-cash-to-give]')
      .hasText('You hold no cash to give.');
    assert.dom('[data-test-give-form]').doesNotExist();
  });

  const unsaid = [
    // [what isn't said, the steps up to it, the field, what it asks]
    [
      'which bill',
      async () => {
        await click('[data-test-give-for="bill"]');
      },
      'bill_id',
      'Choose the bill.',
    ],
    [
      "another bill's name",
      async () => {
        await click('[data-test-give-for="bill"]');
        await select('[data-test-give-bill]', 'another');
      },
      'bill_name',
      'Say what it is for.',
    ],
    [
      'what else it is for',
      async () => {
        await click('[data-test-give-for="other"]');
        await fillIn('[data-test-give-words]', '  ');
      },
      'note',
      'Say what it is for.',
    ],
  ] as const;
  for (const [what, say, field, asked] of unsaid) {
    test(`money given without saying ${what} asks for it, and is not sent`, async function (assert) {
      // GIVEN Rabbi (owner) gives Hijam ৳800, not saying ${what}
      // WHEN  he presses Give money
      // THEN  it asks "${asked}", and nothing is sent, as the API would
      //       take it as money for groceries
      const sent: GiveFields[] = [];
      worker.use(saveGiveApi((fields) => giveEntry({ id: fields.id }), sent));
      this.owner.lookup('service:session').me = me('owner', { id: owner.id });
      await render(
        <template><GiveForm @funds={{funds}} @members={{PEOPLE}} /></template>,
      );
      await say();
      await select('[data-test-give-to]', HIJAM.id);
      await fillIn('[data-test-give-amount]', '800');

      await click('[data-test-save-give]');

      assert
        .dom(`[data-test-field="${field}"] [data-test-field-error]`)
        .hasText(asked);
      assert.deepEqual(sent, []);
    });
  }

  test('money for a bill starts at what is left of it, and is sent for that bill', async function (assert) {
    // GIVEN Rabbi (owner) holds ৳3,120 of the home fund, ৳120 of it locked;
    //       the cook is owed ৳1,500, and ৳300 from November; Gas is only
    //       estimated
    // WHEN  he chooses A bill, the cook's and Maruf, and gives it
    // THEN  Which bill? lists the cook's two and + Another bill; Which fund?
    //       says he holds ৳3,000; Amount starts at ৳1,500; Who gets the money?
    //       lists everyone but him; one give is sent for that bill
    const sent: GiveFields[] = [];
    worker.use(saveGiveApi((fields) => giveEntry({ id: fields.id }), sent));
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    await render(
      <template>
        <GiveForm @funds={{funds}} @members={{PEOPLE}} @now={{now}} />
      </template>,
    );

    await click('[data-test-give-for="bill"]');
    assert.deepEqual(texts('[data-test-give-bill] option'), [
      'Choose the bill',
      'Cook · ৳1,500 to pay',
      'Cook · ৳300 to pay · From November',
      '+ Another bill',
    ]);
    assert
      .dom(`[data-test-fund-choice="${HOME_FUND_ID}"]`)
      .hasText('Home fund · you hold ৳3,000');
    assert.deepEqual(texts('[data-test-give-to] option'), [
      'Choose who gets it',
      'Hijam Shusil',
      'Maruf',
      'Shusil',
    ]);
    await select('[data-test-give-bill]', COOK_BILL_ID);
    assert.dom('[data-test-give-amount]').hasValue('1500');
    await select('[data-test-give-to]', MARUF.id);
    await click('[data-test-save-give]');

    assert.deepEqual(sent, [
      {
        id: sent[0]!.id,
        fund_id: HOME_FUND_ID,
        member_id: MARUF.id,
        occurred_on: '2026-12-12',
        amount: '1500',
        bill_id: COOK_BILL_ID,
      },
    ]);
  });

  test('opened on a bill to pay, it starts on that bill and what is left of it', async function (assert) {
    // GIVEN the cook is owed ৳1,500
    // WHEN  Rabbi (owner) opens Give money on the cook's bill
    // THEN  it is for a bill, the cook's, starting at ৳1,500
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });

    await render(
      <template>
        <GiveForm @funds={{funds}} @members={{PEOPLE}} @bill={{COOK_BILL_ID}} />
      </template>,
    );

    assert.dom('[data-test-give-for="bill"] input').isChecked();
    assert.dom('[data-test-give-bill]').hasValue(COOK_BILL_ID);
    assert.dom('[data-test-give-amount]').hasValue('1500');
  });

  test('opened on an Estimated bill, it starts at the estimate and is sent by its name', async function (assert) {
    // GIVEN Gas isn't entered yet, estimated at ৳1,080
    // WHEN  Rabbi (owner) opens Give money on it from To pay, and gives
    //       Maruf the money
    // THEN  Which bill? is Gas, at ৳1,080; it says the real price counts;
    //       the give says it is for "Gas", with no bill
    const sent: GiveFields[] = [];
    worker.use(saveGiveApi((fields) => giveEntry({ id: fields.id }), sent));
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    const gas = `${toPay.lines[1]!.bill_category.id}.2026-12-01`;
    await render(
      <template>
        <GiveForm
          @funds={{funds}}
          @members={{PEOPLE}}
          @bill={{gas}}
          @now={{now}}
        />
      </template>,
    );

    assert
      .dom('[data-test-give-bill] option:checked')
      .hasText('Gas · Estimated ৳1,080');
    assert.dom('[data-test-give-amount]').hasValue('1080');
    assert
      .dom('[data-test-field="amount"]')
      .includesText('Estimated ৳1,080. The real price counts when it is paid.');
    await select('[data-test-give-to]', MARUF.id);
    await click('[data-test-save-give]');

    assert.deepEqual(sent, [
      {
        id: sent[0]!.id,
        fund_id: HOME_FUND_ID,
        member_id: MARUF.id,
        occurred_on: '2026-12-12',
        amount: '1080',
        note: 'Gas',
      },
    ]);
  });

  const purposes = [
    // [what it is for, the steps that say so, what is sent of it]
    [
      'groceries',
      async () => {
        await click('[data-test-give-for="groceries"]');
      },
      { fund_id: GROCERY_FUND_ID },
    ],
    [
      'another bill',
      async () => {
        await click('[data-test-give-for="bill"]');
        await select('[data-test-give-bill]', 'another');
        await fillIn('[data-test-field="bill_name"] input', 'Plumber');
      },
      { fund_id: HOME_FUND_ID, note: 'Plumber' },
    ],
    [
      'something else',
      async () => {
        await click('[data-test-give-for="other"]');
        await fillIn('[data-test-give-words]', 'New curtains');
      },
      { fund_id: HOME_FUND_ID, note: 'New curtains' },
    ],
  ] as const;
  for (const [purpose, say, fields] of purposes) {
    test(`money for ${purpose} is sent with what it is for`, async function (assert) {
      // GIVEN Rabbi (owner) holds both funds
      // WHEN  he gives Hijam ৳800 for ${purpose}
      // THEN  one give is sent from its fund, with the words, if any
      const sent: GiveFields[] = [];
      worker.use(saveGiveApi((fields) => giveEntry({ id: fields.id }), sent));
      this.owner.lookup('service:session').me = me('owner', { id: owner.id });
      await render(
        <template>
          <GiveForm @funds={{funds}} @members={{PEOPLE}} @now={{now}} />
        </template>,
      );

      await say();
      await select('[data-test-give-to]', HIJAM.id);
      await fillIn('[data-test-give-amount]', '800');
      await click('[data-test-save-give]');

      assert.deepEqual(sent, [
        {
          id: sent[0]!.id,
          member_id: HIJAM.id,
          occurred_on: '2026-12-12',
          amount: '800',
          ...fields,
        },
      ]);
    });
  }

  const reads = [
    // [the case, who gives, the bill it opens on, what is pressed, asked for]
    ['Groceries', owner, null, null, 0],
    ['Something else', owner, null, 'other', 0],
    ['A bill', owner, null, 'bill', 1],
    ['opened from a bill', owner, COOK_BILL_ID, null, 1],
    ['a home fund keeper, who starts on Groceries', MARUF, null, null, 0],
  ] as const;
  for (const [what, person, bill, purpose, count] of reads) {
    test(`the bills to pay are asked for only for A bill: ${what}`, async function (assert) {
      // GIVEN Rabbi (owner) holds both funds, Maruf keeps the home fund
      // WHEN  one of them opens Give money: ${what}
      // THEN  the bills to pay are asked for ${count ? 'once' : 'never'}
      const log = requestLog();
      worker.use(log.handler);
      this.owner.lookup('service:session').me = me(
        person === owner ? 'owner' : 'member',
        { id: person.id, name: person.name },
      );
      await render(
        <template>
          <GiveForm @funds={{funds}} @members={{PEOPLE}} @bill={{bill}} />
        </template>,
      );

      if (purpose) await click(`[data-test-give-for="${purpose}"]`);

      assert.deepEqual(
        await log.sent(),
        Array<string>(count).fill('GET bills/to-pay'),
      );
      assert.dom('[data-test-give-bill]').exists({ count });
    });
  }

  test("when the bills to pay can't be read, Which bill? says so and what was typed stays", async function (assert) {
    // GIVEN Rabbi (owner) typed ৳800 for Hijam; the server fails
    // WHEN  he chooses A bill, then Try again, once the server is back
    // THEN  Which bill? says it can't be read, and Give money waits for it;
    //       then it lists the bills; Hijam and ৳800 stay all along
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    worker.use(
      http.get('*/api/v1/bills/to-pay', () =>
        HttpResponse.json(
          { success: false, message: 'Failed', errors: ['Failed'] },
          { status: 500 },
        ),
      ),
    );
    const typed = () =>
      ['[data-test-give-to]', '[data-test-give-amount]'].map(
        (field) => (find(field) as HTMLSelectElement | HTMLInputElement).value,
      );
    await render(
      <template><GiveForm @funds={{funds}} @members={{PEOPLE}} /></template>,
    );
    await select('[data-test-give-to]', HIJAM.id);
    await fillIn('[data-test-give-amount]', '800');

    await click('[data-test-give-for="bill"]');
    assert
      .dom('[data-test-load-error]')
      .includesText('Which bill?')
      .includesText("Couldn't load this.");
    assert.dom('[data-test-save-give]').isDisabled();
    assert.deepEqual(typed(), [HIJAM.id, '800']);

    worker.use(billsToPayApi(toPay));
    await click('[data-test-try-again]');
    assert.dom('[data-test-give-bill]').exists();
    assert.dom('[data-test-save-give]').isNotDisabled();
    assert.deepEqual(typed(), [HIJAM.id, '800']);
  });

  test('money given to no one says so, and is not sent', async function (assert) {
    // GIVEN Rabbi (owner) opened Give money
    // WHEN  he types ৳800 and gives it, without saying who gets it
    // THEN  it asks "Choose who gets the money.", and nothing is sent
    const sent: GiveFields[] = [];
    worker.use(saveGiveApi((fields) => giveEntry({ id: fields.id }), sent));
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    await render(
      <template><GiveForm @funds={{funds}} @members={{PEOPLE}} /></template>,
    );
    await fillIn('[data-test-give-amount]', '800');

    await click('[data-test-save-give]');

    assert
      .dom('[data-test-field="member_id"] [data-test-field-error]')
      .hasText('Choose who gets the money.');
    assert.deepEqual(sent, []);
  });

  test('the owner can save another bill to our bills while giving money for it', async function (assert) {
    // GIVEN Plumber is already in our bills, which the API refuses to save
    //       again
    // WHEN  Rabbi (owner) gives Maruf ৳800 for another bill, "Plumber", and
    //       saves it to our bills as Other
    // THEN  the give is sent with the new bill and no words, and the form
    //       shows the API's refusal
    const words = 'Plumber is already in your bills. Choose it from the list.';
    const sent: GiveFields[] = [];
    worker.use(
      http.post('*/api/v1/entries/give', async ({ request }) => {
        sent.push((await request.json()) as GiveFields);
        return HttpResponse.json(
          { success: false, message: words, errors: [words] },
          { status: 409 },
        );
      }),
    );
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    await render(
      <template><GiveForm @funds={{funds}} @members={{PEOPLE}} /></template>,
    );
    await click('[data-test-give-for="bill"]');
    await select('[data-test-give-bill]', 'another');
    await fillIn('[data-test-expense-bill-name]', 'Plumber');
    await click('[data-test-expense-save-bill]');
    await select('[data-test-expense-bill-class]', 'other');
    await select('[data-test-give-to]', MARUF.id);
    await fillIn('[data-test-give-amount]', '800');

    await click('[data-test-save-give]');

    assert.deepEqual(
      sent.map(({ new_bill, note }) => ({ new_bill, note })),
      [{ new_bill: { name: 'Plumber', bill_class: 'other' }, note: undefined }],
    );
    assert.dom('[data-test-give-error]').hasText(words);
  });

  test('a fund keeper is not asked to save another bill', async function (assert) {
    // GIVEN Maruf, a member, keeps the home fund
    // WHEN  he gives money for another bill
    // THEN  he is not asked to save it to our bills
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(
      <template><GiveForm @funds={{funds}} @members={{PEOPLE}} /></template>,
    );

    await click('[data-test-give-for="bill"]');
    await select('[data-test-give-bill]', 'another');

    assert.dom('[data-test-expense-bill-name]').exists();
    assert.dom('[data-test-expense-save-bill]').doesNotExist();
  });
});
