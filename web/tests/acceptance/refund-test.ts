import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  fillIn,
  select,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  loggedInAs,
  newHomeSetup,
  notLoggedIn,
} from 'colivo-web/tests/helpers/accounts';
import {
  type RefundFields,
  ME_ID,
  REFUND_ID,
  decideEntryApi,
  movesApi,
  refundEntry,
  spendableApi,
  spends,
  saveRefundApi,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  GROCERY_FUND_ID,
  HIJAM,
  MARUF,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  GROCERY_FUND,
  HOME_FUND_ID,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';

module('Acceptance | refund', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('a manager refunds a member from the grocery fund', async function (assert) {
    // GIVEN Hijam (manager) holds ৳3,000 of the grocery fund and ৳5,000 of
    //       the home fund
    // WHEN  on Funds he opens Move money → Refund a member, chooses the
    //       grocery fund, Maruf and ৳1,000, adds a receipt and saves
    // THEN  one refund of the grocery fund is sent; Funds lists it as
    //       "Refund", "Grocery fund", "Waiting for Maruf"
    const hijam = { id: ME_ID, name: HIJAM.name };
    const sent: RefundFields[] = [];
    worker.use(
      loggedInAs('manager', hijam),
      spendableApi([spends(hijam), spends(MARUF)]),
      movesApi(),
      ...fundsApi([
        groceryFund({ holders: [holder(hijam, '3000.00', 'manager')] }),
        homeFund({ holders: [holder(hijam, '5000.00', 'manager')] }),
      ]),
      ...uploadsApi(),
      saveRefundApi(
        (fields) =>
          refundEntry({
            occurred_on: fields.occurred_on,
            amount: '1000.00',
            fund: GROCERY_FUND,
            member: MARUF,
            holder: hijam,
            waiting_for: MARUF,
          }),
        sent,
      ),
    );

    await visit('/funds');
    await click('[data-test-move-money]');
    await click('[data-test-move="refund"]');
    assert
      .dom(`[data-test-fund-choice="${GROCERY_FUND_ID}"]`)
      .hasText('Grocery fund · you hold ৳3,000');
    await click(`[data-test-fund-choice="${GROCERY_FUND_ID}"]`);
    await select('[data-test-refund-to]', MARUF.id);
    await fillIn('[data-test-refund-date]', '2026-12-12');
    await fillIn('[data-test-refund-amount]', '1000');
    await triggerEvent('[data-test-refund-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-refund]');

    assert.deepEqual(
      sent.map(({ fund_id, member_id, amount }) => [
        fund_id,
        member_id,
        amount,
      ]),
      [[GROCERY_FUND_ID, MARUF.id, '1000']],
    );
    assert
      .dom(`[data-test-entry="${REFUND_ID}"]`)
      .includesText('Refund')
      .includesText('Grocery fund')
      .includesText('Waiting for Maruf');
  });

  test('the owner refunds a member who confirms it on Home', async function (assert) {
    // GIVEN Rabbi (owner) holds ৳5,000 of the home fund
    // WHEN  on Funds he opens Move money, chooses Refund a member, Hijam
    //       and ৳2,000, adds a receipt and saves; he logs out, Hijam (a
    //       manager) logs in and confirms it from Home's Needs you
    // THEN  one refund is sent; Funds lists it as "Refund", ৳2,000,
    //       "Waiting for Hijam", and he has ৳3,000 left to refund; Needs
    //       you reads "Did you get ৳2,000 back? · Refund from Rabbi", and
    //       it leaves the list
    const rabbi = holder({ id: ME_ID, name: owner.name }, '5000.00', 'owner');
    const sent: RefundFields[] = [];
    worker.use(
      loggedInAs('owner'),
      spendableApi([spends(owner), spends(HIJAM), spends(MARUF)]),
      movesApi(),
      ...fundsApi([groceryFund(), homeFund({ holders: [rabbi] })]),
      ...uploadsApi(),
      saveRefundApi(
        (fields) => ({
          ...refundEntry({ occurred_on: fields.occurred_on }),
          can_withdraw: true,
          funds: [
            homeFund({
              holders: [{ ...rabbi, locked: '2000.00', can_spend: '3000.00' }],
            }),
          ],
        }),
        sent,
      ),
      http.post('*/api/v1/auth/log-out', () => {
        worker.use(notLoggedIn);
        return HttpResponse.json({ success: true, message: 'Logged out' });
      }),
    );

    await visit('/funds');
    await click('[data-test-move-money]');
    await click('[data-test-move="refund"]');
    await select('[data-test-refund-to]', HIJAM.id);
    await fillIn('[data-test-refund-date]', '2026-12-12');
    await fillIn('[data-test-refund-amount]', '2000');
    await triggerEvent('[data-test-refund-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-refund]');

    assert.strictEqual(sent.length, 1);
    assert
      .dom(`[data-test-entry="${REFUND_ID}"]`)
      .includesText('Refund')
      .includesText('৳2,000')
      .includesText('Waiting for Hijam');
    await click('[data-test-move-money]');
    await click('[data-test-move="refund"]');
    assert
      .dom(`[data-test-fund-choice="${HOME_FUND_ID}"]`)
      .hasText('Home fund · you hold ৳3,000');

    worker.use(
      waitingEntriesApi([refundEntry({ can_confirm: true })]),
      decideEntryApi(refundEntry({ status: 'confirmed', waiting_for: null })),
    );
    await click('[data-test-log-out]');
    // Hijam logs in on this computer.
    worker.use(loggedInAs('manager', { id: HIJAM.id, name: HIJAM.name }));
    await visit('/');
    assert
      .dom(`[data-test-waiting-entry="${REFUND_ID}"]`)
      .includesText('Did you get ৳2,000 back? · Refund from Rabbi');
    await click(`[data-test-confirm-entry="${REFUND_ID}"]`);

    assert
      .dom(`[data-test-waiting-entry="${REFUND_ID}"]`)
      .doesNotExist('confirmed');
  });
});
