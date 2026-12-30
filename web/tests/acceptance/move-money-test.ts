import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  currentURL,
  fillIn,
  select,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import {
  loggedInAs,
  newHomeSetup,
  notLoggedIn,
} from 'colivo-web/tests/helpers/accounts';
import {
  billCategoriesApi,
  household,
  startingBills,
} from 'colivo-web/tests/helpers/bill-categories';
import {
  type BillPaymentFields,
  payBillApi,
} from 'colivo-web/tests/helpers/bills';
import {
  cashOf,
  type GiveFields,
  ME_ID,
  decideEntryApi,
  entriesApi,
  entryApi,
  handoverEntry,
  movesApi,
  entriesMonth,
  entry,
  saveGiveApi,
  saveHandoverApi,
  spendableApi,
  spends,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  HOME_FUND_ID,
  MARUF,
  SOFA,
  SOFA_ID,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  keeper,
  newSofa,
  shopper,
  HOME_FUND,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';

module('Acceptance | move money', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: the owner gives money for a plumber, and the member confirms it and reports the real price', async function (assert) {
    // GIVEN Rabbi (owner) holds ৳2,000 of the home fund, and a plumber isn't
    //       in our bills
    // WHEN  on Funds he opens + Move money, chooses Give money, A bill and
    //       + Another bill, types "Plumber", and gives Maruf ৳800 on 12 Dec;
    //       then Maruf logs in, confirms it on Home, presses Pay › on it and
    //       reports the ৳1,000 the plumber charged, with a receipt
    // THEN  one give is sent, for "Plumber"; the popup closes, and Funds says
    //       it waits for Maruf and lists it; Pay › opens Add expense on
    //       + Another bill, "Plumber", paid from the money given; one bill
    //       paid is sent, ৳1,000 from that money and his pocket, and
    //       Expenses lists it, Waiting
    const rabbi = holder({ id: ME_ID, name: owner.name }, '2000.00', 'owner');
    const given: GiveFields[] = [];
    const paid: BillPaymentFields[] = [];
    // The ৳800, as it waits for Maruf.
    const giveOf = (fields: GiveFields) =>
      entry({
        id: fields.id,
        kind: 'give',
        occurred_on: fields.occurred_on,
        amount: '800.00',
        pocket_part: '0.00',
        shared_part: '800.00',
        shared_from: 'held',
        fund: HOME_FUND,
        member: keeper(MARUF),
        holder: { id: ME_ID, name: owner.name },
        note: 'Plumber',
        bill_name: 'Plumber',
        receipt_id: null,
        created_by: owner.name,
        created_by_role: 'owner',
        money_back: null,
        waiting_for: keeper(MARUF),
      });
    worker.use(
      loggedInAs('owner'),
      spendableApi([spends(owner), spends(MARUF)]),
      ...billCategoriesApi(startingBills),
      ...fundsApi([groceryFund(), homeFund({ holders: [rabbi] })]),
      movesApi(),
      ...uploadsApi(),
      saveGiveApi((fields) => {
        const give = giveOf(fields);
        const locked = {
          ...rabbi,
          locked: '800.00',
          can_spend: '1200.00',
          handing_to: [keeper(MARUF)],
        };
        return {
          ...give,
          can_withdraw: true,
          funds: [homeFund({ holders: [locked], waiting: [give] })],
        };
      }, given),
      http.post('*/api/v1/auth/log-out', () => {
        worker.use(notLoggedIn);
        return HttpResponse.json({ success: true, message: 'Logged out' });
      }),
    );

    await visit('/funds');
    await click('[data-test-move-money]');
    await click('[data-test-move="give"]');
    await click('[data-test-give-for="bill"]');
    await select('[data-test-give-bill]', 'another');
    await fillIn('[data-test-field="bill_name"] input', 'Plumber');
    await select('[data-test-give-to]', MARUF.id);
    await fillIn('[data-test-give-amount]', '800');
    await fillIn('[data-test-give-date]', '2026-12-12');
    await click('[data-test-save-give]');

    const [give] = given;
    assert.deepEqual(given, [
      {
        id: give!.id,
        fund_id: HOME_FUND_ID,
        member_id: MARUF.id,
        occurred_on: '2026-12-12',
        amount: '800',
        note: 'Plumber',
      },
    ]);
    assert.dom('[data-test-move-money-dialog]').doesNotExist();
    assert
      .dom('[data-test-saved]')
      .hasText('৳800 is waiting for Maruf to confirm.');
    assert
      .dom(`[data-test-entry="${give!.id}"]`)
      .includesText('Given for Plumber')
      .includesText('Home fund')
      .includesText('৳800')
      .includesText('Waiting for Maruf');

    // Maruf logs in on this computer.
    const withMaruf = [
      groceryFund(),
      homeFund({
        with_shoppers: [shopper(MARUF, '800.00', { given_for: 'Plumber' })],
      }),
    ];
    const canSpend = [spends(MARUF, cashOf(HOME_FUND, { given: '800.00' }))];
    await click('[data-test-log-out]');
    worker.use(
      loggedInAs('member', { id: MARUF.id, name: MARUF.name }),
      waitingEntriesApi([{ ...giveOf(give!), can_confirm: true }]),
      decideEntryApi({
        ...giveOf(give!),
        status: 'confirmed',
        waiting_for: null,
        funds: withMaruf,
      }),
    );
    await visit('/');
    assert
      .dom(`[data-test-waiting-entry="${give!.id}"]`)
      .includesText('Rabbi Hasan gave you ৳800 · Plumber');
    await click(`[data-test-confirm-entry="${give!.id}"]`);
    assert.dom('[data-test-given-for]').hasText('Plumber · ৳800');

    worker.use(
      ...fundsApi(withMaruf),
      spendableApi(canSpend),
      payBillApi((fields) => {
        const payment = entry({
          id: fields.id,
          kind: 'bill',
          amount: '1000.00',
          pocket_part: '200.00',
          shared_part: '800.00',
          shared_from: 'given',
          fund: HOME_FUND,
          member: keeper(MARUF),
          bill_category: {
            id: household.id,
            name: household.name,
            bill_class: 'other',
            starting: 'household',
          },
          bill_name: 'Plumber',
          note: 'Plumber',
        });
        worker.use(entriesApi(entriesMonth({ entries: [payment] })));
        return payment;
      }, paid),
    );
    await click('[data-test-pay-given]');
    assert.dom('[data-test-expense-bill]').hasValue('another');
    assert.dom('[data-test-expense-bill-name]').hasValue('Plumber');
    assert
      .dom('[data-test-expense-paid-from]')
      .hasValue(`${HOME_FUND_ID}-given`);
    await fillIn('[data-test-expense-amount]', '1000');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(
      paid.map(
        ({
          bill_category_id,
          note,
          amount,
          paid_from,
          fund_id,
          with_pocket,
        }) => ({
          bill_category_id,
          note,
          amount,
          paid_from,
          fund_id,
          with_pocket,
        }),
      ),
      [
        {
          bill_category_id: household.id,
          note: 'Plumber',
          amount: '1000',
          paid_from: 'given',
          fund_id: HOME_FUND_ID,
          with_pocket: true,
        },
      ],
    );
    assert.strictEqual(currentURL(), '/expenses');
    assert
      .dom(`[data-test-entry="${paid[0]!.id}"]`)
      .includesText('Plumber')
      .includesText('৳1,000')
      .includesText('Waiting');
  });

  test('the owner moves cash into a new fund, and Funds names both funds', async function (assert) {
    // GIVEN Rabbi (owner) holds ৳5,000 of the home fund
    // WHEN  on Funds he hands ৳1,000 of it over to + New fund "New sofa",
    //       keeping it, then opens the move
    // THEN  Funds says "৳1,000 moved from the home fund to New sofa."; the
    //       row has both funds; the move's page names them too, and says he
    //       keeps it
    const rabbi = { id: ME_ID, name: owner.name };
    const holds = (cash: string) => ({
      total: cash,
      holders: [holder(rabbi, cash, 'owner')],
    });
    const id = '01a1fd00-0000-7000-8000-0000000e2201';
    const moved = handoverEntry({
      id,
      occurred_on: '2026-12-12',
      member: rabbi,
      holder: rabbi,
      created_by: rabbi.name,
      status: 'confirmed',
      waiting_for: null,
      to_fund: SOFA,
    });
    worker.use(
      loggedInAs('owner'),
      movesApi(),
      ...fundsApi([groceryFund(), homeFund(holds('5000.00'))]),
      saveHandoverApi(() => ({
        ...moved,
        funds: [homeFund(holds('4000.00')), newSofa(holds('1000.00'))],
      })),
      entryApi(moved),
    );

    await visit('/funds?move=hand');
    await click('[data-test-hand-where="new"]');
    await fillIn('[data-test-new-fund-name]', 'New sofa');
    await select('[data-test-hand-to]', ME_ID);
    await fillIn('[data-test-hand-amount]', '1000');
    await click('[data-test-save-hand]');

    assert
      .dom('[data-test-saved]')
      .hasText('৳1,000 moved from the home fund to New sofa.');
    assert.dom(`[data-test-fund-card="${SOFA_ID}"]`).includesText('৳1,000');
    assert
      .dom(`[data-test-entry="${id}"]`)
      .includesText('Home fund → New sofa');

    await click(`[data-test-entry="${id}"] [data-test-entry-link]`);
    assert
      .dom('[data-test-entry-facts]')
      .hasText('12 Dec 2026 · from the home fund to New sofa · Rabbi keeps it');
  });
});
