import { module, test } from 'qunit';
import {
  click,
  fillIn,
  select,
  triggerEvent,
  visit,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  type FundInFields,
  type HandoverFields,
  ME_ID,
  fundInEntry,
  handoverEntry,
  movesApi,
  movesMonth,
  saveFundInApi,
  saveHandoverApi,
  spendableApi,
  spends,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  HOME_FUND,
  HOME_FUND_ID,
  SOFA,
  SOFA_ID,
  closeFundApi,
  fundTotals,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  newSofa,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';

module('Acceptance | new fund', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('the owner makes a fund while putting money in, moves its cash and closes it', async function (assert) {
    // GIVEN Rabbi (owner) opened Funds: a grocery fund and a home fund, both
    //       empty
    // WHEN  he puts ৳3,000 of his cash in + New fund called New sofa; hands
    //       it over to the home fund, keeping it; then closes New sofa in
    //       Home settings, and opens Funds
    // THEN  New sofa gets a card with ৳3,000, then ৳0 and "Moved out ৳3,000",
    //       and the home fund ৳3,000 and "Moved in ৳3,000"; once closed its
    //       card and tab are gone; the funds were read once
    const rabbi = { id: ME_ID, name: owner.name };
    const holds = (cash: string) => ({
      total: cash,
      holders: [holder(rabbi, cash, 'owner')],
    });
    const confirmed = {
      member: rabbi,
      holder: rabbi,
      created_by: rabbi.name,
      status: 'confirmed',
      waiting_for: null,
    } as const;
    const put: FundInFields[] = [];
    const handed: HandoverFields[] = [];
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      spendableApi([spends(rabbi)]),
      movesApi(
        movesMonth({
          totals: [fundTotals(groceryFund().id), fundTotals(HOME_FUND_ID)],
        }),
      ),
      ...fundsApi([groceryFund(holds('0.00')), homeFund(holds('0.00'))]),
      ...uploadsApi(),
      saveFundInApi(
        ({ id, occurred_on }) => ({
          ...fundInEntry({
            ...confirmed,
            id,
            occurred_on,
            amount: '3000.00',
            fund: SOFA,
          }),
          funds: [newSofa(holds('3000.00'))],
          totals: [fundTotals(SOFA_ID, { put_in: '3000.00' })],
        }),
        put,
      ),
      saveHandoverApi(
        ({ id, occurred_on }) => ({
          ...handoverEntry({
            ...confirmed,
            id,
            occurred_on,
            amount: '3000.00',
            fund: SOFA,
            to_fund: HOME_FUND,
          }),
          funds: [newSofa(holds('0.00')), homeFund(holds('3000.00'))],
          totals: [
            fundTotals(SOFA_ID, { put_in: '3000.00', moved: '-3000.00' }),
            fundTotals(HOME_FUND_ID, { moved: '3000.00' }),
          ],
        }),
        handed,
      ),
      closeFundApi(newSofa(holds('0.00'))),
    );
    const total = (id: string) =>
      `[data-test-fund-card="${id}"] [data-test-fund-total]`;

    await visit('/funds');
    await click('[data-test-move-money]');
    await click('[data-test-put-in-fund="new"]');
    await fillIn('[data-test-new-fund-name]', 'New sofa');
    await select('[data-test-who-got-it]', ME_ID);
    await fillIn('[data-test-payment-amount]', '3000');
    await fillIn('[data-test-payment-date]', '2026-12-12');
    await select('[data-test-payment-method]', 'cash');
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-payment]');
    assert.deepEqual(
      put.map(({ new_fund }) => new_fund),
      [{ name: 'New sofa' }],
    );
    assert.dom(total(SOFA_ID)).hasText('৳3,000');

    await click('[data-test-move-money]');
    await click('[data-test-move="hand"]');
    await click(`[data-test-fund-choice="${SOFA_ID}"]`);
    await click(`[data-test-hand-where="${HOME_FUND_ID}"]`);
    await select('[data-test-hand-to]', ME_ID);
    await fillIn('[data-test-hand-amount]', '3000');
    await fillIn('[data-test-hand-date]', '2026-12-12');
    await click('[data-test-save-hand]');
    assert.deepEqual(
      handed.map(({ fund_id, to_fund_id }) => [fund_id, to_fund_id]),
      [[SOFA_ID, HOME_FUND_ID]],
    );
    assert.dom(total(SOFA_ID)).hasText('৳0');
    assert.dom(total(HOME_FUND_ID)).hasText('৳3,000');
    assert
      .dom(`[data-test-fund-card="${SOFA_ID}"] [data-test-fund-moved]`)
      .includesText('Moved out ৳3,000');
    assert
      .dom(`[data-test-fund-card="${HOME_FUND_ID}"] [data-test-fund-moved]`)
      .includesText('Moved in ৳3,000');

    await visit('/settings/funds');
    await click(`[data-test-fund="${SOFA_ID}"] [data-test-close-fund]`);
    await click('[data-test-confirm]');
    assert.dom(`[data-test-fund="${SOFA_ID}"]`).doesNotExist();
    await visit('/funds');

    assert.dom('[data-test-fund-card]').exists({ count: 2 });
    assert
      .dom(`[data-test-filter-fund] option[value="${SOFA_ID}"]`)
      .doesNotExist();
    const reads = (await log.sent()).filter((each) => each === 'GET funds');
    assert.strictEqual(reads.length, 1);
  });
});
