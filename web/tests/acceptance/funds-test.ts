import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import {
  click,
  currentURL,
  fillIn,
  findAll,
  select,
  triggerEvent,
  visit,
  waitFor,
} from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  loggedInAs,
  newHomeSetup,
  notLoggedIn,
} from 'colivo-web/tests/helpers/accounts';
import {
  cashOf,
  type Entry,
  type FundInFields,
  type GiveFields,
  type GroceryFields,
  type HandoverFields,
  ME_ID,
  entriesApi,
  entriesMonth,
  entry,
  fundInEntry,
  giveEntry,
  movesApi,
  movesMonth,
  saveFundInApi,
  saveGiveApi,
  saveGroceriesApi,
  saveHandoverApi,
  spendableApi,
  whoCanPay,
  spends,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import {
  DEFAULT_TIME_ZONE,
  thisMonth,
  thisMonthLabel,
} from 'colivo-web/utils/months';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  membersApi,
  owner,
  publicMembersApi,
} from 'colivo-web/tests/helpers/members';
import {
  GROCERY_FUND_ID,
  HIJAM,
  type KeepersFields,
  MARUF,
  PEOPLE,
  SHUSIL,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  keeper,
  fundTotals,
  HOME_FUND_ID,
  shopper,
  GROCERY_FUND,
  HOME_FUND,
} from 'colivo-web/tests/helpers/funds';

