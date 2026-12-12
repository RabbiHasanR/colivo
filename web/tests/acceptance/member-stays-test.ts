import { module, test } from 'qunit';
import { click, fillIn, visit } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import type { components } from 'colivo-web/data/types/api.generated';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  member,
  membersApi,
  owner,
  publicMembersApi,
} from 'colivo-web/tests/helpers/members';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  mealMonth,
  mealMonthApi,
  mealSessionsApi,
  todaysMealsApi,
} from 'colivo-web/tests/helpers/meals';

type Schemas = components['schemas'];

const maruf = member();
const marufPage = `/members/${maruf.id}`;
const STAY_ID = '01a1fd00-0000-7000-8000-0000000000c1';

/** A member's stays on their page (Phase 3b, group 3). */
module('Acceptance | stays', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);
  // Change dates and Undo leaving read the meal sessions as they open.
  hooks.beforeEach(() => worker.use(...mealSessionsApi()));

  test("acceptance: owner changes a stay's dates and sees the meals written", async function (assert) {
    // GIVEN Maruf has lived in "Our Flat" since 21 Nov 2026
    // WHEN  the owner opens his page, presses Change dates on his stay,
    //       sets its start to 19 Nov and saves
    // THEN  only the start is sent; the card shows "19 Nov 2026 – now" and
    //       says 2 meals were written
    const sent: unknown[] = [];
    const stays: Schemas['StaysOut'] = {
      editable: true,
      stays: [{ id: STAY_ID, starts_on: '2026-11-21', ends_on: null }],
    };
    const changed: Schemas['StaysChangedOut'] = {
      editable: true,
      stays: [{ id: STAY_ID, starts_on: '2026-11-19', ends_on: null }],
      member: { ...maruf, joined_on: '2026-11-19' },
      meals_written: '2',
      meals_removed: '0',
    };
    worker.use(
      loggedInAs('owner'),
      ...membersApi([owner, maruf]),
      http.get('*/api/v1/members/:id/stays', () =>
        HttpResponse.json({ success: true, message: 'Stays', data: stays }),
      ),
      http.patch('*/api/v1/members/:id/stays/:stayId', async ({ request }) => {
        sent.push(await request.clone().json());
        return HttpResponse.json({
          success: true,
          message: 'Stay changed',
          data: changed,
        });
      }),
    );
    await visit(marufPage);

    assert.dom('[data-test-stay]').hasText('21 Nov 2026 – now');
    await click('[data-test-change-stay]');
    await fillIn('[data-test-stay-starts-on]', '2026-11-19');
    await click('[data-test-change-stay-save]');

    assert.deepEqual(sent, [{ starts_on: '2026-11-19', meals: [] }]);
    assert.dom('[data-test-change-stay-dialog]').doesNotExist();
    assert.dom('[data-test-stay]').hasText('19 Nov 2026 – now');
    assert.dom('[data-test-stays-result]').hasText('2 meals written.');
  });

  test("a member opening another's page sees no Stays card and reads no stays", async function (assert) {
    // GIVEN Maruf, a member, and the owner Rabbi
    // WHEN  Maruf opens Rabbi's page
    // THEN  it shows Rabbi with no Stays card, and no stays are asked for
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('member'),
      publicMembersApi([owner, maruf]),
    );

    await visit(`/members/${owner.id}`);

    assert.dom('main h1').hasText('Rabbi Hasan');
    assert.dom('[data-test-stays-card]').doesNotExist();
    const sent = await log.sent();
    assert.deepEqual(
      sent.filter((each) => each.includes('/stays')),
      [],
    );
  });

  test("moving the first stay's start shows the new join date, with no members read", async function (assert) {
    // GIVEN the owner opened Members; Maruf joined on 21 Nov 2026
    // WHEN  they open his page and move his stay's start to 19 Nov
    // THEN  his page says he joined on 19 Nov, from the change's answer:
    //       only his stays, the meal sessions (for the meals table) and the
    //       change are sent
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...membersApi([owner, maruf]),
      http.patch('*/api/v1/members/:id/stays/:stayId', () => {
        const changed: Schemas['StaysChangedOut'] = {
          editable: true,
          stays: [{ id: STAY_ID, starts_on: '2026-11-19', ends_on: null }],
          member: { ...maruf, joined_on: '2026-11-19' },
          meals_written: '0',
          meals_removed: '0',
        };
        return HttpResponse.json({
          success: true,
          message: 'Stay changed',
          data: changed,
        });
      }),
    );
    await visit('/members');
    log.clear();

    await click('[data-test-member-row="Maruf"]');
    assert.dom('[data-test-fact="Joined on"]').hasText('21 Nov 2026');
    await click('[data-test-change-stay]');
    await fillIn('[data-test-stay-starts-on]', '2026-11-19');
    await click('[data-test-change-stay-save]');

    assert.dom('[data-test-fact="Joined on"]').hasText('19 Nov 2026');
    assert.deepEqual(await log.sent(), [
      `GET members/${maruf.id}/stays`,
      `GET away-days?membership_id=${maruf.id}`,
      'GET meal-sessions',
      `PATCH members/${maruf.id}/stays/${maruf.id}-stay`,
    ]);
  });

  test('after a stay change, Meals reads the grid and today once more', async function (assert) {
    // GIVEN the owner opened Meals, then Maruf's page, a moment ago
    // WHEN  they move Maruf's start to 19 Nov, which writes 2 meals, and
    //       open Meals again
    // THEN  Meals reads the grid and today's meals again (both stale), and
    //       the open requests (always fresh, B88)
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...membersApi([owner, maruf]),
      todaysMealsApi(),
      mealMonthApi(mealMonth()),
      http.patch('*/api/v1/members/:id/stays/:stayId', () => {
        const changed: Schemas['StaysChangedOut'] = {
          editable: true,
          stays: [{ id: STAY_ID, starts_on: '2026-11-19', ends_on: null }],
          member: maruf,
          meals_written: '2',
          meals_removed: '0',
        };
        return HttpResponse.json({
          success: true,
          message: 'Stay changed',
          data: changed,
        });
      }),
    );
    await visit('/meals');
    await visit(marufPage);
    log.clear();

    await click('[data-test-change-stay]');
    await fillIn('[data-test-stay-starts-on]', '2026-11-19');
    await click('[data-test-change-stay-save]');
    await visit('/meals');

    assert.deepEqual((await log.sent()).sort(), [
      'GET away-days/requests',
      'GET meal-change-requests',
      'GET meal-sessions',
      'GET meals',
      'GET meals/today',
      `PATCH members/${maruf.id}/stays/${maruf.id}-stay`,
    ]);
  });

  test('acceptance: owner undoes a leaving and sees one stay', async function (assert) {
    // GIVEN Maruf lived in "Our Flat" from 1 Nov 2026, left on 19 Nov by
    //       mistake and came back on 20 Nov
    // WHEN  the owner opens his page, presses Undo leaving on his first
    //       stay and confirms
    // THEN  one request is sent for that stay; the card shows one stay,
    //       "1 Nov 2026 – now", and says 1 meal was written
    const sent: string[] = [];
    const stays: Schemas['StaysOut'] = {
      editable: true,
      stays: [
        { id: 'later', starts_on: '2026-11-20', ends_on: null },
        { id: STAY_ID, starts_on: '2026-11-01', ends_on: '2026-11-19' },
      ],
    };
    const undone: Schemas['StaysChangedOut'] = {
      editable: true,
      stays: [{ id: STAY_ID, starts_on: '2026-11-01', ends_on: null }],
      member: { ...maruf, joined_on: '2026-11-01' },
      meals_written: '1',
      meals_removed: '0',
    };
    worker.use(
      loggedInAs('owner'),
      http.get('*/api/v1/members/:id/stays', () =>
        HttpResponse.json({ success: true, message: 'Stays', data: stays }),
      ),
      ...membersApi([owner, maruf]),
      http.post(
        '*/api/v1/members/:id/stays/:stayId/undo-leaving',
        ({ params }) => {
          sent.push(String(params['stayId']));
          return HttpResponse.json({
            success: true,
            message: 'Leaving undone',
            data: undone,
          });
        },
      ),
    );
    await visit(marufPage);

    await click('[data-test-undo-leaving]');
    await click('[data-test-undo-leaving-dialog] [data-test-confirm]');

    assert.deepEqual(sent, [STAY_ID]);
    assert.dom('[data-test-stay]').exists({ count: 1 });
    assert.dom('[data-test-stay]').hasText('1 Nov 2026 – now');
    assert.dom('[data-test-stays-result]').hasText('1 meal written.');
  });

  test('after Deactivate and Reactivate on the page, the Stays card reads the stays again', async function (assert) {
    // GIVEN Maruf has lived in "Our Flat" since 1 Nov 2026; the owner has his
    //       page open
    // WHEN  the owner deactivates him from 20 Nov, then reactivates him from
    //       21 Nov
    // THEN  after each, his stays are read once more and the card shows them
    const log = requestLog();
    const since = member({ joined_on: '2026-11-01' });
    const first = { id: 'first', starts_on: '2026-11-01', ends_on: null };
    let stays: Schemas['StayOut'][] = [first];
    worker.use(
      log.handler,
      loggedInAs('owner'),
      http.get('*/api/v1/members/:id/stays', () =>
        HttpResponse.json({
          success: true,
          message: 'Stays',
          data: { editable: true, stays },
        }),
      ),
      http.post('*/api/v1/members/:id/deactivate', () => {
        stays = [{ ...first, ends_on: '2026-11-20' }];
        return undefined;
      }),
      http.post('*/api/v1/members/:id/reactivate', () => {
        stays = [
          { id: 'back', starts_on: '2026-11-21', ends_on: null },
          { ...first, ends_on: '2026-11-20' },
        ];
        return undefined;
      }),
      ...membersApi([owner, since]),
    );
    await visit(marufPage);
    log.clear();

    await click('[data-test-deactivate="Maruf"]');
    await fillIn('[data-test-deactivate-on]', '2026-11-20');
    await click('[data-test-deactivate-confirm]');
    assert.dom('[data-test-stay]').hasText('1 Nov 2026 – 19 Nov 2026');
    await click('[data-test-reactivate="Maruf"]');
    await fillIn('[data-test-reactivate-on]', '2026-11-21');
    await click('[data-test-reactivate-confirm]');

    assert.deepEqual(
      [...document.querySelectorAll('[data-test-stay]')].map((row) =>
        row.textContent?.trim(),
      ),
      ['21 Nov 2026 – now', '1 Nov 2026 – 19 Nov 2026'],
    );
    assert.deepEqual(await log.sent(), [
      `POST members/${maruf.id}/deactivate`,
      `GET members/${maruf.id}/stays`,
      `POST members/${maruf.id}/reactivate`,
      `GET members/${maruf.id}/stays`,
    ]);
  });

  test('a refused change keeps the stays on the card, and on the page next time', async function (assert) {
    // GIVEN the owner on Maruf's page; he has lived here since 21 Nov 2026
    // WHEN  they try to move his start to a day the API refuses, close the
    //       dialog, go back to Members and open his page again
    // THEN  the card still shows his stay each time
    const refusal = 'This overlaps their stay from 1 Nov 2026.';
    worker.use(
      loggedInAs('owner'),
      ...membersApi([owner, maruf]),
      http.patch('*/api/v1/members/:id/stays/:stayId', () =>
        HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 400 },
        ),
      ),
    );
    await visit(marufPage);

    await click('[data-test-change-stay]');
    await fillIn('[data-test-stay-starts-on]', '2026-11-01');
    await click('[data-test-change-stay-save]');
    await click('[data-test-change-stay-cancel]');
    assert.dom('[data-test-stay]').hasText('21 Nov 2026 – now');
    await click('[data-test-back-to-members]');
    await click('[data-test-member-row="Maruf"]');

    assert.dom('[data-test-stay]').hasText('21 Nov 2026 – now');
  });

  test('after deactivating a member from a past day, Meals reads the grid and today once more', async function (assert) {
    // GIVEN the owner opened Meals, then Maruf's page, a moment ago
    // WHEN  they deactivate Maruf from 20 Nov (his meals from then go) and
    //       open Meals again
    // THEN  Meals reads the grid and today's meals again (both stale), and
    //       the open requests (always fresh, B88)
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...membersApi([owner, maruf]),
      todaysMealsApi(),
      mealMonthApi(mealMonth()),
    );
    await visit('/meals');
    await visit(marufPage);
    log.clear();

    await click('[data-test-deactivate="Maruf"]');
    await fillIn('[data-test-deactivate-on]', '2026-11-20');
    await click('[data-test-deactivate-confirm]');
    await visit('/meals');

    const sent = await log.sent();
    assert.deepEqual(
      sent.filter((each) => each.startsWith('GET meal')).sort(),
      ['GET meal-change-requests', 'GET meals', 'GET meals/today'],
    );
  });
});
