import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, me } from 'colivo-web/tests/helpers/accounts';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  type GiveFields,
  entriesMonth,
  entry,
  saveGiveApi,
} from 'colivo-web/tests/helpers/entries';
import {
  GROCERY_FUND_ID,
  HIJAM,
  MARUF,
  SHUSIL,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  keeper,
  shopper,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import GiveMoneyPage from 'colivo-web/components/funds/give-money-page';

/** The home's current members. */
const members = [owner, HIJAM, MARUF, SHUSIL].map(({ id, name }) => ({
  id,
  name,
}));

/** 10 am in Dhaka on 12 Dec 2026. */
const now = new Date('2026-12-12T04:00:00Z');

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

/** Shusil, a keeper, holds ৳1,500; ৳500 is with Maruf. */
const funds = [
  groceryFund({
    keepers: [keeper(SHUSIL)],
    holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '1500.00')],
    with_shoppers: [shopper(MARUF)],
    with_shoppers_total: '500.00',
  }),
  homeFund(),
];

module('Integration | Component | funds/give-money-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('a holder gives a shopper grocery money from the cash they hold', async function (assert) {
    // GIVEN Shusil (a keeper) holds ৳1,500 of the grocery fund; ৳500 is
    //       with Maruf
    // WHEN  Give money shows, and she chooses Hijam and ৳500, and gives it
    // THEN  the card reads "Grocery fund cash you hold ৳1,500" and "Plus
    //       ৳500 out with Maruf · you can give up to ৳1,500"; Who is
    //       shopping lists the current members but her, A to Z; the button
    //       reads "Give ৳500 to Hijam"; one give is sent with the grocery
    //       fund, Hijam, today and ৳500
    const sent: GiveFields[] = [];
    worker.use(
      ...fundsApi(funds),
      saveGiveApi((fields) => entry({ id: fields.id, kind: 'give' }), sent),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: 'Shusil',
    });
    this.owner.lookup('service:funds').shown = funds;
    await render(
      <template><GiveMoneyPage @members={{members}} @now={{now}} /></template>,
    );

    assert.dom('[data-test-cash-you-hold]').includesText('৳1,500');
    assert
      .dom('[data-test-cash-you-hold]')
      .includesText('Plus ৳500 out with Maruf · you can give up to ৳1,500');
    assert.deepEqual(texts('[data-test-give-shopper] option'), [
      'Choose who is shopping',
      'Hijam Shusil',
      'Maruf',
      'Rabbi Hasan',
    ]);
    await fillIn('[data-test-give-shopper]', HIJAM.id);
    await fillIn('[data-test-give-amount]', '500');
    assert.dom('[data-test-save-give]').hasText('Give ৳500 to Hijam');
    await click('[data-test-save-give]');

    assert.strictEqual(sent.length, 1);
    const { id, ...fields } = sent[0]!;
    assert.ok(id, 'a new id');
    assert.deepEqual(fields, {
      fund_id: GROCERY_FUND_ID,
      member_id: HIJAM.id,
      occurred_on: '2026-12-12',
      amount: '500',
    });
  });

  test('says who confirms the money before they can spend it', async function (assert) {
    // GIVEN Shusil (a keeper) holds ৳1,500 of the grocery fund
    // WHEN  Give money shows, and she chooses Maruf
    // THEN  it says the shopper confirms it before they can spend it, then
    //       names Maruf
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: 'Shusil',
    });
    this.owner.lookup('service:funds').shown = funds;
    await render(
      <template><GiveMoneyPage @members={{members}} @now={{now}} /></template>,
    );

    assert
      .dom('[data-test-give-who-confirms]')
      .hasText('The shopper confirms it before they can spend it.');
    await fillIn('[data-test-give-shopper]', MARUF.id);

    assert
      .dom('[data-test-give-who-confirms]')
      .hasText('Maruf confirms it before they can spend it.');
  });

  test('after a give the form is empty, the figures are its answer, and the next give gets a new id', async function (assert) {
    // GIVEN Shusil holds ৳1,500 of the grocery fund; she gave Hijam ৳500
    // WHEN  the give is answered, and she gives Maruf ৳200 next
    // THEN  Who is shopping and Amount are empty again; only the give is
    //       sent and the card shows the ৳1,000 she holds now; the second
    //       give has another id
    const sent: GiveFields[] = [];
    const log = requestLog();
    const after = [
      groceryFund({
        keepers: [keeper(SHUSIL)],
        holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '1000.00')],
        with_shoppers: [shopper(HIJAM), shopper(MARUF)],
        with_shoppers_total: '1000.00',
      }),
    ];
    worker.use(
      log.handler,
      saveGiveApi(
        (fields) => ({
          ...entry({ id: fields.id, kind: 'give', fund: 'grocery' }),
          funds: after,
          spendable_by: [],
        }),
        sent,
      ),
    );
    this.owner.lookup('service:entries').month = entriesMonth();
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: 'Shusil',
    });
    this.owner.lookup('service:funds').shown = funds;
    await render(
      <template><GiveMoneyPage @members={{members}} @now={{now}} /></template>,
    );
    await fillIn('[data-test-give-shopper]', HIJAM.id);
    await fillIn('[data-test-give-amount]', '500');
    await click('[data-test-save-give]');

    assert.dom('[data-test-give-shopper]').hasValue('');
    assert.dom('[data-test-give-amount]').hasValue('');
    assert.dom('[data-test-cash-you-hold]').includesText('৳1,000');
    assert.deepEqual(await log.sent(), ['POST entries/give']);

    await fillIn('[data-test-give-shopper]', MARUF.id);
    await fillIn('[data-test-give-amount]', '200');
    await click('[data-test-save-give]');
    assert.notStrictEqual(sent[1]!.id, sent[0]!.id);
  });

  test('Give money counts only the cash I can spend, not what a handover locks', async function (assert) {
    // GIVEN Shusil holds ৳1,500 of the grocery fund, ৳1,000 of it locked
    //       in a handover waiting for Rabbi
    // WHEN  Give money shows
    // THEN  it reads "Grocery fund cash you hold ৳500" and "you can give up
    //       to ৳500"
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: 'Shusil',
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        keepers: [keeper(SHUSIL)],
        holders: [
          holder(owner, '0.00', 'owner'),
          {
            ...holder(SHUSIL, '1500.00'),
            locked: '1000.00',
            can_spend: '500.00',
          },
        ],
      }),
      homeFund(),
    ];

    await render(
      <template><GiveMoneyPage @members={{members}} @now={{now}} /></template>,
    );

    assert.dom('[data-test-cash-you-hold]').includesText('৳500');
    assert
      .dom('[data-test-cash-you-hold]')
      .includesText('You can give up to ৳500');
  });

  test('the hint says what the shopper can spend once both are chosen', async function (assert) {
    // GIVEN Shusil holds ৳1,500 of the grocery fund
    // WHEN  Give money shows, then she chooses Hijam and ৳500
    // THEN  the hint first gives the rules only, then starts "Hijam can
    //       spend up to ৳500 on groceries."
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: 'Shusil',
    });
    this.owner.lookup('service:funds').shown = funds;
    await render(
      <template><GiveMoneyPage @members={{members}} @now={{now}} /></template>,
    );
    const rules =
      "You can't give more than the cash you hold, even if another holder has more. Leftover is handed back to a grocery fund holder, who confirms it.";

    assert.dom('[data-test-give-hint]').hasText(rules);
    await fillIn('[data-test-give-shopper]', HIJAM.id);
    await fillIn('[data-test-give-amount]', '500');
    assert
      .dom('[data-test-give-hint]')
      .hasText(`Hijam can spend up to ৳500 on groceries. ${rules}`);
  });

  test('Money with members now lists each shopper with grocery money left', async function (assert) {
    // GIVEN Hijam has ৳80 left of money given to him and Maruf ৳500; Rabbi
    //       spent all he was given
    // WHEN  Give money shows
    // THEN  Money with members now lists Hijam ৳80 and Maruf ৳500, each
    //       "Groceries" from the "Grocery fund"; not Rabbi
    this.owner.lookup('service:session').me = me('member', {
      id: SHUSIL.id,
      name: 'Shusil',
    });
    this.owner.lookup('service:funds').shown = [
      groceryFund({
        holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
        with_shoppers: [
          shopper(HIJAM, '500.00', { spent: '420.00', left: '80.00' }),
          shopper(MARUF),
          shopper(owner, '1450.00', { spent: '1450.00', left: '0.00' }),
        ],
        with_shoppers_total: '580.00',
      }),
      homeFund(),
    ];
    await render(
      <template><GiveMoneyPage @members={{members}} @now={{now}} /></template>,
    );

    assert.deepEqual(
      findAll('[data-test-with-members] tbody tr').map((row) =>
        [...row.querySelectorAll('th, td')].map((cell) =>
          cell.textContent?.trim(),
        ),
      ),
      [
        ['Hijam', 'Groceries', 'Grocery fund', '৳80'],
        ['Maruf', 'Groceries', 'Grocery fund', '৳500'],
      ],
    );
  });

  const refusals = [
    // [status, the API's words]
    [400, "You can't give more than the cash you hold."],
    [403, 'Only a grocery fund holder gives grocery money.'],
    [404, 'Member not found.'],
    [409, 'That entry was already saved with other details.'],
  ] as const;
  for (const [status, words] of refusals) {
    test(`shows the API's refusal and keeps what was typed (${status})`, async function (assert) {
      // GIVEN the API refuses the give with ${status}: ${words}
      // WHEN  Shusil gives Maruf ৳5,000
      // THEN  Give money shows the API's words; Maruf and ৳5,000 stay
      worker.use(
        http.post('*/api/v1/entries/give', () =>
          HttpResponse.json(
            { success: false, message: words, errors: [words] },
            { status },
          ),
        ),
        // A 403 re-reads who is logged in; Shusil's role is unchanged.
        loggedInAs('member', { id: SHUSIL.id, name: 'Shusil' }),
      );
      this.owner.lookup('service:session').me = me('member', {
        id: SHUSIL.id,
        name: 'Shusil',
      });
      this.owner.lookup('service:funds').shown = funds;
      await render(
        <template>
          <GiveMoneyPage @members={{members}} @now={{now}} />
        </template>,
      );
      await fillIn('[data-test-give-shopper]', MARUF.id);
      await fillIn('[data-test-give-amount]', '5000');

      await click('[data-test-save-give]');

      assert.dom('[data-test-give-error]').hasText(words);
      assert.dom('[data-test-give-shopper]').hasValue(MARUF.id);
      assert.dom('[data-test-give-amount]').hasValue('5000');
    });
  }
});
