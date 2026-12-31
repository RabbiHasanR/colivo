import { module, test } from 'qunit';
import {
  click,
  currentURL,
  findAll,
  settled,
  visit,
  waitFor,
} from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  loggedInAs,
  me,
  newHomeSetup,
} from 'colivo-web/tests/helpers/accounts';
import {
  homeSummary,
  homeSummaryApi,
} from 'colivo-web/tests/helpers/home-summary';
import {
  fundInEntry,
  waitingEntriesApi,
} from 'colivo-web/tests/helpers/entries';
import {
  GROCERY_FUND_ID,
  MARUF,
  SHUSIL,
  fundTotals,
  fundsApi,
  groceryFund,
  holder,
  homeFund,
  inOutApi,
  inOutRow,
  keeper,
} from 'colivo-web/tests/helpers/funds';
import { membersApi } from 'colivo-web/tests/helpers/members';
import { requestLog } from 'colivo-web/tests/helpers/requests';

module('Acceptance | home', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('owner starts "Add members" from the setup checklist', async function (assert) {
    // GIVEN the owner of a new home is logged in
    // WHEN  they press "Start ›" on the "Add members" step
    // THEN  Members opens; every step not done has a "Start ›"
    worker.use(loggedInAs('owner'), ...membersApi());

    await visit('/');
    // Every step not done has its page now (Phase 2).
    assert.dom('[data-test-setup-start]').exists({ count: 5 });
    assert.dom('[data-test-setup-start="home_created"]').doesNotExist();
    await click('[data-test-setup-start="members"]');

    assert.strictEqual(currentURL(), '/members');
  });

  test('owner opens Members from the empty "Today\'s meals"', async function (assert) {
    // GIVEN the owner of a new home is logged in; only they live there
    // WHEN  they press "Add members" on the empty "Today's meals"
    // THEN  Members opens
    worker.use(loggedInAs('owner'), ...membersApi());

    await visit('/');
    await click('[data-test-empty-state="meals"] [data-test-add-members]');

    assert.strictEqual(currentURL(), '/members');
  });

  test('a member is not offered "Add members"', async function (assert) {
    // GIVEN Maruf, a member (not the owner or a manager), is logged in
    // WHEN  he opens his home page
    // THEN  "Today's meals" has no "Add members"
    worker.use(loggedInAs('member'));

    await visit('/');

    assert.dom('[data-test-empty-state="meals"]').exists();
    assert.dom('[data-test-add-members]').doesNotExist();
  });

  test('a home whose setup is done asks for no checklist', async function (assert) {
    // GIVEN the owner of a home whose setup is done
    // WHEN  they open Home
    // THEN  no checklist is asked for or shown
    let checklistRequests = 0;
    const owner = me('owner');
    worker.use(
      http.get('*/api/v1/me', () =>
        HttpResponse.json({
          success: true,
          message: 'Logged in',
          data: { ...owner, home: { ...owner.home, setup_done: true } },
        }),
      ),
      http.get('*/api/v1/home/setup', () => {
        checklistRequests += 1;
        return undefined;
      }),
    );

    await visit('/');

    assert.strictEqual(checklistRequests, 0, 'no checklist request');
    assert.dom('[data-test-setup-checklist]').doesNotExist();
  });

  test('acceptance: Home shows what I paid, from the fund and my pocket', async function (assert) {
    // GIVEN Maruf (member) put ৳2,000 in the grocery fund this month and
    //       paid ৳440 of groceries from his pocket
    // WHEN  he opens Home
    // THEN  I paid reads ৳2,440, "Fund ৳2,000 · Pocket ৳440"; the month's
    //       meal grid isn't asked for
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('member'),
      homeSummaryApi(
        homeSummary({
          i_paid: {
            total: '2440.00',
            fund: '2000.00',
            pocket: '440.00',
            waiting: '0.00',
          },
        }),
      ),
    );

    await visit('/');

    assert
      .dom('[data-test-stat="i-paid"] [data-test-stat-value]')
      .hasText('৳2,440');
    assert
      .dom('[data-test-stat="i-paid"] [data-test-stat-note]')
      .hasText('Fund ৳2,000 · Pocket ৳440');
    assert.false((await log.sent()).includes('GET meals'));
  });

  test('Home shows at once with its headings, and each card fills in when its answer arrives', async function (assert) {
    // GIVEN the owner of a new home, whose groceries are ৳1,070 this month;
    //       only who they are is answered yet
    // WHEN  they open Home, then every other request is answered
    // THEN  Home greets them, with its stat cards' labels and a placeholder
    //       for each card; then the numbers show and no placeholder is left
    let release = () => {};
    const answers = new Promise<void>((resolve) => (release = resolve));
    // If the test fails before releasing them, it must not hang the run.
    setTimeout(release, 3000);
    worker.use(
      loggedInAs('owner'),
      http.get('*/api/v1/*', async () => {
        await answers;
        return undefined;
      }),
      homeSummaryApi(homeSummary({ groceries: '1070.00' })),
    );

    void visit('/');
    await waitFor('[data-test-stat="groceries"]');

    assert.dom('h1').includesText('Rabbi');
    assert
      .dom('[data-test-stat="groceries"]')
      .hasText('Groceries', 'its label alone');
    assert.deepEqual(
      findAll('[data-test-loading] h2').map((each) => each.textContent?.trim()),
      ["Today's meals", 'Set up your home', 'Needs you'],
    );
    assert.dom('[data-test-quick-add-expense]').exists();

    release();
    await settled();

    assert.dom('[data-test-stat="groceries"]').includesText('৳1,070');
    assert.dom('[data-test-setup-checklist]').exists();
    assert.dom('[data-test-loading]').doesNotExist();
  });

  test("when the stat cards can't load, the other cards still show, and Try again fills them in", async function (assert) {
    // GIVEN the owner of a new home; the API fails to answer the summary once
    // WHEN  they open Home, then press Try again
    // THEN  the stat cards say "Couldn't load this." once, and the
    //       checklist shows; then Groceries reads ৳1,070
    worker.use(
      loggedInAs('owner'),
      http.get(
        '*/api/v1/home/summary',
        () =>
          HttpResponse.json(
            { success: false, message: 'Something went wrong.' },
            { status: 500 },
          ),
        { once: true },
      ),
      homeSummaryApi(homeSummary({ groceries: '1070.00' })),
    );

    await visit('/');

    assert
      .dom('[data-test-load-error]')
      .exists({ count: 1 })
      .includesText("Couldn't load this.");
    assert.dom('[data-test-setup-checklist]').exists();

    await click('[data-test-try-again]');

    assert.dom('[data-test-load-error]').doesNotExist();
    assert.dom('[data-test-stat="groceries"]').includesText('৳1,070');
  });

  const everyone = [
    'GET entries/updates',
    'GET entries/waiting',
    'GET home/summary',
    'GET me',
    'GET meals/today',
  ];
  const staff = [
    ...everyone,
    'GET away-days/requests',
    'GET home/setup',
    'GET meal-change-requests',
  ];
  const readers = [
    // [who opens Home, their role and membership, what Home reads]
    ['the owner', 'owner', {}, staff],
    ['a manager', 'manager', {}, staff],
    ['a member', 'member', keeper(MARUF), [...everyone, 'GET funds']],
    [
      'a fund keeper',
      'member',
      keeper(SHUSIL),
      [...everyone, 'GET funds', `GET funds/${GROCERY_FUND_ID}/in-out`],
    ],
  ] as const;
  for (const [who, role, person, reads] of readers) {
    test(`Home asks only for what it shows (${who})`, async function (assert) {
      // GIVEN a home still being set up, whose grocery fund Shusil keeps
      // WHEN  ${who} opens Home
      // THEN  each thing it shows is read once, and nothing else: the
      //       checklist and members' requests for the owner and managers,
      //       the funds for members, and the grocery fund's in and out for
      //       its keeper
      const log = requestLog();
      worker.use(
        log.handler,
        loggedInAs(role, person),
        ...fundsApi([
          groceryFund({ keepers: [keeper(SHUSIL)], holders: [holder(SHUSIL)] }),
          homeFund(),
        ]),
      );

      await visit('/');

      assert.deepEqual((await log.sent()).sort(), [...reads].sort());
    });
  }

  test("a keeper's in and out follows a decision on Home, read again once", async function (assert) {
    // GIVEN Shusil keeps the grocery fund; Maruf's ৳2,000 put in it waits
    //       for him, on Needs you and in the in and out
    // WHEN  he rejects it on Needs you
    // THEN  only the reject is sent, then the in and out is read again once,
    //       without that row
    const log = requestLog();
    const putIn = fundInEntry({
      member: MARUF,
      holder: keeper(SHUSIL),
      amount: '2000.00',
      waiting_for: keeper(SHUSIL),
      can_confirm: true,
    });
    const spend = inOutRow({
      id: 'spend',
      kind: 'spent',
      what: 'Fish, dal',
      amount: '740.00',
    });
    const grocery = groceryFund({
      keepers: [keeper(SHUSIL)],
      holders: [holder(SHUSIL, '140.00')],
    });
    worker.use(
      log.handler,
      loggedInAs('member', keeper(SHUSIL)),
      ...fundsApi([grocery, homeFund()]),
      waitingEntriesApi([putIn]),
      inOutApi([inOutRow({ id: putIn.id }), spend]),
      http.post('*/api/v1/entries/:id/reject', () => {
        worker.use(log.handler, inOutApi([spend]));
        return HttpResponse.json({
          success: true,
          message: 'Entry rejected',
          data: {
            ...putIn,
            status: 'rejected',
            can_confirm: false,
            waiting_for: null,
            funds: [grocery],
            totals: [fundTotals(GROCERY_FUND_ID)],
          },
        });
      }),
    );
    await visit('/');
    assert.dom('[data-test-in-out] tbody tr').exists({ count: 2 });
    log.clear();

    await click(`[data-test-reject-entry="${putIn.id}"]`);
    await click('[data-test-reject-reason="not_received"]');
    await click('[data-test-reject-send]');

    assert.deepEqual(await log.sent(), [
      `POST entries/${putIn.id}/reject`,
      `GET funds/${GROCERY_FUND_ID}/in-out`,
    ]);
    assert.dom('[data-test-in-out] tbody tr').exists({ count: 1 });
    assert.dom('[data-test-in-out]').includesText('Fish, dal');
  });
});
