import { module, test } from 'qunit';
import { click, fillIn, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  member,
  membersApi,
  owner,
  publicMembersApi,
} from 'colivo-web/tests/helpers/members';
import {
  MARUF_ID,
  RABBI_ID,
  addAwayApi,
  approveAwayApi,
  awayChanged,
  awayDay,
  awayDaysApi,
  awayRequestsApi,
  gridMember,
  HIJAM_ID,
  LUNCH_ID,
  mealMonth,
  mealMonthApi,
  mealSessionsApi,
  todayMember,
  todaysMeals,
  todaysMealsApi,
  type AwayFields,
} from 'colivo-web/tests/helpers/meals';

module('Acceptance | away days', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test("acceptance: a member says they're away and Home shows it", async function (assert) {
    // GIVEN Maruf (a member) is on Home on 21 Nov; Rabbi and he eat lunch
    //       and dinner, and nobody is away
    // WHEN  he opens I'm away…, sets To 23 Nov and the note "Visiting
    //       family", and saves
    // THEN  his away days are read when the popup opens, and one add is
    //       sent, from today to 23 Nov with the note; the popup closes;
    //       Home says "Away: Maruf, 21–23 Nov", his meals today
    //       total 0 and he is told he's away instead of the steppers, all
    //       from the answer, with nothing read again
    const sent: AwayFields[] = [];
    const log = requestLog();
    const before = todaysMeals({
      members: [
        todayMember(MARUF_ID, 'Maruf', ['1.0', '0'], ['1.0', '0'], '2'),
        todayMember(RABBI_ID, 'Rabbi Hasan', ['1.0', '0'], ['1.0', '0'], '2'),
      ],
      my_membership_id: MARUF_ID,
    });
    const away = todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0');
    away.meals = away.meals.map((meal) => ({ ...meal, sure: true }));
    const after = todaysMeals({
      members: [away, before.members[1]!],
      my_membership_id: MARUF_ID,
    });
    const days = awayDay('away-1', '2026-11-21', '2026-11-23', {
      note: 'Visiting family',
    });
    worker.use(
      log.handler,
      loggedInAs('member'),
      todaysMealsApi(before),
      awayDaysApi([]),
      addAwayApi(awayChanged(days, after), sent),
    );
    await visit('/');
    assert.dom('[data-test-away-today]').doesNotExist();
    log.clear();

    await click('[data-test-away-days]');
    assert.dom('[data-test-away-from]').hasValue('2026-11-21');
    await fillIn('[data-test-away-to]', '2026-11-23');
    await fillIn('[data-test-away-note]', 'Visiting family');
    await click('[data-test-away-save]');

    assert.deepEqual(await log.sent(), ['GET away-days', 'POST away-days']);
    assert.deepEqual(sent, [
      {
        first_day: '2026-11-21',
        last_day: '2026-11-23',
        note: 'Visiting family',
      },
    ]);
    assert.dom('[data-test-away-dialog]').doesNotExist();
    assert.dom('[data-test-away-today]').hasText('Away: Maruf, 21–23 Nov');
    assert.dom(`[data-test-member-total="${MARUF_ID}"]`).hasText('0');
    assert
      .dom('[data-test-my-away]')
      .hasText("You're away until 23 Nov. Shorten your away days first.");
  });

  test("acceptance: the owner adds away days on a member's page", async function (assert) {
    // GIVEN Maruf, with no away days; Rabbi (owner) is logged in on 21 Nov
    // WHEN  Rabbi opens Maruf's page, presses Add away days, picks 18-19
    //       Nov and saves
    // THEN  Maruf's away days are read once, with the page; one add is
    //       sent for Maruf, 18-19 Nov; the Away days card shows
    //       "18–19 Nov 2026", added by Rabbi Hasan, with nothing read again
    const maruf = member();
    const sent: AwayFields[] = [];
    const log = requestLog();
    const days = awayDay('away-1', '2026-11-18', '2026-11-19', {
      membership_id: maruf.id,
      added_by: 'Rabbi Hasan',
    });
    worker.use(
      log.handler,
      loggedInAs('owner'),
      ...membersApi([owner, maruf]),
      awayDaysApi([]),
      addAwayApi(awayChanged(days, null), sent),
      ...mealSessionsApi(),
    );
    await visit(`/members/${maruf.id}`);

    assert.deepEqual(
      (await log.sent()).filter((each) => each.includes('away-days')),
      [`GET away-days?membership_id=${maruf.id}`],
    );
    assert.dom('[data-test-away-card]').includesText('No away days.');
    log.clear();
    await click('[data-test-away-add]');
    await fillIn('[data-test-away-from]', '2026-11-18');
    await fillIn('[data-test-away-to]', '2026-11-19');
    await click('[data-test-away-save]');

    assert.deepEqual(await log.sent(), ['GET meal-sessions', 'POST away-days']);
    assert.deepEqual(sent, [
      {
        membership_id: maruf.id,
        first_day: '2026-11-18',
        last_day: '2026-11-19',
      },
    ]);
    assert.dom('[data-test-away-row="away-1"]').includesText('18–19 Nov 2026');
    assert
      .dom('[data-test-away-row="away-1"]')
      .includesText('Added by Rabbi Hasan');
  });

  test("a member on someone's page sees no away days and reads none", async function (assert) {
    // GIVEN Hijam, a member of "Our Flat"
    // WHEN  Hijam opens Maruf's page
    // THEN  there is no Away days card, and no away days are read
    const maruf = member();
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('member'),
      publicMembersApi([owner, maruf]),
      awayDaysApi([]),
    );

    await visit(`/members/${maruf.id}`);

    assert.dom('main h1').hasText('Maruf');
    assert.dom('[data-test-away-card]').doesNotExist();
    assert.false((await log.sent()).some((each) => each.includes('away-days')));
  });

  test('acceptance: a manager approves an away request on Home', async function (assert) {
    // GIVEN Hijam (manager) is on Home on 21 Nov; Maruf asked for away days
    //       18–19 Nov, "Visiting family"
    // WHEN  Hijam presses Approve on it in Needs you
    // THEN  one approve is sent, for Maruf's request; the row goes, and
    //       Needs you with it, with nothing read again
    const sent: string[] = [];
    const log = requestLog();
    const asked = awayDay('away-1', '2026-11-18', '2026-11-19', {
      status: 'pending',
      note: 'Visiting family',
    });
    worker.use(
      log.handler,
      loggedInAs('manager'),
      awayRequestsApi([asked]),
      approveAwayApi(awayChanged({ ...asked, status: 'approved' }, null), sent),
    );
    await visit('/');
    assert
      .dom('[data-test-away-request="away-1"] [data-test-request-text]')
      .hasText('Maruf · Away 18–19 Nov · Visiting family');
    log.clear();

    await click('[data-test-approve-away="away-1"]');

    assert.deepEqual(sent, ['away-1']);
    assert.deepEqual(await log.sent(), ['POST away-days/away-1/approve']);
    assert.dom('[data-test-away-request]').doesNotExist();
    assert.dom('[data-test-change-requests]').doesNotExist();
  });

  test('the owner and managers read the away requests on every visit', async function (assert) {
    // GIVEN Hijam (manager) is logged in; nobody asked for away days
    // WHEN  he visits Home, then Meals, then Home again
    // THEN  each visit reads the away requests from the API
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('manager'),
      mealMonthApi(mealMonth()),
      awayRequestsApi([]),
    );

    await visit('/');
    await visit('/meals');
    await visit('/');

    const reads = (await log.sent()).filter(
      (each) => each === 'GET away-days/requests',
    );
    assert.strictEqual(reads.length, 3);
  });

  test("a member's Meals reads no away requests", async function (assert) {
    // GIVEN Maruf (a member) is logged in
    // WHEN  he visits Meals
    // THEN  the away requests aren't read
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('member'),
      mealMonthApi(mealMonth()),
      awayRequestsApi([]),
    );

    await visit('/meals');

    assert.dom('main').exists();
    assert.false((await log.sent()).includes('GET away-days/requests'));
  });

  test('an away days answer shades the cached grid with nothing read again', async function (assert) {
    // GIVEN Hijam (manager) has seen November's grid on Meals; it is 21 Nov
    // WHEN  he adds away days 20–22 Nov on Maruf's page, then opens Meals
    // THEN  Maruf's cells on 20–22 Nov read "away", and the month isn't
    //       read again
    const maruf = member({ id: MARUF_ID });
    const log = requestLog();
    const days = awayDay('away-1', '2026-11-20', '2026-11-22', {
      added_by: 'Hijam Shusil',
    });
    const november = mealMonth();
    worker.use(
      log.handler,
      loggedInAs('manager'),
      ...membersApi([owner, maruf]),
      mealMonthApi(november),
      awayRequestsApi([]),
      awayDaysApi([]),
      ...mealSessionsApi(),
      addAwayApi(
        awayChanged(days, null, {
          month: {
            month: november.month,
            cells: [],
            day_totals: [],
            column_totals: [],
            total: november.total,
          },
        }),
      ),
    );
    await visit('/meals');
    await visit(`/members/${MARUF_ID}`);
    await click('[data-test-away-add]');
    await fillIn('[data-test-away-from]', '2026-11-20');
    await fillIn('[data-test-away-to]', '2026-11-22');
    await click('[data-test-away-save]');
    log.clear();

    await visit('/meals');

    assert
      .dom(
        `[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-21"] [data-test-away]`,
      )
      .hasText('away');
    assert.deepEqual(
      (await log.sent()).filter((each) => each.startsWith('GET meals')),
      [],
    );
  });

  test('acceptance: everyone sees who is away on Members and the meal grid', async function (assert) {
    // GIVEN Maruf (a member) is logged in on 21 Nov; he is away 20–22 Nov
    // WHEN  he opens Members, then Meals
    // THEN  his row in Members says "Away until 22 Nov", and nobody else's
    //       does; on the grid his cells on 20–22 Nov are shaded and read
    //       "away", and 19 Nov isn't
    const maruf = member({ away_until: '2026-11-22' });
    worker.use(
      loggedInAs('member'),
      publicMembersApi([owner, maruf]),
      mealMonthApi(
        mealMonth({
          members: [
            gridMember(HIJAM_ID, 'Hijam Shusil'),
            {
              ...gridMember(MARUF_ID, 'Maruf'),
              away: [
                {
                  id: 'away-1',
                  first_day: '2026-11-20',
                  last_day: '2026-11-22',
                },
              ],
            },
            gridMember(RABBI_ID, 'Rabbi Hasan'),
          ],
        }),
      ),
    );

    await visit('/members');

    assert
      .dom('[data-test-member-row="Maruf"] [data-test-away-until]')
      .hasText('Away until 22 Nov');
    assert
      .dom('[data-test-member-row="Rabbi Hasan"] [data-test-away-until]')
      .doesNotExist();

    await visit('/meals');

    for (const day of ['2026-11-20', '2026-11-21', '2026-11-22']) {
      assert
        .dom(
          `[data-test-cell="${MARUF_ID}:${LUNCH_ID}:${day}"] [data-test-away]`,
        )
        .hasText('away', day);
    }
    assert
      .dom(
        `[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-19"] [data-test-away]`,
      )
      .doesNotExist();
  });

  test('acceptance: Home shows coming away days and my away days and plans on the buttons', async function (assert) {
    // GIVEN on 21 Nov, Maruf (a member) is away 20-22 Nov and planned a
    //       meal on 25 Nov; Hijam is away 26-27 Nov
    // WHEN  Maruf opens Home
    // THEN  it says "Away: Maruf, 20–22 Nov; Hijam, 26–27 Nov", I'm away…
    //       reads "I'm away · until 22 Nov" and Plan days… "Plan days ·
    //       until 25 Nov", from today's meals alone (the funds are read
    //       for the "you hold" card, Phase 4)
    const log = requestLog();
    const maruf = todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0');
    maruf.away_until = '2026-11-22';
    worker.use(
      log.handler,
      loggedInAs('member'),
      todaysMealsApi(
        todaysMeals({
          members: [
            todayMember(
              HIJAM_ID,
              'Hijam Shusil',
              ['1.0', '0'],
              ['1.0', '0'],
              '2',
            ),
            maruf,
          ],
          my_membership_id: MARUF_ID,
          away: [
            {
              id: 'away-1',
              membership_id: MARUF_ID,
              first_day: '2026-11-20',
              last_day: '2026-11-22',
            },
            {
              id: 'away-2',
              membership_id: HIJAM_ID,
              first_day: '2026-11-26',
              last_day: '2026-11-27',
            },
          ],
          my_planned_until: '2026-11-25',
        }),
      ),
    );

    await visit('/');

    assert
      .dom('[data-test-away-today]')
      .hasText('Away: Maruf, 20–22 Nov; Hijam, 26–27 Nov');
    assert.dom('[data-test-away-days]').hasText("I'm away · until 22 Nov");
    assert.dom('[data-test-plan-days]').hasText('Plan days · until 25 Nov');
    assert.deepEqual((await log.sent()).sort(), [
      'GET entries/updates',
      'GET entries/waiting',
      'GET funds',
      'GET home/summary',
      'GET me',
      'GET meals/today',
    ]);
  });
});
