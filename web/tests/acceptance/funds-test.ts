import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, triggerEvent, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  loggedInAs,
  newHomeSetup,
  notLoggedIn,
} from 'colivo-web/tests/helpers/accounts';
import {
  type FundInFields,
  type GroceryFields,
  entriesApi,
  entry,
  saveFundInApi,
  saveGroceriesApi,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  membersApi,
  owner,
  publicMembersApi,
} from 'colivo-web/tests/helpers/members';
import {
  GROCERY_FUND_ID,
  MARUF,
  PEOPLE,
  SHUSIL,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  keeper,
} from 'colivo-web/tests/helpers/funds';

module('Acceptance | funds', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: the owner adds a fund keeper on Settings → Funds', async function (assert) {
    // GIVEN the owner is logged in; nobody keeps either fund
    // WHEN  on Home settings → Grocery fund he presses "+ Maruf" under the
    //       grocery fund's keepers and saves
    // THEN  one save is sent, for the grocery fund, with Maruf; his chip
    //       reads "✓ Maruf"; the funds are not read again
    const log = requestLog();
    const sent: Record<string, string[]> = {};
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...membersApi(PEOPLE),
      ...fundsApi(undefined, sent),
    );
    await visit('/settings/funds');
    log.clear();

    await click(`[data-test-fund="grocery"] [data-test-keeper="${MARUF.id}"]`);
    await click('[data-test-save-keepers]');

    assert.deepEqual(sent, { [GROCERY_FUND_ID]: [MARUF.id] });
    assert
      .dom(`[data-test-fund="grocery"] [data-test-keeper="${MARUF.id}"]`)
      .hasText('✓ Maruf');
    assert.deepEqual(await log.sent(), [
      `PUT funds/${GROCERY_FUND_ID}/keepers`,
    ]);
  });

  test('acceptance: a member puts money in, the keeper confirms it and spends from the fund', async function (assert) {
    // GIVEN Shusil keeps the grocery fund and holds nothing; Maruf (a
    //       member) is logged in
    // WHEN  on Expenses → Grocery fund Maruf puts in ৳2,000, naming Shusil
    //       as the one who got it, with a receipt; he logs out, Shusil logs
    //       in, confirms it from Home's Needs you, and from "I spent from the
    //       fund" adds ৳450 of groceries paid from the grocery fund
    // THEN  the money put in names Shusil; Needs you lists "Maruf put ৳2,000
    //       in the grocery fund"; once confirmed Shusil's card reads "you
    //       hold ৳2,000"; the groceries are sent paid from the grocery fund
    const putIn: FundInFields[] = [];
    const bought: GroceryFields[] = [];
    let shusilHolds = '0.00';
    const fundsNow = () => [
      groceryFund({
        keepers: [keeper(SHUSIL)],
        holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, shusilHolds)],
        total: shusilHolds,
      }),
      homeFund(),
    ];
    worker.use(
      loggedInAs('member'),
      ...uploadsApi(),
      entriesApi(),
      publicMembersApi([owner, MARUF, SHUSIL]),
      http.get('*/api/v1/funds', () =>
        HttpResponse.json({
          success: true,
          message: 'Funds',
          data: fundsNow(),
        }),
      ),
      saveFundInApi(
        (fields) =>
          entry({
            id: fields.id,
            kind: 'fund_in',
            amount: '2000.00',
            pocket_part: '2000.00',
            fund: 'grocery',
            holder: keeper(SHUSIL),
            note: null,
            can_withdraw: true,
          }),
        putIn,
      ),
      http.post('*/api/v1/auth/log-out', () => {
        worker.use(notLoggedIn);
        return HttpResponse.json({ success: true, message: 'Logged out' });
      }),
    );
    await visit('/expenses/funds');
    await click('[data-test-put-money-in]');
    await click(`[data-test-who-got-it="${SHUSIL.id}"]`);
    await fillIn('[data-test-fund-in-amount]', '2000');
    await triggerEvent('[data-test-fund-in-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-fund-in]');

    assert.deepEqual(
      putIn.map(({ fund_id, holder_id, amount }) => [
        fund_id,
        holder_id,
        amount,
      ]),
      [[GROCERY_FUND_ID, SHUSIL.id, '2000']],
    );

    const waiting = entry({
      id: putIn[0]!.id,
      kind: 'fund_in',
      amount: '2000.00',
      pocket_part: '2000.00',
      fund: 'grocery',
      holder: keeper(SHUSIL),
      note: null,
      can_confirm: true,
    });
    worker.use(
      waitingEntriesApi([waiting]),
      http.post('*/api/v1/entries/:id/confirm', () => {
        shusilHolds = '2000.00';
        return HttpResponse.json({
          success: true,
          message: 'Entry confirmed',
          data: { ...waiting, status: 'confirmed', can_confirm: false },
        });
      }),
      saveGroceriesApi((fields) => entry({ id: fields.id }), bought),
    );
    await click('[data-test-log-out]');
    // Shusil logs in on this computer.
    worker.use(loggedInAs('member', { id: SHUSIL.id, name: 'Shusil' }));
    await visit('/');
    assert
      .dom(`[data-test-waiting-entry="${waiting.id}"]`)
      .includesText('Maruf put ৳2,000 in the grocery fund');

    await click(`[data-test-confirm-entry="${waiting.id}"]`);
    assert.dom('[data-test-you-hold]').includesText('৳2,000');

    await click('[data-test-spent-from-fund]');
    await fillIn('[data-test-groceries-paid-from]', 'grocery_fund');
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    assert.deepEqual(
      bought.map(({ paid_from, with_pocket }) => [paid_from, with_pocket]),
      [['grocery_fund', false]],
    );
  });

  const homes = [
    // [who opens Home, the funds and waiting entries read]
    [
      'Shusil, who keeps the grocery fund',
      SHUSIL,
      ['GET entries/waiting', 'GET funds'],
    ],
    ['Maruf, who keeps no fund', MARUF, ['GET funds']],
  ] as const;
  for (const [who, person, reads] of homes) {
    test(`a member's Home reads the funds, and what waits for them only if they hold one (${who})`, async function (assert) {
      // GIVEN Shusil keeps the grocery fund; Maruf keeps none
      // WHEN  ${who} opens Home
      // THEN  the funds are read once; the entries waiting are read once
      //       for a holder, and not at all for anyone else
      const log = requestLog();
      worker.use(
        log.handler,
        loggedInAs('member', { id: person.id, name: person.name }),
        publicMembersApi(PEOPLE),
        ...fundsApi([
          groceryFund({
            keepers: [keeper(SHUSIL)],
            holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL)],
          }),
          homeFund(),
        ]),
      );

      await visit('/');

      const sent = await log.sent();
      assert.deepEqual(
        sent
          .filter((each) => /^GET (funds|entries\/waiting)/.test(each))
          .sort(),
        [...reads],
      );
    });
  }
});
