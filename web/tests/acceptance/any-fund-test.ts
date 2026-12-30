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
  startingBills,
} from 'colivo-web/tests/helpers/bill-categories';
import {
  type BillPaymentFields,
  payBillApi,
} from 'colivo-web/tests/helpers/bills';
import {
  type Entry,
  type GiveFields,
  ME_ID,
  cashOf,
  decideEntryApi,
  entriesApi,
  entry,
  giveEntry,
  movesApi,
  saveGiveApi,
  spendableApi,
  spends,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  GROCERY_FUND,
  HOME_FUND,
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
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';

module('Acceptance | any fund', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('a holder gives money from a new fund, and the member pays with it', async function (assert) {
    // GIVEN Rabbi (owner) holds ৳1,000 of the home fund and ৳2,000 of the
    //       home's own fund, New sofa
    // WHEN  on Funds he gives Maruf ৳600 of New sofa for something else,
    //       "Curtains"; then Maruf logs in, confirms it on Home, presses
    //       Pay › and reports the ৳700 they cost, with a receipt
    // THEN  the give is sent from New sofa; Money given to you says "Curtains
    //       · ৳600", from New sofa; Pay › opens Add expense paid from that
    //       money; the bill paid is sent as money given from New sofa and his
    //       pocket, and Expenses says "New sofa money given + pocket"
    const rabbi = { id: ME_ID, name: owner.name };
    const holds = (cash: string) => ({
      holders: [holder(rabbi, cash, 'owner')],
    });
    const given: GiveFields[] = [];
    const paid: BillPaymentFields[] = [];
    const giveOf = ({ id }: { id: string }, fields: Partial<Entry> = {}) =>
      giveEntry({
        id,
        amount: '600.00',
        shared_part: '600.00',
        fund: SOFA,
        holder: rabbi,
        note: 'Curtains',
        bill_name: 'Curtains',
        created_by: rabbi.name,
        created_by_role: 'owner',
        ...fields,
      });
    worker.use(
      loggedInAs('owner'),
      spendableApi([spends(owner), spends(MARUF)]),
      ...billCategoriesApi(startingBills),
      ...fundsApi([
        groceryFund(),
        homeFund(holds('1000.00')),
        newSofa(holds('2000.00')),
      ]),
      movesApi(),
      ...uploadsApi(),
      saveGiveApi((fields) => giveOf(fields), given),
      http.post('*/api/v1/auth/log-out', () => {
        worker.use(notLoggedIn);
        return HttpResponse.json({ success: true, message: 'Logged out' });
      }),
    );

    await visit('/funds?move=give');
    await click('[data-test-give-for="other"]');
    await fillIn('[data-test-give-words]', 'Curtains');
    await click(`[data-test-fund-choice="${SOFA_ID}"]`);
    await select('[data-test-give-to]', MARUF.id);
    await fillIn('[data-test-give-amount]', '600');
    await click('[data-test-save-give]');

    assert.deepEqual(
      given.map(({ fund_id, note }) => ({ fund_id, note })),
      [{ fund_id: SOFA_ID, note: 'Curtains' }],
    );

    // Maruf logs in on this computer.
    const withMaruf = [
      groceryFund(),
      homeFund(),
      newSofa({
        with_shoppers: [shopper(MARUF, '600.00', { given_for: 'Curtains' })],
      }),
    ];
    const [give] = given;
    await click('[data-test-log-out]');
    worker.use(
      loggedInAs('member', keeper(MARUF)),
      waitingEntriesApi([giveOf(give!, { can_confirm: true })]),
      decideEntryApi({
        ...giveOf(give!, { status: 'confirmed', waiting_for: null }),
        funds: withMaruf,
      }),
    );
    await visit('/');
    await click(`[data-test-confirm-entry="${give!.id}"]`);
    assert.dom('[data-test-given-for]').hasText('Curtains · ৳600');
    assert.dom('[data-test-given-from]').hasText('From New sofa');

    worker.use(
      ...fundsApi(withMaruf),
      spendableApi(
        [spends(MARUF, cashOf(SOFA, { given: '600.00' }))],
        [GROCERY_FUND, HOME_FUND, SOFA],
      ),
      entriesApi(),
      payBillApi(
        ({ id }) =>
          entry({
            id,
            kind: 'bill',
            amount: '700.00',
            pocket_part: '100.00',
            shared_part: '600.00',
            shared_from: 'given',
            fund: SOFA,
            bill_name: 'Curtains',
            note: 'Curtains',
          }),
        paid,
      ),
    );
    await click('[data-test-pay-given]');
    assert
      .dom('[data-test-expense-paid-from] option:checked')
      .hasText('New sofa money given (৳600)');
    await fillIn('[data-test-expense-amount]', '700');
    await fillIn('[data-test-expense-date]', '2026-12-12');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-expense]');

    assert.deepEqual(
      paid.map(({ note, paid_from, fund_id, with_pocket }) => ({
        note,
        paid_from,
        fund_id,
        with_pocket,
      })),
      [
        {
          note: 'Curtains',
          paid_from: 'given',
          fund_id: SOFA_ID,
          with_pocket: true,
        },
      ],
    );
    assert.strictEqual(currentURL(), '/expenses');
    assert
      .dom(`[data-test-entry="${paid[0]!.id}"]`)
      .includesText('New sofa money given + pocket')
      .includesText('৳700');
  });
});