module('Acceptance | funds', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: the owner adds a fund keeper on Settings → Fund keepers', async function (assert) {
    // GIVEN the owner is logged in; nobody keeps either fund
    // WHEN  on Home settings → Fund keepers he presses "+ Maruf" under the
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

    await click(
      `[data-test-fund="${GROCERY_FUND_ID}"] [data-test-keeper="${MARUF.id}"]`,
    );
    await click('[data-test-save-keepers]');

    assert.deepEqual(sent, { [GROCERY_FUND_ID]: [MARUF.id] });
    assert
      .dom(
        `[data-test-fund="${GROCERY_FUND_ID}"] [data-test-keeper="${MARUF.id}"]`,
      )
      .hasText('✓ Maruf');
    assert.deepEqual(await log.sent(), [
      `PUT funds/${GROCERY_FUND_ID}/keepers`,
    ]);
  });

  test('a manager opening Settings → Fund keepers can choose keepers', async function (assert) {
    // GIVEN Hijam (a manager) is logged in; nobody keeps either fund
    // WHEN  he opens Home settings → Fund keepers
    // THEN  the grocery fund offers "+ Maruf" and "+ Shusil", and there is
    //       a Save
    worker.use(
      loggedInAs('manager', { id: HIJAM.id, name: HIJAM.name }),
      ...membersApi(PEOPLE),
      ...fundsApi(),
    );

    await visit('/settings/funds');

    assert.deepEqual(
      findAll(`[data-test-fund="${GROCERY_FUND_ID}"] [data-test-keeper]`).map(
        (chip) => chip.textContent?.trim(),
      ),
      ['+ Maruf', '+ Shusil'],
    );
    assert.dom('[data-test-save-keepers]').exists();
  });

  test('acceptance: a member puts money in, the keeper confirms it and spends from the fund', async function (assert) {
    // GIVEN Shusil keeps the grocery fund and holds nothing; Maruf (a
    //       member) is logged in
    // WHEN  on Funds Maruf puts ৳2,000 in the grocery fund, naming Shusil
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
      movesApi(),
      http.get('*/api/v1/funds', () =>
        HttpResponse.json({
          success: true,
          message: 'Funds',
          data: fundsNow(),
        }),
      ),
      saveFundInApi(
        (fields) => ({
          ...entry({
            id: fields.id,
            kind: 'fund_in',
            amount: '2000.00',
            pocket_part: '2000.00',
            fund: GROCERY_FUND,
            holder: keeper(SHUSIL),
            note: null,
            can_withdraw: true,
          }),
          funds: fundsNow(),
        }),
        putIn,
      ),
      http.post('*/api/v1/auth/log-out', () => {
        worker.use(notLoggedIn);
        return HttpResponse.json({ success: true, message: 'Logged out' });
      }),
    );
    await visit('/funds');
    await click('[data-test-move-money]');
    await click(`[data-test-put-in-fund="${GROCERY_FUND_ID}"]`);
    await select('[data-test-who-got-it]', SHUSIL.id);
    await fillIn('[data-test-payment-amount]', '2000');
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-payment]');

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
      fund: GROCERY_FUND,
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
          data: {
            ...waiting,
            status: 'confirmed',
            can_confirm: false,
            funds: fundsNow(),
          },
        });
      }),
      saveGroceriesApi((fields) => entry({ id: fields.id }), bought),
    );
    await click('[data-test-log-out]');
    // Shusil logs in on this computer.
    worker.use(
      loggedInAs('member', { id: SHUSIL.id, name: 'Shusil' }),
      spendableApi([spends(SHUSIL, cashOf(GROCERY_FUND, { held: '2000.00' }))]),
    );
    await visit('/');
    assert
      .dom(`[data-test-waiting-entry="${waiting.id}"]`)
      .includesText('Maruf put ৳2,000 in the grocery fund');

    await click(`[data-test-confirm-entry="${waiting.id}"]`);
    assert.dom('[data-test-you-hold]').includesText('৳2,000');

    await click('[data-test-spent-from-fund]');
    assert
      .dom('[data-test-groceries-paid-from] option:checked')
      .hasText('Grocery fund (৳2,000)');
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Potatoes, onions, eggs');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    assert.deepEqual(
      bought.map(({ paid_from, with_pocket }) => [paid_from, with_pocket]),
      [['held', true]],
    );
  });

  test('acceptance: a keeper gives grocery money and the shopper hands the leftover back', async function (assert) {
    // GIVEN Shusil keeps the grocery fund and holds ৳2,000; she is logged in
    // WHEN  from Home's "Give for groceries" she gives Maruf ৳500; she logs
    //       out, Maruf logs in and, having confirmed it and spent ৳420, hands
    //       the ৳80 left back to Shusil from Home's "Money given to you"; he logs out,
    //       Shusil logs in and confirms it from Needs you
    // THEN  the give sent names Maruf and ৳500 from the grocery fund; the
    //       hand-back sent names Shusil, ৳80 of money given; Needs you lists
    //       "Maruf hands back ৳80 of grocery money"; once confirmed,
    //       Shusil's card reads "you hold ৳1,580"
    const given: GiveFields[] = [];
    const handed: HandoverFields[] = [];
    let shusilHolds = '2000.00';
    let marufHas = shopper(MARUF);
    const fundsNow = () => [
      groceryFund({
        keepers: [keeper(SHUSIL)],
        holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, shusilHolds)],
        // Only while he has some of it.
        with_shoppers: shusilHolds === '1500.00' ? [marufHas] : [],
      }),
      homeFund(),
    ];
    const logOut = http.post('*/api/v1/auth/log-out', () => {
      worker.use(notLoggedIn);
      return HttpResponse.json({ success: true, message: 'Logged out' });
    });
    worker.use(
      loggedInAs('member', { id: SHUSIL.id, name: 'Shusil' }),
      movesApi(),
      spendableApi(PEOPLE.map((each) => spends(each))),
      http.get('*/api/v1/funds', () =>
        HttpResponse.json({
          success: true,
          message: 'Funds',
          data: fundsNow(),
        }),
      ),
      saveGiveApi(
        (fields) => ({
          ...entry({
            id: fields.id,
            kind: 'give',
            amount: '500.00',
            pocket_part: '0.00',
            shared_part: '500.00',
            shared_from: 'held',
            fund: GROCERY_FUND,
            holder: keeper(SHUSIL),
            note: null,
            receipt_id: null,
            waiting_for: keeper(MARUF),
            can_withdraw: true,
          }),
          funds: fundsNow(),
        }),
        given,
      ),
      logOut,
    );
    await visit('/');
    await click('[data-test-give-for-groceries]');
    await select('[data-test-give-to]', MARUF.id);
    await fillIn('[data-test-give-amount]', '500');
    await click('[data-test-save-give]');

    assert.deepEqual(
      given.map(({ fund_id, member_id, amount }) => [
        fund_id,
        member_id,
        amount,
      ]),
      [[GROCERY_FUND_ID, MARUF.id, '500']],
    );

    // Maruf confirmed it and spent ৳420.
    shusilHolds = '1500.00';
    marufHas = shopper(MARUF, '80.00', { not_spent: false });
    worker.use(
      saveHandoverApi((fields) => {
        marufHas = { ...marufHas, handing_back: '80.00', can_spend: '0.00' };
        return {
          ...entry({
            id: fields.id,
            kind: 'handover',
            amount: '80.00',
            pocket_part: '0.00',
            shared_part: '80.00',
            shared_from: 'given',
            fund: GROCERY_FUND,
            holder: keeper(SHUSIL),
            note: null,
            receipt_id: null,
            can_withdraw: true,
          }),
          funds: fundsNow(),
        };
      }, handed),
    );
    await click('[data-test-log-out]');
    // Maruf logs in on this computer.
    worker.use(loggedInAs('member', { id: MARUF.id, name: 'Maruf' }));
    await visit('/');
    await click('[data-test-hand-back]');
    await select('[data-test-hand-to]', SHUSIL.id);
    await fillIn('[data-test-hand-amount]', '80');
    await click('[data-test-save-hand]');

    assert.deepEqual(
      handed.map(({ fund_id, holder_id, from, amount }) => [
        fund_id,
        holder_id,
        from,
        amount,
      ]),
      [[GROCERY_FUND_ID, SHUSIL.id, 'given', '80']],
    );

    const waiting = entry({
      id: handed[0]!.id,
      kind: 'handover',
      amount: '80.00',
      pocket_part: '0.00',
      shared_part: '80.00',
      shared_from: 'given',
      fund: GROCERY_FUND,
      holder: keeper(SHUSIL),
      note: null,
      receipt_id: null,
      can_confirm: true,
    });
    worker.use(
      waitingEntriesApi([waiting]),
      http.post('*/api/v1/entries/:id/confirm', () => {
        shusilHolds = '1580.00';
        return HttpResponse.json({
          success: true,
          message: 'Entry confirmed',
          data: {
            ...waiting,
            status: 'confirmed',
            can_confirm: false,
            funds: fundsNow(),
          },
        });
      }),
    );
    await click('[data-test-log-out]');
    worker.use(loggedInAs('member', { id: SHUSIL.id, name: 'Shusil' }));
    await visit('/');
    assert
      .dom(`[data-test-waiting-entry="${waiting.id}"]`)
      .includesText('Maruf hands back ৳80 of grocery money');

    await click(`[data-test-confirm-entry="${waiting.id}"]`);

    assert.dom('[data-test-you-hold]').includesText('৳1,580');
  });

  test('acceptance: Maruf confirms money given to him on Home, then spends it', async function (assert) {
    // GIVEN Shusil keeps the grocery fund and gave Maruf ৳500 of it, waiting
    //       for him; Maruf (a member) is logged in
    // WHEN  he presses Confirm on Home's Needs you, then Spend ›, and
    //       records ৳450 of groceries paid from the money given
    // THEN  Needs you says "Shusil gave you ৳500 for groceries"; once
    //       confirmed, Money given to you shows ৳500; the groceries are sent
    //       paid from the money given
    const bought: GroceryFields[] = [];
    let confirmed = false;
    const give = entry({
      kind: 'give',
      amount: '500.00',
      pocket_part: '0.00',
      shared_part: '500.00',
      shared_from: 'held',
      fund: GROCERY_FUND,
      holder: keeper(SHUSIL),
      note: null,
      receipt_id: null,
      created_by: 'Shusil',
      waiting_for: MARUF,
      can_confirm: true,
    });
    const fundsNow = () => [
      groceryFund({
        keepers: [keeper(SHUSIL)],
        holders: [holder(SHUSIL, confirmed ? '1500.00' : '2000.00')],
        with_shoppers: confirmed ? [shopper(MARUF)] : [],
        waiting: confirmed ? [] : [give],
      }),
      homeFund(),
    ];
    const spendable = () =>
      confirmed
        ? [spends(MARUF, cashOf(GROCERY_FUND, { given: '500.00' }))]
        : [];
    worker.use(
      loggedInAs('member', { id: MARUF.id, name: MARUF.name }),
      ...uploadsApi(),
      publicMembersApi(PEOPLE),
      waitingEntriesApi([give]),
      http.get('*/api/v1/funds', () =>
        HttpResponse.json({
          success: true,
          message: 'Funds',
          data: fundsNow(),
        }),
      ),
      http.get('*/api/v1/entries/spendable', () =>
        HttpResponse.json({
          success: true,
          message: 'Entries',
          data: whoCanPay(spendable()),
        }),
      ),
      http.post('*/api/v1/entries/:id/confirm', () => {
        confirmed = true;
        return HttpResponse.json({
          success: true,
          message: 'Entry confirmed',
          data: {
            ...give,
            status: 'confirmed',
            waiting_for: null,
            can_confirm: false,
            funds: fundsNow(),
          },
        });
      }),
      saveGroceriesApi((fields) => entry({ id: fields.id }), bought),
    );
    await visit('/');
    assert
      .dom(`[data-test-waiting-entry="${give.id}"]`)
      .includesText('Shusil gave you ৳500 for groceries');
    assert.dom('[data-test-money-given]').doesNotExist();

    await click(`[data-test-confirm-entry="${give.id}"]`);
    assert.dom('[data-test-given-for]').hasText('For groceries · ৳500');
    await click('[data-test-spend-given]');
    await fillIn('[data-test-groceries-paid-from]', `${GROCERY_FUND_ID}-given`);
    await fillIn('[data-test-groceries-amount]', '450');
    await fillIn('[data-test-groceries-items]', 'Rice, dal');
    await triggerEvent('[data-test-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-groceries]');

    assert.deepEqual(
      bought.map(({ paid_from, with_pocket }) => [paid_from, with_pocket]),
      [['given', true]],
    );
  });

  test('acceptance: a keeper hands cash to the owner, who confirms, then removes the keeper', async function (assert) {
    // GIVEN Shusil keeps the grocery fund, holds ৳1,000 and is logged in
    // WHEN  on Funds Shusil opens Move money, chooses Hand over cash and
    //       hands ৳1,000 to Rabbi, then logs out; the owner logs in,
    //       confirms it from Needs you, and on Settings → Fund keepers takes
    //       Shusil's keeping away and saves
    // THEN  the handover sent names the grocery fund, Rabbi, the cash held
    //       and ৳1,000; Needs you lists "Shusil hands over ৳1,000 of the
    //       grocery fund"; the keepers saved for the grocery fund are none
    const handed: HandoverFields[] = [];
    const kept: Record<string, string[]> = {};
    let shusilHolds = holder(SHUSIL, '1000.00');
    let rabbiHolds = holder(owner, '0.00', 'owner');
    const fundsNow = () => [
      groceryFund({
        keepers: [keeper(SHUSIL)],
        holders: [rabbiHolds, shusilHolds],
      }),
      homeFund(),
    ];
    const logOut = http.post('*/api/v1/auth/log-out', () => {
      worker.use(notLoggedIn);
      return HttpResponse.json({ success: true, message: 'Logged out' });
    });
    worker.use(
      loggedInAs('member', { id: SHUSIL.id, name: 'Shusil' }),
      movesApi(),
      spendableApi(PEOPLE.map((each) => spends(each))),
      http.get('*/api/v1/funds', () =>
        HttpResponse.json({
          success: true,
          message: 'Funds',
          data: fundsNow(),
        }),
      ),
      ...fundsApi(undefined, kept),
      saveHandoverApi((fields) => {
        shusilHolds = {
          ...shusilHolds,
          locked: '1000.00',
          can_spend: '0.00',
          handing_to: [keeper(owner)],
        };
        return {
          ...entry({
            id: fields.id,
            kind: 'handover',
            amount: '1000.00',
            pocket_part: '0.00',
            shared_part: '1000.00',
            shared_from: 'held',
            fund: GROCERY_FUND,
            member: keeper(SHUSIL),
            holder: keeper(owner),
            note: null,
            receipt_id: null,
            can_withdraw: true,
          }),
          funds: fundsNow(),
        };
      }, handed),
      logOut,
    );
    await visit('/funds');
    await click('[data-test-move-money]');
    await click('[data-test-move="hand"]');
    await select('[data-test-hand-to]', owner.id);
    await fillIn('[data-test-hand-amount]', '1000');
    await click('[data-test-save-hand]');

    assert.deepEqual(
      handed.map(({ fund_id, to_fund_id, holder_id, from, amount }) => [
        fund_id,
        to_fund_id,
        holder_id,
        from,
        amount,
      ]),
      [[GROCERY_FUND_ID, undefined, owner.id, 'held', '1000']],
    );

    const waiting = entry({
      id: handed[0]!.id,
      kind: 'handover',
      amount: '1000.00',
      pocket_part: '0.00',
      shared_part: '1000.00',
      shared_from: 'held',
      fund: GROCERY_FUND,
      member: keeper(SHUSIL),
      holder: keeper(owner),
      note: null,
      receipt_id: null,
      can_confirm: true,
    });
    worker.use(
      ...membersApi(PEOPLE),
      waitingEntriesApi([waiting]),
      http.post('*/api/v1/entries/:id/confirm', () => {
        shusilHolds = holder(SHUSIL, '0.00');
        rabbiHolds = holder(owner, '1000.00', 'owner');
        return HttpResponse.json({
          success: true,
          message: 'Entry confirmed',
          data: {
            ...waiting,
            status: 'confirmed',
            can_confirm: false,
            funds: fundsNow(),
          },
        });
      }),
    );
    await click('[data-test-log-out]');
    worker.use(loggedInAs('owner'));
    await visit('/');
    assert
      .dom(`[data-test-waiting-entry="${waiting.id}"]`)
      .includesText('Shusil hands over ৳1,000 of the grocery fund');

    await click(`[data-test-confirm-entry="${waiting.id}"]`);
    await visit('/settings/funds');
    await click(
      `[data-test-fund="${GROCERY_FUND_ID}"] [data-test-keeper="${SHUSIL.id}"]`,
    );
    await click('[data-test-save-keepers]');

    assert.deepEqual(kept, { [GROCERY_FUND_ID]: [] });
  });

  test('a home fund keeper sees a handover waiting for them on Needs you', async function (assert) {
    // GIVEN Maruf, a member, keeps the home fund; Rabbi hands them ৳1,000
    //       of it, waiting
    // WHEN  Maruf opens Home
    // THEN  the home fund card shows, and Needs you lists "Rabbi Hasan
    //       hands over ৳1,000 of the home fund"
    worker.use(
      loggedInAs('member', { id: MARUF.id, name: MARUF.name }),
      waitingEntriesApi([
        entry({
          kind: 'handover',
          member: { id: owner.id, name: owner.name },
          holder: { id: MARUF.id, name: MARUF.name },
          amount: '1000.00',
          pocket_part: '0.00',
          shared_part: '1000.00',
          shared_from: 'held',
          fund: HOME_FUND,
          note: null,
          receipt_id: null,
          can_confirm: true,
        }),
      ]),
      publicMembersApi([owner, MARUF, SHUSIL]),
      ...fundsApi([
        groceryFund(),
        homeFund({
          keepers: [keeper(MARUF)],
          holders: [holder(owner, '1000.00', 'owner'), holder(MARUF)],
        }),
      ]),
    );

    await visit('/');

    assert.dom('[data-test-home-fund-card]').exists();
    assert
      .dom('[data-test-waiting-entry]')
      .includesText('Rabbi Hasan hands over ৳1,000 of the home fund');
  });

  test("a member holding the grocery fund chooses whose money is put in from Home's card", async function (assert) {
    // GIVEN Shusil, a member, holds the grocery fund; Rabbi, Maruf and
    //       Shusil are the current members; she is logged in
    // WHEN  on Home she presses + Money put in
    // THEN  Move money opens on the grocery fund; Whose money is it? lists
    //       hers first, then the others A to Z
    worker.use(
      loggedInAs('member', { id: SHUSIL.id, name: SHUSIL.name }),
      waitingEntriesApi([]),
      spendableApi([spends(owner), spends(MARUF), spends(SHUSIL)]),
      ...fundsApi([
        groceryFund({
          keepers: [keeper(SHUSIL)],
          holders: [holder(owner, '0.00', 'owner'), holder(SHUSIL, '140.00')],
        }),
        homeFund(),
      ]),
    );
    await visit('/');
    await click('[data-test-money-put-in]');

    assert
      .dom(`[data-test-put-in-fund="${GROCERY_FUND_ID}"] input`)
      .isChecked();
    assert.deepEqual(
      findAll('[data-test-whose-money] option').map((each) =>
        each.textContent?.trim(),
      ),
      ['Mine', 'Maruf', 'Rabbi Hasan'],
    );
  });

  test("acceptance: a manager makes Maruf a keeper, then puts Shusil's money in to him", async function (assert) {
    // GIVEN Hijam (a manager) is logged in; nobody keeps the grocery fund
    // WHEN  on Home settings → Fund keepers he makes Maruf the grocery fund's
    //       keeper and saves; then on Funds he puts in ৳500 of
    //       Shusil's money, which Maruf got, with a receipt
    // THEN  the keepers sent are Maruf; the money put in is sent as
    //       Shusil's, received by Maruf
    const keepers: Record<string, string[]> = {};
    const putIn: FundInFields[] = [];
    const fundsNow = () => [
      groceryFund({
        keepers: (keepers[GROCERY_FUND_ID] ?? []).length ? [keeper(MARUF)] : [],
        holders: [
          ...((keepers[GROCERY_FUND_ID] ?? []).length
            ? [holder(MARUF, '0.00')]
            : []),
          holder(HIJAM, '0.00', 'manager'),
          holder(owner, '0.00', 'owner'),
        ],
      }),
      homeFund(),
    ];
    worker.use(
      loggedInAs('manager', { id: HIJAM.id, name: HIJAM.name }),
      ...uploadsApi(),
      movesApi(),
      ...membersApi(PEOPLE),
      spendableApi(PEOPLE.map((each) => spends(each))),
      http.get('*/api/v1/funds', () =>
        HttpResponse.json({
          success: true,
          message: 'Funds',
          data: fundsNow(),
        }),
      ),
      // As the real API, the answer is the fund with its new holders.
      http.put('*/api/v1/funds/:id/keepers', async ({ params, request }) => {
        const { membership_ids } = (await request.json()) as KeepersFields;
        keepers[String(params['id'])] = membership_ids;
        return HttpResponse.json({
          success: true,
          message: 'Fund keepers saved',
          data: fundsNow()[0],
        });
      }),
      saveFundInApi(
        (fields) =>
          entry({ id: fields.id, kind: 'fund_in', fund: GROCERY_FUND }),
        putIn,
      ),
    );

    await visit('/settings/funds');
    await click(
      `[data-test-fund="${GROCERY_FUND_ID}"] [data-test-keeper="${MARUF.id}"]`,
    );
    await click('[data-test-save-keepers]');
    await visit('/funds');
    await click('[data-test-move-money]');
    await click(`[data-test-put-in-fund="${GROCERY_FUND_ID}"]`);
    await select('[data-test-whose-money]', SHUSIL.id);
    await select('[data-test-who-got-it]', MARUF.id);
    await fillIn('[data-test-payment-amount]', '500');
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-payment]');

    assert.deepEqual(keepers, { [GROCERY_FUND_ID]: [MARUF.id] });
    assert.deepEqual(
      putIn.map(({ member_id, holder_id, amount }) => [
        member_id,
        holder_id,
        amount,
      ]),
      [[SHUSIL.id, MARUF.id, '500']],
    );
  });

  test('opening Funds reads only the funds and the money that moved', async function (assert) {
    // GIVEN the owner is logged in; Maruf, a member, lives in the home
    // WHEN  the owner opens /funds directly, as a reload does
    // THEN  only who they are, the funds and the month's moves are asked for;
    //       the home fund's card shows
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      movesApi(),
      ...membersApi([owner, MARUF]),
      ...fundsApi(),
    );

    await visit('/funds');

    assert.deepEqual([...(await log.sent())].sort(), [
      'GET entries/moves',
      'GET funds',
      'GET me',
    ]);
    assert.dom(`[data-test-fund-card="${HOME_FUND_ID}"]`).exists();
  });

  test("acceptance: Funds opens with two requests, another month makes one, and a save on a fund's tab reads nothing", async function (assert) {
    // GIVEN Rabbi (owner) holds both funds; ৳5,000 was put in the home fund
    //       this month
    // WHEN  he opens Funds, then November, then this month again; on the
    //       Grocery fund tab he puts ৳2,000 in the home fund, then presses See
    //       it in All
    // THEN  Funds asks for the funds and the moves, November for its moves,
    //       this month again for nothing, and the save for nothing more; the
    //       tab stays, and the home fund's card says "In ৳7,000"; All lists
    //       the ৳2,000
    const log = requestLog();
    const me = { id: ME_ID, name: owner.name };
    const homeHolding = (cash: string) =>
      homeFund({ total: cash, holders: [holder(me, cash, 'owner')] });
    const homeTotals = (put_in: string) => fundTotals(HOME_FUND_ID, { put_in });
    let putIn: Entry[] = [];
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...uploadsApi(),
      http.get('*/api/v1/entries/moves', ({ request }) => {
        const asked = new URL(request.url).searchParams;
        const month =
          asked.get('month') ?? thisMonth(new Date(), DEFAULT_TIME_ZONE);
        return HttpResponse.json({
          success: true,
          message: 'Money moved',
          data: movesMonth({
            month,
            entries: asked.get('fund') === GROCERY_FUND_ID ? [] : putIn,
            totals: [
              fundTotals(GROCERY_FUND_ID),
              homeTotals(putIn.length ? '7000.00' : '5000.00'),
            ],
          }),
        });
      }),
      ...fundsApi([
        groceryFund({ holders: [holder(me, '0.00', 'owner')] }),
        homeHolding('5000.00'),
      ]),
      saveFundInApi((fields) => {
        const saved = fundInEntry({
          id: fields.id,
          occurred_on: fields.occurred_on,
          member: me,
          holder: me,
          fund: HOME_FUND,
          paid_for: 'rent',
          amount: '2000.00',
          status: 'confirmed',
          waiting_for: null,
        });
        putIn = [saved];
        return {
          ...saved,
          funds: [homeHolding('7000.00')],
          totals: [homeTotals('7000.00')],
        };
      }),
    );
    await visit('/funds');
    const opening = (await log.sent()).sort();
    log.clear();
    await visit('/funds?month=2026-11-01');
    const november = await log.sent();
    log.clear();
    await visit('/funds');
    const again = await log.sent();
    log.clear();
    await click(`[data-test-fund-tab="${GROCERY_FUND_ID}"]`);
    await click('[data-test-move-money]');
    await select('[data-test-who-got-it]', ME_ID);
    await fillIn('[data-test-payment-amount]', '2000');
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    log.clear();

    await click('[data-test-save-payment]');

    assert.deepEqual(opening, ['GET entries/moves', 'GET funds', 'GET me']);
    assert.deepEqual(november, ['GET entries/moves?month=2026-11-01']);
    assert.deepEqual(again, []);
    assert.deepEqual(await log.sent(), ['POST entries/fund-in']);
    assert
      .dom(`[data-test-fund-tab="${GROCERY_FUND_ID}"]`)
      .hasAttribute('aria-pressed', 'true');
    assert
      .dom(`[data-test-fund-card="${HOME_FUND_ID}"] [data-test-fund-moved]`)
      .hasText('In ৳7,000 · Spent ৳0 · Refunded ৳0');
    await click('[data-test-see-in-all]');
    assert.dom(`[data-test-entry="${putIn[0]?.id}"]`).exists();
  });

  test('from Expenses to Funds and back, each page shows its own list', async function (assert) {
    // GIVEN the owner is logged in; this month Maruf bought groceries, and
    //       Hijam gave him ৳500
    // WHEN  the owner opens Expenses, then Funds, then Expenses again
    // THEN  Expenses lists the groceries, Funds the money given, and
    //       Expenses the groceries again
    const groceries = entry({ id: 'groceries' });
    const give = giveEntry({ id: 'give' });
    worker.use(
      loggedInAs('owner'),
      entriesApi(entriesMonth({ entries: [groceries] })),
      movesApi(movesMonth({ entries: [give] })),
      ...membersApi([owner, MARUF]),
      ...fundsApi(),
    );
    const listed = () =>
      findAll('[data-test-entry]').map((row) =>
        row.getAttribute('data-test-entry'),
      );
    const lists: unknown[] = [];

    for (const page of ['/expenses', '/funds', '/expenses']) {
      await visit(page);
      lists.push(listed());
    }

    assert.deepEqual(lists, [['groceries'], ['give'], ['groceries']]);
  });

  test('acceptance: a long month of moves comes in pages', async function (assert) {
    // GIVEN December has more moves than one page: Hijam's money put in the
    //       grocery fund is on the first, Maruf's in the home fund on the
    //       second
    // WHEN  Rabbi (owner) opens Funds, whose end is on screen, chooses the
    //       Home fund tab, then Maruf
    // THEN  opening asks for the moves once, then for those after the
    //       cursor; the tab asks for the home fund's; Maruf for his of it
    const log = requestLog();
    const hijams = fundInEntry({ id: 'hijams', member: HIJAM });
    const marufs = fundInEntry({ id: 'marufs', fund: HOME_FUND });
    worker.use(
      log.handler,
      loggedInAs('owner'),
      http.get('*/api/v1/entries/moves', ({ request }) => {
        const asked = new URL(request.url).searchParams;
        const first = !asked.get('cursor') && !asked.get('fund');
        return HttpResponse.json({
          success: true,
          message: 'Entries',
          data: movesMonth({
            entries: [first ? hijams : marufs],
            next_cursor: first ? 'after=' : null,
            people: [HIJAM, MARUF],
          }),
        });
      }),
      ...fundsApi(),
    );

    await visit('/funds');
    await waitFor('[data-test-entry="marufs"]');
    assert.deepEqual((await log.sent()).sort(), [
      'GET entries/moves',
      'GET entries/moves?cursor=after%3D',
      'GET funds',
      'GET me',
    ]);
    assert.dom('[data-test-entry]').exists({ count: 2 });
    assert.dom('[data-test-show-more]').doesNotExist();
    log.clear();

    await click(`[data-test-fund-tab="${HOME_FUND_ID}"]`);
    assert.deepEqual(await log.sent(), [
      `GET entries/moves?fund=${HOME_FUND_ID}`,
    ]);
    assert.dom('[data-test-entry]').exists({ count: 1 });
    log.clear();

    await select('[data-test-filter-person]', MARUF.id);
    assert.deepEqual(await log.sent(), [
      `GET entries/moves?fund=${HOME_FUND_ID}&member_id=${MARUF.id}`,
    ]);
    assert.dom('[data-test-entry="marufs"]').exists();
  });

  test("Home's Move money opens the form on this month, and closing it clears the address", async function (assert) {
    // GIVEN the owner opened November's Funds, then Home
    // WHEN  they press Move money in Quick actions, then Cancel
    // THEN  the form is open on this month's Funds, then closed, and the
    //       address no longer says it is open
    worker.use(
      loggedInAs('owner'),
      movesApi(),
      ...membersApi([owner]),
      ...fundsApi(),
    );
    await visit('/funds?month=2026-11-01');
    await visit('/');

    await click('[data-test-quick-move-money]');
    assert.strictEqual(currentURL(), '/funds?move=put');
    assert.dom('[data-test-move-money-dialog]').exists();
    await click('[data-test-form-cancel]');

    assert.strictEqual(currentURL(), '/funds');
    assert.dom('[data-test-move-money-dialog]').doesNotExist();
  });

  const readers = [
    // [who, the page opened first, what the form reads as it opens]
    ['the owner', 'owner', '/funds', ['GET entries/spendable']],
    [
      'the owner, who just opened Add expense,',
      'owner',
      '/expenses?add=groceries',
      [],
    ],
    ['a member who holds no fund', 'member', '/funds', []],
  ] as const;
  for (const [who, role, first, reads] of readers) {
    test(`Move money reads what ${who} chooses from only when it opens`, async function (assert) {
      // GIVEN the owner holds both funds; ${who} opened ${first}, then Funds
      // WHEN  they press + Move money
      // THEN  it asks for ${reads.join(' and ') || 'nothing'}
      const log = requestLog();
      const holders = [
        holder({ id: ME_ID, name: owner.name }, '0.00', 'owner'),
      ];
      const mine = role === 'owner' ? holders : [];
      worker.use(
        log.handler,
        loggedInAs(role),
        movesApi(),
        spendableApi([spends(owner)]),
        ...fundsApi([
          groceryFund({ holders: mine }),
          homeFund({ holders: mine }),
        ]),
      );
      await visit(first);
      await visit('/funds');
      await log.sent();
      log.clear();

      await click('[data-test-move-money]');

      assert.deepEqual([...(await log.sent())].sort(), [...reads]);
      assert.dom('[data-test-payment-form]').exists();
    });
  }

  for (const move of ['give', 'hand', 'refund', 'rubbish']) {
    test(`a member who can't ${move} money opens Put money in instead`, async function (assert) {
      // GIVEN Maruf, a member, holds no fund and was given no money
      // WHEN  he opens /funds?move=${move}
      // THEN  Move money is open on Put money in, the one thing he can do
      worker.use(
        loggedInAs('member', { id: MARUF.id, name: MARUF.name }),
        movesApi(),
        ...fundsApi(),
      );

      await visit(`/funds?move=${move}`);

      assert.dom('[data-test-move]').exists({ count: 1 });
      assert.dom('[data-test-move="put"] input').isChecked();
      assert.dom('[data-test-payment-form]').exists();
    });
  }

  const receivers = [
    // [who got it, whom it waits for, what Funds says]
    ['the owner', ME_ID, null, '৳1,000 is now in your cash.'],
    [
      'Hijam',
      HIJAM.id,
      keeper(HIJAM),
      '৳1,000 is waiting for Hijam to confirm.',
    ],
  ] as const;
  for (const [who, id, waitingFor, words] of receivers) {
    test(`once money ${who} got is saved, Funds says where it is`, async function (assert) {
      // GIVEN the owner and Hijam (a manager) hold the home fund; Funds
      //       lists only the grocery fund's money
      // WHEN  the owner puts in ৳1,000 of rent, which ${who} got
      // THEN  Move money closes, and Funds says "${words}"
      worker.use(
        loggedInAs('owner'),
        movesApi(),
        spendableApi([spends(owner), spends(HIJAM)]),
        ...uploadsApi(),
        ...fundsApi([
          groceryFund(),
          homeFund({
            holders: [
              holder({ id: ME_ID, name: owner.name }, '0.00', 'owner'),
              holder(HIJAM, '0.00', 'manager'),
            ],
          }),
        ]),
        saveFundInApi((fields) =>
          entry({
            id: fields.id,
            kind: 'fund_in',
            amount: '1000.00',
            fund: HOME_FUND,
            paid_for: 'rent',
            status: waitingFor ? 'waiting' : 'confirmed',
            waiting_for: waitingFor,
          }),
        ),
      );
      await visit('/funds');
      await click(`[data-test-fund-tab="${GROCERY_FUND_ID}"]`);
      await click('[data-test-move-money]');
      await select('[data-test-who-got-it]', id);
      await fillIn('[data-test-payment-amount]', '1000');
      await triggerEvent('[data-test-payment-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });

      await click('[data-test-save-payment]');

      assert.strictEqual(currentURL(), '/funds');
      assert.dom('[data-test-saved]').includesText(words);
    });
  }

  test('Funds opened on a month offers every month of the home, that one chosen', async function (assert) {
    // GIVEN the home's first month is November 2026
    // WHEN  the owner opens Funds directly at November
    // THEN  the month picker offers November to this month, November chosen
    worker.use(loggedInAs('owner'), ...fundsApi());

    await visit('/funds?month=2026-11-01');

    const months = findAll('[data-test-funds-month] option').map((each) =>
      each.textContent?.trim(),
    );
    assert.strictEqual(months[0], 'November 2026');
    assert.strictEqual(
      months.at(-1),
      thisMonthLabel(new Date(), DEFAULT_TIME_ZONE),
    );
    assert.dom('[data-test-funds-month]').hasValue('2026-11-01');
  });

  test("Funds' filters stay when the month changes and go when it closes", async function (assert) {
    // GIVEN the owner chose the Home fund tab and Maruf on Funds
    // WHEN  they open November's Funds, then Expenses, then Funds again
    // THEN  November is asked for with both filters; Funds opened again
    //       lists every fund's money, of everyone
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      movesApi(movesMonth({ people: [MARUF] })),
      ...fundsApi(),
    );
    await visit('/funds');
    await click(`[data-test-fund-tab="${HOME_FUND_ID}"]`);
    await select('[data-test-filter-person]', MARUF.id);
    log.clear();

    await visit('/funds?month=2026-11-01');
    const november = (await log.sent()).filter((each) =>
      each.startsWith('GET entries/moves'),
    );
    await visit('/expenses');
    await visit('/funds');

    assert.deepEqual(november, [
      `GET entries/moves?month=2026-11-01&fund=${HOME_FUND_ID}&member_id=${MARUF.id}`,
    ]);
    assert
      .dom('[data-test-fund-tab="all"]')
      .hasAttribute('aria-pressed', 'true');
    assert.dom('[data-test-filter-person]').hasValue('');
  });

  test('once money is saved, Funds stays on its tab and person, with nothing read, and links to All', async function (assert) {
    // GIVEN the owner chose the Grocery fund tab and Maruf on Funds
    // WHEN  they put ৳1,000 of rent in the home fund
    // THEN  only the save is sent, and the tab and Maruf stay; See it in All
    //       lists it under All, still of Maruf's money
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      movesApi(movesMonth({ people: [MARUF] })),
      spendableApi([spends(owner), spends(MARUF)]),
      ...uploadsApi(),
      ...fundsApi([
        groceryFund(),
        homeFund({
          holders: [holder({ id: ME_ID, name: owner.name }, '0.00', 'owner')],
        }),
      ]),
      saveFundInApi(() => {
        const rent = fundInEntry({
          id: 'rent',
          fund: HOME_FUND,
          paid_for: 'rent',
          status: 'confirmed',
          waiting_for: null,
        });
        const entries = [rent];
        worker.use(
          log.handler,
          movesApi(movesMonth({ entries, people: [MARUF] })),
        );
        return rent;
      }),
    );
    await visit('/funds');
    await click(`[data-test-fund-tab="${GROCERY_FUND_ID}"]`);
    await select('[data-test-filter-person]', MARUF.id);
    await click('[data-test-move-money]');
    await select('[data-test-who-got-it]', ME_ID);
    await fillIn('[data-test-payment-amount]', '1000');
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    log.clear();

    await click('[data-test-save-payment]');

    assert.deepEqual(await log.sent(), ['POST entries/fund-in']);
    assert
      .dom(`[data-test-fund-tab="${GROCERY_FUND_ID}"]`)
      .hasAttribute('aria-pressed', 'true');
    assert.dom('[data-test-filter-person]').hasValue(MARUF.id);
    log.clear();
    await click('[data-test-see-in-all]');
    assert.deepEqual(await log.sent(), [
      `GET entries/moves?member_id=${MARUF.id}`,
    ]);
    assert
      .dom('[data-test-fund-tab="all"]')
      .hasAttribute('aria-pressed', 'true');
    assert.dom('[data-test-entry="rent"]').exists();
    assert.dom('[data-test-see-in-all]').doesNotExist();
  });

  test('closing Move money stays on the month chosen', async function (assert) {
    // GIVEN the owner opened November's Funds
    // WHEN  they open Move money, then Cancel
    // THEN  they are on November's Funds
    worker.use(loggedInAs('owner'), ...membersApi([owner]), ...fundsApi());
    await visit('/funds?month=2026-11-01');
    await click('[data-test-move-money]');

    await click('[data-test-form-cancel]');

    assert.strictEqual(currentURL(), '/funds?month=2026-11-01');
  });
});
