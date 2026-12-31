import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  fillIn,
  find,
  findAll,
  render,
  select,
  triggerEvent,
  typeIn,
} from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, me } from 'colivo-web/tests/helpers/accounts';
import { rahima } from 'colivo-web/tests/helpers/contacts';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  spendable,
  HIJAM,
  MARUF,
  ME_ID,
  RECEIPT_ID,
  cashOf,
  whoCanPay,
  type CorrectionFields,
  type GroceryCorrection,
  type GroceryFields,
  correctEntryApi,
  correctionEntry,
  entry,
  entryApi,
  groceries,
  saveGroceriesApi,
  spends,
} from 'colivo-web/tests/helpers/entries';
import AddGroceries from 'colivo-web/components/expenses/add-groceries';
import {
  HOME_FUND_ID,
  GROCERY_FUND_ID,
  GROCERY_FUND,
  HOME_FUND,
  SOFA,
  SOFA_ID,
} from 'colivo-web/tests/helpers/funds';

/** A UUID, as the form makes one for each new entry (NFR-08). */
const UUID =
  /^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

module('Integration | Component | expenses/add-groceries', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("a member's form has Bought by, me first; another's groceries come from their pocket only", async function (assert) {
    // GIVEN Maruf (a member) is logged in; Hijam holds ৳1,000 of the grocery
    //       fund
    // WHEN  he adds ৳450 of "Potatoes, onions, eggs" bought by Hijam on
    //       12 Dec, with a receipt, and presses Save groceries
    // THEN  Bought by lists him first; the form says who confirms it; with
    //       Hijam chosen, Paid from offers only "Their pocket"; one save is
    //       sent with a new id, Hijam, the date, amount, items, receipt and
    //       the pocket
    const sent: GroceryFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveGroceriesApi((fields) => entry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('member');
    const members = [HIJAM, { id: ME_ID, name: 'Maruf' }];
    const spendableBy = whoCanPay([
      spends(HIJAM, cashOf(GROCERY_FUND, { held: '1000.00' })),
    ]);
    await render(
      <template>
        <AddGroceries @members={{members}} @spendableBy={{spendableBy}} />
      </template>,
    );

    assert.deepEqual(
      [
        ...document.querySelectorAll('[data-test-groceries-bought-by] option'),
      ].map((option) => option.textContent?.trim()),
      ['Maruf', 'Hijam Shusil'],
    );
    assert
      .dom('[data-test-groceries-who-confirms]')
      .hasText('The owner or a manager confirms it before it counts.');
    await fillIn('[data-test-groceries-bought-by]', HIJAM.id);
    assert.deepEqual(
      [
        ...document.querySelectorAll('[data-test-groceries-paid-from] option'),
      ].map((option) => option.textContent?.trim()),
      ['Their pocket'],
    );
    await fillIn('[data-test-groceries-date]', '2026-12-12');
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    assert.strictEqual(sent.length, 1);
    const { id, ...fields } = sent[0]!;
    assert.true(UUID.test(id), `${id} is a UUIDv7`);
    assert.deepEqual(fields, {
      member_id: HIJAM.id,
      occurred_on: '2026-12-12',
      amount: '450',
      items: 'Potatoes, onions, eggs',
      receipt_id: RECEIPT_ID,
      paid_from: 'pocket',
      with_pocket: false,
    });
  });

  const staff = [
    ['owner', 'As the owner your entry is saved right away.'],
    ['manager', 'As a manager your entry is saved right away.'],
  ] as const;
  for (const [role, line] of staff) {
    test(`the ${role}'s form has Bought by, me first, and records for anyone`, async function (assert) {
      // GIVEN the home's current members: Maruf, Hijam and me (the ${role})
      // WHEN  I add groceries bought by Maruf
      // THEN  Bought by lists me first, then the others A to Z; the form
      //       says mine are saved right away and Maruf paid from his
      //       pocket; the save names Maruf
      const sent: GroceryFields[] = [];
      worker.use(
        ...uploadsApi(),
        saveGroceriesApi((fields) => entry({ id: fields.id }), sent),
      );
      this.owner.lookup('service:session').me = me(role);
      const members = [MARUF, HIJAM, { id: ME_ID, name: 'Rabbi Hasan' }];
      await render(<template><AddGroceries @members={{members}} /></template>);

      assert.deepEqual(
        [
          ...document.querySelectorAll(
            '[data-test-groceries-bought-by] option',
          ),
        ].map((option) => option.textContent?.trim()),
        ['Rabbi Hasan', 'Hijam Shusil', 'Maruf'],
      );
      assert.dom('[data-test-groceries-who-confirms]').hasText(line);
      await fillIn('[data-test-groceries-bought-by]', MARUF.id);
      assert
        .dom('[data-test-groceries-paid-from] option:checked')
        .hasText('Their pocket');
      await fillIn('[data-test-groceries-amount]', '450');
      await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-groceries]');

      assert.strictEqual(sent[0]?.member_id, MARUF.id);
    });
  }

  test('Paid from offers the grocery fund to a buyer who holds its cash', async function (assert) {
    // GIVEN I (the owner) hold ৳1,550 of the grocery fund and Hijam ৳140;
    //       Maruf holds none
    // WHEN  I pick the grocery fund for me, then look at Hijam's and
    //       Maruf's Paid from, then save mine paid from the grocery fund
    // THEN  mine offers My pocket and Grocery fund (৳1,550); Hijam's starts
    //       again at Their pocket and shows his ৳140; Maruf's is only Their
    //       pocket, with both funds at ৳0 to spend; the save names
    //       the grocery fund, with my pocket for what it doesn't cover
    const sent: GroceryFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveGroceriesApi((fields) => entry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('owner');
    const rabbi = { id: ME_ID, name: 'Rabbi Hasan' };
    const members = [MARUF, HIJAM, rabbi];
    const spendableBy = whoCanPay([
      spends(rabbi, cashOf(GROCERY_FUND, { held: '1550.00' })),
      spends(HIJAM, cashOf(GROCERY_FUND, { held: '140.00' })),
    ]);
    await render(
      <template>
        <AddGroceries @members={{members}} @spendableBy={{spendableBy}} />
      </template>,
    );
    const offered = () =>
      [
        ...document.querySelectorAll('[data-test-groceries-paid-from] option'),
      ].map((option) => option.textContent?.trim());

    assert.deepEqual(offered(), [
      'My pocket',
      'Grocery fund (৳1,550)',
      'Home fund (৳0 to spend)',
    ]);
    await fillIn('[data-test-groceries-paid-from]', GROCERY_FUND_ID);
    await fillIn('[data-test-groceries-bought-by]', HIJAM.id);
    assert.deepEqual(offered(), [
      'Their pocket',
      'Grocery fund (৳140)',
      'Home fund (৳0 to spend)',
    ]);
    assert
      .dom('[data-test-groceries-paid-from] option:checked')
      .hasText('Their pocket');
    await fillIn('[data-test-groceries-bought-by]', MARUF.id);
    assert.deepEqual(offered(), [
      'Their pocket',
      'Grocery fund (৳0 to spend)',
      'Home fund (৳0 to spend)',
    ]);
    await fillIn('[data-test-groceries-bought-by]', ME_ID);
    await fillIn('[data-test-groceries-paid-from]', GROCERY_FUND_ID);
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    assert.deepEqual(
      [sent[0]?.paid_from, sent[0]?.fund_id, sent[0]?.with_pocket],
      ['held', GROCERY_FUND_ID, true],
    );
  });

  test('Paid from offers the grocery money given to a buyer who has some left', async function (assert) {
    // GIVEN Hijam holds ৳140 of the grocery fund and can spend ৳300 given
    //       to him; Maruf can spend ৳500 given to him; I (the owner) have
    //       neither
    // WHEN  I look at Paid from for me, Hijam and Maruf, then save Maruf's
    //       ৳600 paid from the grocery money given
    // THEN  mine is only My pocket, with both funds at ৳0 to spend;
    //       Hijam's adds the money given after the
    //       funds; Maruf's offers it alone; the part field reads
    //       "From the money given (৳)", up to ৳500, and what is above it
    //       comes from their pocket; the save sends given
    const sent: GroceryFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveGroceriesApi((fields) => entry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('owner');
    const rabbi = { id: ME_ID, name: 'Rabbi Hasan' };
    const members = [MARUF, HIJAM, rabbi];
    const spendableBy = whoCanPay([
      spends(HIJAM, cashOf(GROCERY_FUND, { held: '140.00', given: '300.00' })),
      spends(MARUF, cashOf(GROCERY_FUND, { given: '500.00' })),
    ]);
    await render(
      <template>
        <AddGroceries @members={{members}} @spendableBy={{spendableBy}} />
      </template>,
    );
    const offered = () =>
      [
        ...document.querySelectorAll('[data-test-groceries-paid-from] option'),
      ].map((option) => option.textContent?.trim());

    assert.deepEqual(offered(), [
      'My pocket',
      'Grocery fund (৳0 to spend)',
      'Home fund (৳0 to spend)',
    ]);
    await fillIn('[data-test-groceries-bought-by]', HIJAM.id);
    assert.deepEqual(offered(), [
      'Their pocket',
      'Grocery fund (৳140)',
      'Home fund (৳0 to spend)',
      'Grocery fund money given (৳300)',
    ]);
    await fillIn('[data-test-groceries-bought-by]', MARUF.id);
    assert.deepEqual(offered(), [
      'Their pocket',
      'Grocery fund (৳0 to spend)',
      'Home fund (৳0 to spend)',
      'Grocery fund money given (৳500)',
    ]);
    await fillIn('[data-test-groceries-paid-from]', `${GROCERY_FUND_ID}-given`);
    assert
      .dom('[data-test-field="shared_part"]')
      .includesText('From the money given (৳)')
      .includesText(
        'Up to ৳500. Leave empty to use all they can. Anything above it comes from their pocket.',
      );
    await fillIn('[data-test-groceries-date]', '2026-12-12');
    await fillIn('[data-test-groceries-amount]', '600');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    assert.deepEqual(sent, [
      groceries({
        id: sent[0]?.id,
        member_id: MARUF.id,
        amount: '600',
        paid_from: 'given',
        fund_id: GROCERY_FUND_ID,
        with_pocket: true,
      }),
    ]);
  });

  test('Paid from offers the home fund cash a buyer can spend', async function (assert) {
    // GIVEN I (the owner) can spend ৳300 of the home fund; Maruf can spend
    //       none of it
    // WHEN  I look at Paid from for me and Maruf, then save my ৳450 paid
    //       from the home fund
    // THEN  mine offers Home fund (৳300), and the part field reads "From
    //       the home fund (৳)", up to ৳300; Maruf's has both funds at ৳0 to
    //       spend; the save names it
    const sent: GroceryFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveGroceriesApi((fields) => entry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('owner');
    const rabbi = { id: ME_ID, name: 'Rabbi Hasan' };
    const members = [MARUF, rabbi];
    const spendableBy = whoCanPay([
      spends(rabbi, cashOf(HOME_FUND, { held: '300.00' })),
    ]);
    await render(
      <template>
        <AddGroceries @members={{members}} @spendableBy={{spendableBy}} />
      </template>,
    );
    const offered = () =>
      [
        ...document.querySelectorAll('[data-test-groceries-paid-from] option'),
      ].map((option) => option.textContent?.trim());

    assert.deepEqual(offered(), [
      'My pocket',
      'Grocery fund (৳0 to spend)',
      'Home fund (৳300)',
    ]);
    await fillIn('[data-test-groceries-bought-by]', MARUF.id);
    assert.deepEqual(offered(), [
      'Their pocket',
      'Grocery fund (৳0 to spend)',
      'Home fund (৳0 to spend)',
    ]);
    await fillIn('[data-test-groceries-bought-by]', ME_ID);
    await fillIn('[data-test-groceries-paid-from]', HOME_FUND_ID);
    assert
      .dom('[data-test-field="shared_part"]')
      .includesText('From the home fund (৳)')
      .includesText('Up to ৳300.');
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    assert.deepEqual(
      [sent[0]?.paid_from, sent[0]?.fund_id, sent[0]?.with_pocket],
      ['held', HOME_FUND_ID, true],
    );
  });

  const parts = [
    // [the fund's part, as typed, what is sent for it]
    ['left empty', '', {}],
    ['filled', '100', { shared_part: '100' }],
  ] as const;
  for (const [what, typed, part] of parts) {
    test(`the grocery fund asks its part, up to what I hold, and sends it only when filled (${what})`, async function (assert) {
      // GIVEN Maruf (a member) holds ৳140 of the grocery fund
      // WHEN  he picks the grocery fund for ৳450 of groceries, with From the
      //       grocery fund ${what}, and saves
      // THEN  the field shows only for a fund, says what it can be and that
      //       the rest comes from his pocket; the save sends with_pocket and
      //       the part typed, if any
      const sent: GroceryFields[] = [];
      worker.use(
        ...uploadsApi(),
        saveGroceriesApi((fields) => entry({ id: fields.id }), sent),
      );
      this.owner.lookup('service:session').me = me('member');
      const spendableBy = whoCanPay([
        spends(
          { id: ME_ID, name: 'Rabbi' },
          cashOf(GROCERY_FUND, { held: '140.00' }),
        ),
      ]);
      await render(
        <template><AddGroceries @spendableBy={{spendableBy}} /></template>,
      );

      assert.dom('[data-test-groceries-shared-part]').doesNotExist();
      await fillIn('[data-test-groceries-paid-from]', GROCERY_FUND_ID);
      assert
        .dom('[data-test-field="shared_part"]')
        .includesText('From the grocery fund (৳)')
        .includesText(
          'Up to ৳140. Leave empty to use all you can. Anything above it comes from your pocket.',
        );
      if (typed) await fillIn('[data-test-groceries-shared-part]', typed);
      await fillIn('[data-test-groceries-date]', '2026-12-12');
      await fillIn('[data-test-groceries-amount]', '450');
      await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-groceries]');

      assert.deepEqual(sent, [
        groceries({
          id: sent[0]?.id,
          paid_from: 'held',
          fund_id: GROCERY_FUND_ID,
          with_pocket: true,
          ...part,
        }),
      ]);
    });
  }

  const anyFund = [
    // [the money, Paid from's value, its part's label, what is sent of it]
    ['cash held of a new fund', SOFA_ID, 'From New sofa (৳)', 'held'],
    [
      'money given from a new fund',
      `${SOFA_ID}-given`,
      'From the money given (৳)',
      'given',
    ],
  ] as const;
  for (const [money, value, label, paid_from] of anyFund) {
    test(`groceries paid from ${money} name the fund`, async function (assert) {
      // GIVEN Maruf keeps New sofa, with ৳900 of it, and was given ৳600 of it
      // WHEN  he pays ৳1,000 of groceries from ${money}, with a receipt
      // THEN  its part reads "${label}"; the save says whose money it was and
      //       names New sofa, with his pocket for the rest
      const sent: GroceryFields[] = [];
      worker.use(
        ...uploadsApi(),
        saveGroceriesApi((fields) => entry({ id: fields.id }), sent),
      );
      this.owner.lookup('service:session').me = me('member');
      const spendableBy = whoCanPay(
        [
          spends(
            { id: ME_ID, name: 'Maruf' },
            cashOf(SOFA, { held: '900.00', given: '600.00' }),
          ),
        ],
        [GROCERY_FUND, HOME_FUND, SOFA],
      );
      await render(
        <template><AddGroceries @spendableBy={{spendableBy}} /></template>,
      );
      await fillIn('[data-test-groceries-items]', 'Rice');

      await select('[data-test-groceries-paid-from]', value);
      assert.dom('[data-test-field="shared_part"]').includesText(label);
      await fillIn('[data-test-groceries-amount]', '1000');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-groceries]');

      assert.deepEqual(
        sent.map(({ paid_from, fund_id, with_pocket }) => ({
          paid_from,
          fund_id,
          with_pocket,
        })),
        [{ paid_from, fund_id: SOFA_ID, with_pocket: true }],
      );
    });
  }

  test('sent again once its new fund has nothing left, Paid from starts at my pocket', async function (assert) {
    // GIVEN Maruf's rejected groceries were paid from New sofa, of which he
    //       has nothing left
    // WHEN  he opens the form to fix them
    // THEN  Paid from starts at his pocket, as New sofa isn't offered
    this.owner.lookup('service:session').me = me('member');
    const rejected = entry({
      member: { id: ME_ID, name: 'Maruf' },
      status: 'rejected',
      pocket_part: '0.00',
      shared_part: '450.00',
      shared_from: 'held',
      fund: SOFA,
      spendable: { funds: [GROCERY_FUND, HOME_FUND, SOFA], cash: [] },
    });

    await render(<template><AddGroceries @entry={{rejected}} /></template>);

    assert.dom('[data-test-groceries-paid-from]').hasValue('pocket');
    assert.dom('[data-test-groceries-shared-part]').doesNotExist();
  });

  test('Save asks for the receipt until one is uploaded', async function (assert) {
    // GIVEN Maruf filled in ৳450 of "Potatoes, onions, eggs"
    // WHEN  he presses Save groceries without a receipt
    // THEN  nothing is sent and the form asks for the receipt
    const log = requestLog();
    worker.use(log.handler);
    this.owner.lookup('service:session').me = me('member');
    await render(<template><AddGroceries /></template>);
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');

    await click('[data-test-save-groceries]');

    assert.deepEqual(await log.sent(), []);
    assert
      .dom('[data-test-receipt-error]')
      .hasText('Add a receipt, screenshot or photo.');
  });

  const refusals = [
    // [case, status, the API's error, where it shows, its words]
    [
      'amount',
      422,
      'body.amount: Input should be greater than 0',
      '[data-test-field="amount"] [data-test-field-error]',
      'Input should be greater than 0',
    ],
    [
      'items',
      422,
      'body.items: String should have at most 200 characters',
      '[data-test-field="items"] [data-test-field-error]',
      'String should have at most 200 characters',
    ],
    [
      'date',
      400,
      "Groceries can't be dated after today.",
      '[data-test-groceries-error]',
      "Groceries can't be dated after today.",
    ],
  ] as const;
  for (const [name, status, error, where, words] of refusals) {
    test(`shows the API's refusal on the form (${name})`, async function (assert) {
      // GIVEN the API refuses the groceries: ${error}
      // WHEN  Maruf saves them with a receipt
      // THEN  the form shows the API's words where they belong
      worker.use(
        ...uploadsApi(),
        http.post('*/api/v1/entries/groceries', () =>
          HttpResponse.json(
            {
              success: false,
              message: status === 400 ? error : 'Invalid input',
              errors: [error],
            },
            { status },
          ),
        ),
      );
      this.owner.lookup('service:session').me = me('member');
      await render(<template><AddGroceries /></template>);
      await fillIn('[data-test-groceries-amount]', '450');
      await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
      await triggerEvent('[data-test-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });

      await click('[data-test-save-groceries]');

      assert.dom(where).hasText(words);
    });
  }

  /** Fill in Maruf's ৳450 of groceries with a receipt, and press Save. */
  async function saveMarufs(): Promise<void> {
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');
  }

  test('after a save the form is empty, and the next groceries get a new id', async function (assert) {
    // GIVEN Maruf saved ৳450 of groceries
    // WHEN  he fills the form in again and saves
    // THEN  the form was empty after the first save; the second save has
    //       another id, so it is a new entry
    const sent: GroceryFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveGroceriesApi((fields) => entry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('member');
    await render(<template><AddGroceries /></template>);
    await saveMarufs();
    assert.dom('[data-test-groceries-amount]').hasValue('');
    assert.dom('[data-test-groceries-items]').hasValue('');

    await saveMarufs();

    assert.notStrictEqual(sent[1]?.id, sent[0]?.id);
  });

  test('Save after a failed send sends the same id again', async function (assert) {
    // GIVEN Maruf's save of ৳450 of groceries failed on the server
    // WHEN  he presses Save groceries again
    // THEN  the second send has the same id, so the API saves it once
    const sent: GroceryFields[] = [];
    let failed = false;
    worker.use(
      ...uploadsApi(),
      http.post('*/api/v1/entries/groceries', async ({ request }) => {
        sent.push((await request.json()) as GroceryFields);
        if (failed) {
          return HttpResponse.json(
            { success: true, message: 'Groceries saved', data: entry() },
            { status: 201 },
          );
        }
        failed = true;
        return HttpResponse.json(
          { success: false, message: 'Something went wrong.' },
          { status: 500 },
        );
      }),
    );
    this.owner.lookup('service:session').me = me('member');
    await render(<template><AddGroceries /></template>);
    await saveMarufs();

    await click('[data-test-save-groceries]');

    assert.strictEqual(sent.length, 2);
    assert.strictEqual(sent[1]?.id, sent[0]?.id);
  });

  test('a 409 shows its message on the form', async function (assert) {
    // GIVEN the API says this entry's id was saved with other details (409)
    // WHEN  Maruf saves his groceries
    // THEN  the form shows the API's words
    worker.use(
      ...uploadsApi(),
      http.post('*/api/v1/entries/groceries', () =>
        HttpResponse.json(
          {
            success: false,
            message: 'That entry was already saved with other details.',
            errors: ['That entry was already saved with other details.'],
          },
          { status: 409 },
        ),
      ),
    );
    this.owner.lookup('service:session').me = me('member');
    await render(<template><AddGroceries /></template>);

    await saveMarufs();

    assert
      .dom('[data-test-groceries-error]')
      .hasText('That entry was already saved with other details.');
  });

  test('+ Add item turns the amount into the running sum of the items', async function (assert) {
    // GIVEN Maruf (a member) opens Add groceries
    // WHEN  he adds two items, Rice ৳300 and Oil ৳180.50, then removes Oil,
    //       then removes Rice
    // THEN  with items, Items is hidden and Amount is read-only with their
    //       sum (৳480.50, then ৳300); with none left, Amount and Items are
    //       as before
    this.owner.lookup('service:session').me = me('member');
    await render(<template><AddGroceries /></template>);

    await click('[data-test-add-line]');
    await fillIn('[data-test-line="0"] [data-test-line-name]', 'Rice');
    await fillIn('[data-test-line="0"] [data-test-line-price]', '300');
    await click('[data-test-add-line]');
    await fillIn('[data-test-line="1"] [data-test-line-name]', 'Oil');
    await fillIn('[data-test-line="1"] [data-test-line-price]', '180.50');

    assert.dom('[data-test-groceries-items]').doesNotExist();
    assert
      .dom('[data-test-groceries-amount]')
      .hasValue('480.50')
      .hasAttribute('readonly');
    await click('[data-test-line="1"] [data-test-remove-line]');
    assert.dom('[data-test-groceries-amount]').hasValue('300.00');
    await click('[data-test-line="0"] [data-test-remove-line]');
    assert.dom('[data-test-line]').doesNotExist();
    assert.dom('[data-test-groceries-items]').exists();
    assert
      .dom('[data-test-groceries-amount]')
      .hasValue('')
      .doesNotHaveAttribute('readonly');
  });

  test('typing in an item line keeps the cursor in that field', async function (assert) {
    // GIVEN Maruf (a member) opens Add groceries and adds an item line
    // WHEN  he types "Rice" in its name and "300" in its price, one
    //       character at a time
    // THEN  each is still the same field, focused, with the whole text
    this.owner.lookup('service:session').me = me('member');
    await render(<template><AddGroceries /></template>);
    await click('[data-test-add-line]');

    for (const [field, text] of [
      ['[data-test-line="0"] [data-test-line-name]', 'Rice'],
      ['[data-test-line="0"] [data-test-line-price]', '300'],
    ] as const) {
      const typedIn = find(field) as HTMLInputElement;
      await typeIn(typedIn, text);

      assert.strictEqual(find(field), typedIn, `${field} is the same field`);
      assert.strictEqual(document.activeElement, typedIn, `${field} has focus`);
      assert.dom(field).hasValue(text);
    }
  });

  test('saving with items sends them in order, and no amount or items text', async function (assert) {
    // GIVEN Maruf (a member) adds Rice ৳300 and Oil ৳180.50 with a receipt
    // WHEN  he presses Save groceries
    // THEN  the save sends both items in order, with no amount or items
    const sent: GroceryFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveGroceriesApi((fields) => entry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('member');
    await render(<template><AddGroceries /></template>);
    await fillIn('[data-test-groceries-date]', '2026-12-12');
    await click('[data-test-add-line]');
    await fillIn('[data-test-line="0"] [data-test-line-name]', 'Rice');
    await fillIn('[data-test-line="0"] [data-test-line-price]', '300');
    await click('[data-test-add-line]');
    await fillIn('[data-test-line="1"] [data-test-line-name]', 'Oil');
    await fillIn('[data-test-line="1"] [data-test-line-price]', '180.50');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });

    await click('[data-test-save-groceries]');

    const { id, ...fields } = sent[0]!;
    assert.true(UUID.test(id), `${id} is a UUIDv7`);
    assert.deepEqual(fields, {
      occurred_on: '2026-12-12',
      lines: [
        { name: 'Rice', price: '300' },
        { name: 'Oil', price: '180.50' },
      ],
      receipt_id: RECEIPT_ID,
      paid_from: 'pocket',
      with_pocket: false,
    });
  });

  test('Paid from lists both funds to a buyer with nothing to spend, but neither can be chosen', async function (assert) {
    // GIVEN Maruf (a member) holds no fund cash and has no money given
    // WHEN  he opens Add groceries
    // THEN  Paid from lists his pocket, then both funds with ৳0 to spend,
    //       which can't be chosen
    this.owner.lookup('service:session').me = me('member');
    const spendableBy = whoCanPay([spends({ id: ME_ID, name: 'Maruf' })]);

    await render(
      <template><AddGroceries @spendableBy={{spendableBy}} /></template>,
    );

    assert.deepEqual(
      findAll('[data-test-groceries-paid-from] option').map((each) => [
        each.textContent?.trim(),
        (each as HTMLOptionElement).disabled,
      ]),
      [
        ['My pocket', false],
        ['Grocery fund (৳0 to spend)', true],
        ['Home fund (৳0 to spend)', true],
      ],
    );
  });

  test('editing fund groceries offers Paid from from what the answer says the buyer can spend', async function (assert) {
    // GIVEN Maruf's ৳450 of groceries wait, all from the grocery fund; the
    //       API says he can spend ৳500 of it, these ৳450 included
    // WHEN  he edits them
    // THEN  Paid from offers "Grocery fund (৳500)" and starts on it
    this.owner.lookup('service:session').me = me('member');
    const fundGroceries = entry({
      member: { id: ME_ID, name: 'Maruf' },
      pocket_part: '0.00',
      shared_part: '450.00',
      shared_from: 'held',
      fund: GROCERY_FUND,
      spendable: spendable(cashOf(GROCERY_FUND, { held: '500.00' })),
    });

    await render(
      <template><AddGroceries @entry={{fundGroceries}} /></template>,
    );

    assert.deepEqual(
      findAll('[data-test-groceries-paid-from] option').map((each) =>
        each.textContent?.trim(),
      ),
      ['My pocket', 'Grocery fund (৳500)', 'Home fund (৳0 to spend)'],
    );
    assert.dom('[data-test-groceries-paid-from]').hasValue(GROCERY_FUND_ID);
  });

  const editRefusals = [
    // [status, the API's message or error, where it shows, its words]
    [
      400,
      "Groceries can't be dated after today.",
      '[data-test-groceries-error]',
      "Groceries can't be dated after today.",
    ],
    [
      403,
      'Only its sender, the owner or a manager edits an entry.',
      '[data-test-groceries-error]',
      'Only its sender, the owner or a manager edits an entry.',
    ],
    [
      409,
      'Only a waiting entry can be changed.',
      '[data-test-groceries-error]',
      'Only a waiting entry can be changed.',
    ],
    [
      422,
      'body.reason: String should have at most 200 characters',
      '[data-test-field="reason"] [data-test-field-error]',
      'String should have at most 200 characters',
    ],
  ] as const;
  test("an edit shows the API's refusal and stays open", async function (assert) {
    // GIVEN Maruf's waiting groceries, and an API that refuses the edit
    //       (400, 403, 409 or 422)
    // WHEN  he presses Save changes
    // THEN  the form shows the API's words where they belong and is not
    //       closed
    this.owner.lookup('service:session').me = me('member');
    const waiting = entry({ can_edit: true });
    let closed = 0;
    const close = () => closed++;

    for (const [status, error, where, words] of editRefusals) {
      worker.use(
        // A 403 reads who I am again: my role may have changed.
        loggedInAs('member'),
        http.put('*/api/v1/entries/:id', () =>
          HttpResponse.json(
            {
              success: false,
              message: status === 422 ? 'Invalid input' : error,
              errors: [error],
            },
            { status },
          ),
        ),
      );
      await render(
        <template>
          <AddGroceries @entry={{waiting}} @onSaved={{close}} />
        </template>,
      );

      await click('[data-test-save-groceries]');

      assert.dom(where).hasText(words, `${status}`);
    }
    assert.strictEqual(closed, 0);
  });

  /** Maruf's confirmed ৳800: ৳300 of the grocery fund and his pocket. */
  const confirmed = entry({
    member: { id: ME_ID, name: 'Maruf' },
    amount: '800.00',
    pocket_part: '500.00',
    shared_part: '300.00',
    shared_from: 'held',
    fund: GROCERY_FUND,
    receipt_id: '01a1fd00-0000-7000-8000-0000000f00aa',
    status: 'confirmed',
    can_correct: true,
    spendable: spendable(cashOf(GROCERY_FUND, { held: '1000.00' })),
  });

  test("a member's correction needs a reason and keeps where it was paid from", async function (assert) {
    // GIVEN Maruf's confirmed ৳800, ৳300 of it from the grocery fund
    // WHEN  he corrects it to ৳700 with a new receipt, and presses Send
    //       correction before and after giving a reason
    // THEN  Paid from and the ৳300 can't be changed; with no reason nothing
    //       is sent and it says so; then one correction is sent with a new
    //       id, the same source and shared part, and the reason
    const sent: CorrectionFields[] = [];
    worker.use(
      ...uploadsApi(),
      correctEntryApi(() => correctionEntry(), sent),
      entryApi(confirmed),
    );
    this.owner.lookup('service:session').me = me('member');
    await render(<template><AddGroceries @entry={{confirmed}} /></template>);

    assert
      .dom('[data-test-groceries-paid-from]')
      .isDisabled()
      .hasText('Grocery fund + pocket');
    assert
      .dom('[data-test-groceries-shared-part]')
      .hasValue('300')
      .hasAttribute('readonly');
    assert.dom('[data-test-field="reason"] label').hasText('Reason (required)');
    assert.dom('[data-test-save-groceries]').hasText('Send correction');
    await fillIn('[data-test-groceries-amount]', '700');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');
    assert
      .dom('[data-test-field="reason"] [data-test-field-error]')
      .hasText('Say why it is corrected.');
    assert.deepEqual(sent, []);
    await fillIn('[data-test-groceries-reason]', 'Receipt says 700');
    await click('[data-test-save-groceries]');

    assert.strictEqual(sent.length, 1);
    const { id, ...fields } = sent[0]!;
    assert.true(UUID.test(id), 'a new id');
    assert.deepEqual(fields, {
      kind: 'grocery',
      occurred_on: '2026-12-12',
      amount: '700',
      items: 'Potatoes, onions, eggs',
      receipt_id: RECEIPT_ID,
      paid_from: 'held',
      fund_id: GROCERY_FUND_ID,
      with_pocket: true,
      shared_part: '300',
      reason: 'Receipt says 700',
    });
  });

  test("a member's new amount on groceries all from a fund is paid from their pocket", async function (assert) {
    // GIVEN Maruf's confirmed ৳300, all from the grocery fund
    // WHEN  he corrects it to ৳350
    // THEN  ৳300 stays from the fund, with his pocket for the rest
    const sent: CorrectionFields[] = [];
    const allFund = entry({
      ...confirmed,
      amount: '300.00',
      pocket_part: '0.00',
    });
    worker.use(
      correctEntryApi(() => correctionEntry(), sent),
      entryApi(allFund),
    );
    this.owner.lookup('service:session').me = me('member');
    await render(<template><AddGroceries @entry={{allFund}} /></template>);

    await fillIn('[data-test-groceries-amount]', '350');
    await fillIn('[data-test-groceries-reason]', 'Typo');
    await click('[data-test-save-groceries]');

    const [{ paid_from, fund_id, with_pocket, shared_part } = {}] =
      sent as GroceryCorrection[];
    assert.deepEqual(
      { paid_from, fund_id, with_pocket, shared_part },
      {
        paid_from: 'held',
        fund_id: GROCERY_FUND_ID,
        with_pocket: true,
        shared_part: '300',
      },
    );
  });

  for (const [role, offered] of [
    ['owner', true],
    ['manager', true],
    ['member', false],
  ] as const) {
    test(`someone new to pay is offered to the owner and managers (${role})`, async function (assert) {
      // GIVEN Rahima is one of the contacts; I am the ${role}
      // WHEN  I open Paid to, and choose + Someone new where it is offered
      // THEN  Rahima is offered to everyone; + Someone new, last, only to the
      //       owner and managers, and it asks a name and an optional phone
      const contacts = [rahima];
      this.owner.lookup('service:session').me = me(role);
      await render(
        <template><AddGroceries @contacts={{contacts}} /></template>,
      );

      assert.deepEqual(
        findAll('[data-test-expense-paid-to] option').map((each) =>
          each.textContent?.trim(),
        ),
        [
          'No one named',
          'Rahima Begum (Cook)',
          ...(offered ? ['+ Someone new'] : []),
        ],
      );
      assert.dom('[data-test-expense-paid-to-name]').doesNotExist();
      if (!offered) return;
      await select('[data-test-expense-paid-to]', 'new');
      assert.dom('[data-test-field="paid_to_name"] label').hasText('Name');
      assert
        .dom('[data-test-field="paid_to_phone"] label')
        .hasText('Phone (optional)');
    });
  }

  test("a phone that isn't one shows under Phone, and what was typed stays", async function (assert) {
    // GIVEN Rabbi (owner) typed ৳450 of groceries paid to + Someone new,
    //       Karim Store, with the phone "019"
    // WHEN  he saves, and the API refuses the phone
    // THEN  Phone says so; Karim Store and "019" stay
    worker.use(
      ...uploadsApi(),
      http.post('*/api/v1/entries/groceries', () =>
        HttpResponse.json(
          {
            success: false,
            message: 'Invalid input',
            errors: [
              'body.new_paid_to.phone: Value error, Enter a phone number.',
            ],
          },
          { status: 422 },
        ),
      ),
    );
    this.owner.lookup('service:session').me = me('owner');
    await render(<template><AddGroceries /></template>);
    await select('[data-test-expense-paid-to]', 'new');
    await fillIn('[data-test-expense-paid-to-name]', 'Karim Store');
    await fillIn('[data-test-expense-paid-to-phone]', '019');

    await saveMarufs();

    assert
      .dom('[data-test-field="paid_to_phone"] [data-test-field-error]')
      .includesText('Enter a phone number.');
    assert.dom('[data-test-expense-paid-to-name]').hasValue('Karim Store');
    assert.dom('[data-test-expense-paid-to-phone]').hasValue('019');
  });
});
