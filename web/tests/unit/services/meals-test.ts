import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { setupTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import type MealsService from 'colivo-web/services/meals';
import { mealIn } from 'colivo-web/utils/meals';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import {
  BREAKFAST_ID,
  DINNER_ID,
  HIJAM_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  REQUEST_ID,
  addAwayApi,
  awayChanged,
  awayDay,
  changeAwayApi,
  changeRequest,
  confirmMealsApi,
  decideRequestApi,
  mealDay,
  mealDefaultsApi,
  mealMonth,
  mealMonthApi,
  mealSessionsApi,
  planMealsApi,
  plannedMealsApi,
  undoMealsApi,
  saveHomeGuestsApi,
  saveMealsApi,
  sessionDay,
  startingSessions,
  todaySession,
  todayMember,
  todaysMeals,
  todaysMealsApi,
  type ChangeRequest,
} from 'colivo-web/tests/helpers/meals';

interface Owner {
  lookup(name: string): unknown;
}

function mealsService(owner: Owner): MealsService {
  return owner.lookup('service:meals') as MealsService;
}

module('Unit | Service | meals', function (hooks) {
  setupTest(hooks);
  setupMsw(hooks);

  const days: [string, string, string][] = [
    // [case, the date saved, Maruf's lunch on Home after]
    ['today', '2026-11-21', '1'],
    ['another day', '2026-11-20', '0'],
  ];
  for (const [name, servedOn, lunch] of days) {
    test(`a save from the grid changes Home's meals only for today (${name})`, async function (assert) {
      // GIVEN Home read today's meals (21 Nov): Maruf's lunch is 0
      // WHEN  his lunch is saved as 1 from the grid, for a date
      // THEN  Home shows lunch 1 when the date is today, else still 0
      worker.use(
        todaysMealsApi(
          todaysMeals({
            members: [
              todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0'),
            ],
          }),
        ),
        saveMealsApi({ member_total: '1', cook_for: '1', cook_for_total: '1' }),
      );
      const meals = mealsService(this.owner);
      await meals.readToday();

      await meals.saveMeals({
        membership_id: MARUF_ID,
        meal_session_id: LUNCH_ID,
        served_on: servedOn,
        own: '1',
        guests: '0',
      });

      const maruf = meals.today?.members[0] ?? { meals: [] };
      assert.strictEqual(mealIn(maruf, { id: LUNCH_ID }).own, lunch);
    });
  }

  const guestDays: [string, string, string[]][] = [
    // [case, the date saved, lunch's and dinner's Cook for and home guests
    //  on Home after]
    ['today', '2026-11-21', ['2', '1', '2', '1']],
    ['another day', '2026-11-20', ['1', '0', '1', '0']],
  ];
  for (const [name, servedOn, after] of guestDays) {
    test(`saving home guests shows every answered session in the grid, and on Home only for today (${name})`, async function (assert) {
      // GIVEN Home read today's meals (21 Nov): lunch's and dinner's Cook
      //       for 1, no home guests; the November grid is read
      // WHEN  1 home guest at lunch and 1 at dinner are saved for a date
      // THEN  the grid has both sessions' days for that date; Home shows
      //       each answered Cook for 2 and 1 home guest when the date is
      //       today, else as before
      const log = requestLog();
      worker.use(
        log.handler,
        todaysMealsApi(
          todaysMeals({
            sessions: [
              todaySession(LUNCH_ID, 'Lunch', '1'),
              todaySession(DINNER_ID, 'Dinner', '1'),
            ],
            cook_for_total: '2',
          }),
        ),
        mealMonthApi(mealMonth()),
        saveHomeGuestsApi({
          cook_for: '2',
          cook_for_total: '4',
          day_home_guests: 2,
          home_guests_total: 2,
        }),
      );
      const meals = mealsService(this.owner);
      await meals.readToday();
      await meals.readMonth();
      log.clear();

      await meals.saveHomeGuests({
        served_on: servedOn,
        sessions: [
          { meal_session_id: LUNCH_ID, home_guests: 1 },
          { meal_session_id: DINNER_ID, home_guests: 1 },
        ],
      });

      assert.deepEqual(await log.sent(), ['PUT meal-days']);
      assert.deepEqual(
        meals.month?.days
          .filter((day) => day.served_on === servedOn)
          .map((day) => [day.meal_session_id, day.home_guests]),
        [
          [LUNCH_ID, 1],
          [DINNER_ID, 1],
        ],
      );
      assert.strictEqual(meals.month?.home_guests_total, 2);
      assert.deepEqual(
        meals.today?.sessions.flatMap((session) => [
          session.cook_for,
          String(session.home_guests),
        ]),
        after,
      );
    });
  }

  const confirmDays: [string, string, string | null][] = [
    // [case, the date confirmed, who confirmed dinner on Home after]
    ['today', '2026-11-21', 'Hijam Shusil'],
    ['another day', '2026-11-20', null],
  ];
  for (const [name, servedOn, confirmedBy] of confirmDays) {
    test(`confirming changes Home's sessions only for today (${name})`, async function (assert) {
      // GIVEN Home read today's meals (21 Nov): dinner waits
      // WHEN  dinner is confirmed for a date
      // THEN  Home shows dinner confirmed by Hijam, from the answer, when
      //       the date is today; else still waiting
      worker.use(
        todaysMealsApi(
          todaysMeals({ sessions: [todaySession(DINNER_ID, 'Dinner', '1')] }),
        ),
        confirmMealsApi({
          days: [
            {
              ...sessionDay(DINNER_ID, servedOn, {
                confirmed_by: 'Hijam Shusil',
                confirmed_at: `${servedOn}T20:10:00+06:00`,
              }),
              cook_for: '1',
              cook_for_total: '1',
              day_home_guests: 0,
              home_guests_total: 0,
              can_undo: false,
            },
          ],
          billable: [],
          billable_meals: '0',
        }),
      );
      const meals = mealsService(this.owner);
      await meals.readToday();

      await meals.confirmMeals({
        served_on: servedOn,
        meal_session_ids: [DINNER_ID],
      });

      assert.strictEqual(meals.today?.sessions[0]?.confirmed_by, confirmedBy);
    });
  }

  test('saving sessions updates the cached sessions, and today and the grid are read again', async function (assert) {
    // GIVEN the sessions, today's meals and November's grid were read
    // WHEN  Breakfast is turned on and saved
    // THEN  the sessions come from the cache with Breakfast on, while
    //       today's meals and the grid are read from the API again
    const log = requestLog();
    worker.use(
      log.handler,
      ...mealSessionsApi(),
      todaysMealsApi(),
      mealMonthApi(mealMonth()),
    );
    const meals = mealsService(this.owner);
    await meals.readSessions();
    await meals.readToday();
    await meals.readMonth();
    log.clear();

    await meals.saveSessions(
      startingSessions.map(({ id, name, weight, closes_at }) => ({
        id,
        name,
        is_on: true,
        weight,
        closes_at,
      })),
    );
    const sessions = await meals.readSessions();
    await meals.readToday();
    await meals.readMonth();

    assert.deepEqual(await log.sent(), [
      'PUT meal-sessions',
      'GET meals/today',
      'GET meals',
    ]);
    assert.true(sessions[0]?.is_on);
  });

  test('adding a session updates the cached sessions, and today, the grid and the defaults are read again', async function (assert) {
    // GIVEN the sessions, today's meals, November's grid and the defaults
    //       were read
    // WHEN  a session is added
    // THEN  the sessions come from the cache with it last, while today's
    //       meals, the grid and the defaults are read from the API again
    const log = requestLog();
    worker.use(
      log.handler,
      ...mealSessionsApi(),
      todaysMealsApi(),
      mealMonthApi(mealMonth()),
      ...mealDefaultsApi(),
    );
    const meals = mealsService(this.owner);
    await meals.readSessions();
    await meals.readToday();
    await meals.readMonth();
    await meals.readDefaults();
    log.clear();

    await meals.addSession({
      name: 'Evening snack',
      weight: '0.5',
      closes_at: '17:00',
    });
    const sessions = await meals.readSessions();
    await meals.readToday();
    await meals.readMonth();
    await meals.readDefaults();

    assert.deepEqual(await log.sent(), [
      'POST meal-sessions',
      'GET meals/today',
      'GET meals',
      'GET meal-defaults',
    ]);
    assert.strictEqual(sessions.at(-1)?.name, 'Evening snack');
  });

  test('removing a session updates the cached sessions, and today, the grid and the defaults are read again', async function (assert) {
    // GIVEN the sessions, today's meals, November's grid and the defaults
    //       were read
    // WHEN  Breakfast is removed
    // THEN  the sessions come from the cache without it, while today's
    //       meals, the grid and the defaults are read from the API again
    const log = requestLog();
    worker.use(
      log.handler,
      ...mealSessionsApi(),
      todaysMealsApi(),
      mealMonthApi(mealMonth()),
      ...mealDefaultsApi(),
    );
    const meals = mealsService(this.owner);
    await meals.readSessions();
    await meals.readToday();
    await meals.readMonth();
    await meals.readDefaults();
    log.clear();

    await meals.removeSession(BREAKFAST_ID);
    const sessions = await meals.readSessions();
    await meals.readToday();
    await meals.readMonth();
    await meals.readDefaults();

    assert.deepEqual(await log.sent(), [
      `DELETE meal-sessions/${BREAKFAST_ID}`,
      'GET meals/today',
      'GET meals',
      'GET meal-defaults',
    ]);
    assert.deepEqual(
      sessions.map(({ id }) => id),
      [LUNCH_ID, DINNER_ID],
    );
  });

  test('the open requests are read fresh every time, and the new answer is shown', async function (assert) {
    // GIVEN no open requests at first; Maruf asks a moment later
    // WHEN  the requests are read twice within a minute
    // THEN  both reads reach the API, and the second shows Maruf's request
    const log = requestLog();
    let waiting: ChangeRequest[] = [];
    worker.use(
      log.handler,
      http.get('*/api/v1/meal-change-requests', () =>
        HttpResponse.json({
          success: true,
          message: 'Change requests',
          data: waiting,
        }),
      ),
    );
    const meals = mealsService(this.owner);
    await meals.readRequests();
    waiting = [changeRequest()];

    await meals.readRequests();

    assert.deepEqual(await log.sent(), [
      'GET meal-change-requests',
      'GET meal-change-requests',
    ]);
    assert.deepEqual(
      meals.requests.map(({ id }) => id),
      [REQUEST_ID],
    );
  });

  test('an approval shows its answer on Home and in the grid, with nothing read again', async function (assert) {
    // GIVEN Home and the grid read today (21 Nov): Maruf's lunch is 1; he
    //       asked for 2
    // WHEN  his request is approved, and Home and the grid are shown again
    // THEN  only the approve is sent; Home and the grid show his lunch 2,
    //       from the answer
    const today = '2026-11-21';
    const log = requestLog();
    worker.use(
      log.handler,
      todaysMealsApi(
        todaysMeals({
          members: [
            todayMember(MARUF_ID, 'Maruf', ['1', '0'], ['0', '0'], '1'),
          ],
        }),
      ),
      mealMonthApi(
        mealMonth({
          entries: [
            {
              membership_id: MARUF_ID,
              meal_session_id: LUNCH_ID,
              served_on: today,
              own: '1.0',
              guests: '0.0',
              sure: false,
              is_default: false,
            },
          ],
        }),
      ),
      decideRequestApi({
        request: changeRequest({ status: 'approved' }),
        entry: {
          membership_id: MARUF_ID,
          meal_session_id: LUNCH_ID,
          served_on: today,
          own: '2.0',
          guests: '0.0',
          sure: false,
          is_default: false,
          member_total: '2',
          cook_for: '2',
          cook_for_total: '2',
          day_total: '2',
          column_total: '2',
          month_total: '2',
          billable: '0',
          billable_meals: '0',
        },
      }),
    );
    const meals = mealsService(this.owner);
    await meals.readToday();
    await meals.readMonth();
    log.clear();

    await meals.decide(REQUEST_ID, 'approve');
    await meals.readToday();
    await meals.readMonth();

    assert.deepEqual(await log.sent(), [
      `POST meal-change-requests/${REQUEST_ID}/approve`,
    ]);
    const maruf = meals.today?.members[0] ?? { meals: [] };
    assert.strictEqual(mealIn(maruf, { id: LUNCH_ID }).own, '2.0');
    assert.strictEqual(meals.month?.entries[0]?.own, '2.0');
  });

  test('a confirm shows the meals it wrote as set, on Home and in the grid', async function (assert) {
    // GIVEN Home and the grid read today (21 Nov): Maruf's dinner is his
    //       default 1
    // WHEN  dinner is confirmed, which writes his default (B48), and Home
    //       and the grid are shown again
    // THEN  only the confirm is sent; Home and the grid show his dinner 1
    //       as set, no longer a default (B68)
    const today = '2026-11-21';
    const maruf = todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['1', '0'], '1');
    maruf.meals[1] = { ...maruf.meals[1]!, is_default: true };
    const log = requestLog();
    worker.use(
      log.handler,
      todaysMealsApi(todaysMeals({ members: [maruf] })),
      mealMonthApi(
        mealMonth({
          entries: [
            {
              membership_id: MARUF_ID,
              meal_session_id: DINNER_ID,
              served_on: today,
              own: '1.0',
              guests: '0.0',
              sure: false,
              is_default: true,
            },
          ],
        }),
      ),
      confirmMealsApi({
        days: [
          mealDay(DINNER_ID, today, {
            confirmed_by: 'Hijam Shusil',
            confirmed_at: '2026-11-21T20:10:00+06:00',
          }),
        ],
        written: [
          {
            membership_id: MARUF_ID,
            meal_session_id: DINNER_ID,
            served_on: today,
          },
        ],
        billable: [],
        billable_meals: '1',
      }),
    );
    const meals = mealsService(this.owner);
    await meals.readToday();
    await meals.readMonth();
    log.clear();

    await meals.confirmMeals({
      served_on: today,
      meal_session_ids: [DINNER_ID],
    });
    await meals.readToday();
    await meals.readMonth();

    assert.deepEqual(await log.sent(), ['POST meal-days/confirm']);
    const shown = meals.today?.members[0] ?? { meals: [] };
    assert.false(mealIn(shown, { id: DINNER_ID }).is_default);
    assert.false(meals.month?.entries[0]?.is_default);
  });

  test('saving my defaults updates the cached defaults, and today and the grid are read again', async function (assert) {
    // GIVEN my defaults, today's meals and November's grid were read
    // WHEN  I save my defaults
    // THEN  the defaults come from the cache, while today's meals and the
    //       grid are read from the API again: a default changes their counts
    const log = requestLog();
    worker.use(
      log.handler,
      ...mealDefaultsApi(),
      todaysMealsApi(),
      mealMonthApi(mealMonth()),
    );
    const meals = mealsService(this.owner);
    await meals.readDefaults();
    await meals.readToday();
    await meals.readMonth();
    log.clear();

    await meals.saveMyDefaults({ uses_home_default: false, defaults: [] });
    await meals.readDefaults();
    await meals.readToday();
    await meals.readMonth();

    assert.deepEqual(await log.sent(), [
      'PUT meal-defaults/me',
      'GET meals/today',
      'GET meals',
    ]);
  });

  test("a plan's answer changes only my meals in its sessions, my total and Cook for", async function (assert) {
    // GIVEN Home read today (21 Nov): Rabbi and Maruf have lunch 1 and
    //       dinner 1; Cook for is 2 in each, 4 for the day
    // WHEN  Maruf plans lunch 2, and the answer has his lunch 2, marked,
    //       his total 3, lunch's Cook for 3 and the day's 5
    // THEN  Home shows those; his dinner, Rabbi's row and dinner's Cook for
    //       stay as they were
    const before = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '2'),
        todaySession(DINNER_ID, 'Dinner', '2'),
      ],
      cook_for_total: '4',
      members: [
        todayMember(MARUF_ID, 'Maruf', ['1', '0'], ['1', '0'], '2'),
        todayMember(RABBI_ID, 'Rabbi Hasan', ['1', '0'], ['1', '0'], '2'),
      ],
      my_membership_id: MARUF_ID,
    });
    const maruf = todayMember(MARUF_ID, 'Maruf', ['2', '0'], ['1', '0'], '3');
    maruf.meals[0]!.sure = true;
    const after = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '3'),
        todaySession(DINNER_ID, 'Dinner', '2'),
      ],
      cook_for_total: '5',
      members: [maruf],
      my_membership_id: MARUF_ID,
    });
    worker.use(todaysMealsApi(before), planMealsApi([after]));
    const meals = mealsService(this.owner);
    await meals.readToday();

    await meals.planMeals({
      served_on: '2026-11-21',
      eating: true,
      sessions: [{ meal_session_id: LUNCH_ID, own: '2' }],
    });

    const today = meals.today!;
    assert.deepEqual(
      today.members.map((member) => [
        member.name,
        member.total,
        member.meals.map((meal) => [meal.own, meal.sure]),
      ]),
      [
        [
          'Maruf',
          '3',
          [
            ['2', true],
            ['1', false],
          ],
        ],
        [
          'Rabbi Hasan',
          '2',
          [
            ['1', false],
            ['1', false],
          ],
        ],
      ],
    );
    assert.deepEqual(
      today.sessions.map((session) => [session.name, session.cook_for]),
      [
        ['Lunch', '3'],
        ['Dinner', '2'],
      ],
    );
    assert.strictEqual(today.cook_for_total, '5');
  });

  test("a plan that changed nothing today leaves Home's meals and reads nothing", async function (assert) {
    // GIVEN Home read today (21 Nov): Maruf's lunch is 0
    // WHEN  he plans not eating on 23 Nov, and the answer has nothing for
    //       today
    // THEN  only the plan is sent, and Home still shows his lunch 0
    const log = requestLog();
    const today = todaysMeals({
      members: [todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0')],
      my_membership_id: MARUF_ID,
    });
    worker.use(log.handler, todaysMealsApi(today), planMealsApi([today]));
    const meals = mealsService(this.owner);
    await meals.readToday();
    log.clear();

    await meals.planMeals({
      served_on: '2026-11-23',
      eating: false,
      sessions: [{ meal_session_id: LUNCH_ID }],
    });
    await meals.readToday();

    assert.deepEqual(await log.sent(), ['POST meal-entries/plan']);
    assert.deepEqual(meals.today?.members, today.members);
    assert.deepEqual(meals.today?.sessions, today.sessions);
  });

  test("a plan's answer shows in the cached grid, with nothing read again", async function (assert) {
    // GIVEN Home read today (21 Nov), and the grid read October and
    //       November (as this month and by name)
    // WHEN  Maruf plans not eating lunch 28 to 30 Nov, and each month is
    //       shown again
    // THEN  only the plan is sent; November shows the answer's cells, day
    //       totals, Month row and total
    const log = requestLog();
    const today = todaysMeals({
      members: [todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0')],
      my_membership_id: MARUF_ID,
    });
    const days = ['2026-11-28', '2026-11-29', '2026-11-30'];
    const cells = days.map((served_on) => ({
      membership_id: MARUF_ID,
      meal_session_id: LUNCH_ID,
      served_on,
      own: '0.0',
      guests: '0.0',
      sure: true,
      is_default: false,
    }));
    worker.use(
      log.handler,
      todaysMealsApi(today),
      mealMonthApi(mealMonth(), mealMonth({ month: '2026-10-01' })),
      planMealsApi([today], [], {
        month: {
          month: '2026-11-01',
          cells,
          day_totals: days.map((served_on) => ({ served_on, total: '1.0' })),
          column_totals: [
            {
              membership_id: MARUF_ID,
              meal_session_id: LUNCH_ID,
              total: '20.0',
            },
          ],
          total: '60.0',
        },
      }),
    );
    const meals = mealsService(this.owner);
    await meals.readToday();
    const months = [undefined, '2026-10-01', '2026-11-01'];
    for (const month of months) await meals.readMonth(month);
    log.clear();

    await meals.planMeals({
      served_on: '2026-11-28',
      until: '2026-11-30',
      eating: false,
      sessions: [{ meal_session_id: LUNCH_ID }],
    });
    for (const month of months) await meals.readMonth(month);

    assert.deepEqual(await log.sent(), ['POST meal-entries/plan']);
    const grid = meals.month;
    assert.deepEqual(
      grid?.entries.filter((each) => days.includes(each.served_on)),
      cells,
    );
    assert.deepEqual(
      grid?.day_totals
        .filter((each) => days.includes(each.served_on))
        .map((each) => each.total),
      ['1.0', '1.0', '1.0'],
    );
    assert.strictEqual(
      grid?.column_totals.find(
        (each) =>
          each.membership_id === MARUF_ID && each.meal_session_id === LUNCH_ID,
      )?.total,
      '20.0',
    );
    assert.strictEqual(grid?.total, '60.0');
  });

  test('a plan shows its answer on Home, with nothing read again', async function (assert) {
    // GIVEN Home and the grid read today (21 Nov): Maruf's lunch is 0
    // WHEN  he says he is eating lunch, and Home and the grid are shown again
    // THEN  only the plan is sent; Home shows the answer's lunch 1, marked
    const log = requestLog();
    const marked = todayMember(
      MARUF_ID,
      'Maruf',
      ['1.0', '0'],
      ['0', '0'],
      '1',
    );
    marked.meals[0]!.sure = true;
    worker.use(
      log.handler,
      todaysMealsApi(
        todaysMeals({
          members: [
            todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0'),
          ],
          my_membership_id: MARUF_ID,
        }),
      ),
      mealMonthApi(mealMonth()),
      planMealsApi([
        todaysMeals({ members: [marked], my_membership_id: MARUF_ID }),
      ]),
    );
    const meals = mealsService(this.owner);
    await meals.readToday();
    await meals.readMonth();
    log.clear();

    await meals.planMeals({
      served_on: '2026-11-21',
      eating: true,
      sessions: [{ meal_session_id: LUNCH_ID }],
    });
    await meals.readToday();
    await meals.readMonth();

    assert.deepEqual(await log.sent(), ['POST meal-entries/plan']);
    const maruf = meals.today?.members[0] ?? { meals: [] };
    const lunch = mealIn(maruf, { id: LUNCH_ID });
    assert.deepEqual([lunch.own, lunch.sure], ['1.0', true]);
  });

  test("a plan for others shows each changed member's today on Home, with nothing read again", async function (assert) {
    // GIVEN Hijam (manager) read Home and the grid today (21 Nov): Maruf's
    //       and Rabbi's dinner is 1
    // WHEN  he plans Maruf and Rabbi not eating dinner today
    // THEN  only the plan is sent; Home shows Maruf's and Rabbi's dinner 0, marked, and Hijam's as
    //       it was
    const log = requestLog();
    const member = (id: string, name: string, dinner: string) =>
      todayMember(id, name, ['0', '0'], [dinner, '0'], dinner);
    const away = (id: string, name: string) => {
      const marked = member(id, name, '0.0');
      marked.meals[1]!.sure = true;
      return marked;
    };
    worker.use(
      log.handler,
      todaysMealsApi(
        todaysMeals({
          members: [
            member(HIJAM_ID, 'Hijam Shusil', '1.0'),
            member(MARUF_ID, 'Maruf', '1.0'),
            member(RABBI_ID, 'Rabbi Hasan', '1.0'),
          ],
          my_membership_id: HIJAM_ID,
        }),
      ),
      mealMonthApi(mealMonth()),
      planMealsApi([
        todaysMeals({
          members: [
            member(HIJAM_ID, 'Hijam Shusil', '1.0'),
            away(MARUF_ID, 'Maruf'),
            away(RABBI_ID, 'Rabbi Hasan'),
          ],
          my_membership_id: HIJAM_ID,
        }),
      ]),
    );
    const meals = mealsService(this.owner);
    await meals.readToday();
    await meals.readMonth();
    log.clear();

    await meals.planMeals({
      served_on: '2026-11-21',
      eating: false,
      sessions: [{ meal_session_id: DINNER_ID }],
      membership_ids: [MARUF_ID, RABBI_ID],
    });

    assert.deepEqual(await log.sent(), ['POST meal-entries/plan']);
    assert.deepEqual(
      meals.today?.members.map((each) => {
        const dinner = mealIn(each, { id: DINNER_ID });
        return [each.name, dinner.own, dinner.sure];
      }),
      [
        ['Hijam Shusil', '1.0', false],
        ['Maruf', '0.0', true],
        ['Rabbi Hasan', '0.0', true],
      ],
    );
  });

  test('an undo shows the default on Home and in its grid, with nothing read again', async function (assert) {
    // GIVEN Home and the grid read today (21 Nov): Maruf's lunch is 0,
    //       marked (not eating)
    // WHEN  he undoes it, and Home and the grid are shown again
    // THEN  only the undo is sent; Home and the grid show his lunch 1 from
    //       the answer, a default, unmarked, and the grid the answer's totals
    const today = '2026-11-21';
    const log = requestLog();
    const notEating = todayMember(
      MARUF_ID,
      'Maruf',
      ['0', '0'],
      ['0', '0'],
      '0',
    );
    notEating.meals[0]!.sure = true;
    const back = todayMember(MARUF_ID, 'Maruf', ['1.0', '0'], ['0', '0'], '1');
    back.meals[0]!.is_default = true;
    const cell = {
      membership_id: MARUF_ID,
      meal_session_id: LUNCH_ID,
      served_on: today,
      own: '1.0',
      guests: '0',
      sure: false,
      is_default: true,
    };
    worker.use(
      log.handler,
      todaysMealsApi(
        todaysMeals({ members: [notEating], my_membership_id: MARUF_ID }),
      ),
      mealMonthApi(mealMonth()),
      undoMealsApi(
        [todaysMeals({ members: [back], my_membership_id: MARUF_ID })],
        [],
        {
          month: {
            month: '2026-11-01',
            cells: [cell],
            day_totals: [{ served_on: today, total: '3.0' }],
            column_totals: [
              {
                membership_id: MARUF_ID,
                meal_session_id: LUNCH_ID,
                total: '21.0',
              },
            ],
            total: '63.0',
          },
        },
      ),
    );
    const meals = mealsService(this.owner);
    await meals.readToday();
    await meals.readMonth();
    log.clear();

    await meals.undoMeals({ served_on: today, meal_session_ids: [LUNCH_ID] });
    await meals.readToday();
    await meals.readMonth();

    assert.deepEqual(await log.sent(), ['POST meal-entries/undo']);
    const maruf = meals.today?.members[0] ?? { meals: [] };
    const lunch = mealIn(maruf, { id: LUNCH_ID });
    assert.deepEqual(
      [lunch.own, lunch.sure, lunch.is_default],
      ['1.0', false, true],
    );
    assert.deepEqual(
      meals.month?.entries.filter((each) => each.served_on === today),
      [cell],
    );
    assert.strictEqual(meals.month?.total, '63.0');
  });

  test("a saved meal's mark shows in its grid cell, with nothing read again", async function (assert) {
    // GIVEN the grid read November: Maruf has no lunch today
    // WHEN  his lunch is saved marked (the answer says sure), and the grid
    //       is shown again
    // THEN  only the save is sent, and his lunch cell is marked
    const log = requestLog();
    worker.use(
      log.handler,
      mealMonthApi(mealMonth()),
      saveMealsApi({ member_total: '1', cook_for: '1', cook_for_total: '1' }),
    );
    const meals = mealsService(this.owner);
    await meals.readMonth();
    log.clear();

    await meals.saveMeals({
      membership_id: MARUF_ID,
      meal_session_id: LUNCH_ID,
      served_on: '2026-11-21',
      own: '1',
      guests: '0',
      sure: true,
    });
    await meals.readMonth();

    assert.deepEqual(await log.sent(), ['PUT meal-entries']);
    assert.true(meals.month?.entries[0]?.sure);
  });

  const changes: Array<
    [string, string, (meals: MealsService) => Promise<unknown>]
  > = [
    // [the change, its request, how it is made]
    [
      'a plan',
      'POST meal-entries/plan',
      (meals) =>
        meals.planMeals({
          served_on: '2026-11-27',
          eating: false,
          sessions: [{ meal_session_id: LUNCH_ID }],
        }),
    ],
    [
      'an undo',
      'POST meal-entries/undo',
      (meals) =>
        meals.undoMeals({
          served_on: '2026-11-27',
          meal_session_ids: [LUNCH_ID],
        }),
    ],
    [
      'a save',
      'PUT meal-entries',
      (meals) =>
        meals.saveMeals({
          membership_id: MARUF_ID,
          meal_session_id: LUNCH_ID,
          served_on: '2026-11-27',
          own: '2',
          guests: '0',
        }),
    ],
  ];
  for (const [change, request, make] of changes) {
    test(`the planned days are read once while fresh, and again after ${change}`, async function (assert) {
      // GIVEN nothing read yet
      // WHEN  the planned days are read twice, then after the change once
      //       more
      // THEN  they are sent for once, then the change, then once again
      const log = requestLog();
      worker.use(
        log.handler,
        plannedMealsApi(),
        planMealsApi([todaysMeals()]),
        undoMealsApi([todaysMeals()]),
        saveMealsApi({ member_total: '2', cook_for: '2', cook_for_total: '2' }),
      );
      const meals = mealsService(this.owner);

      await meals.readPlanned();
      await meals.readPlanned();
      await make(meals);
      await meals.readPlanned();

      assert.deepEqual(await log.sent(), [
        'GET meal-entries/planned',
        request,
        'GET meal-entries/planned',
      ]);
    });
  }

  for (const how of ['added', 'changed'] as const) {
    test(`away days ${how} in an earlier month have its grid read again, this month's not (B12)`, async function (assert) {
      // GIVEN October's and November's grids were read; it is 21 Nov
      // WHEN  away days 30 Oct - 2 Nov are added, or changed to 1-2 Nov,
      //       answered with November's change
      // THEN  October's grid is read again when next shown; November's
      //       comes from the cache with the answer in it
      const log = requestLog();
      const before = awayDay('a1', '2026-10-30', '2026-11-02');
      const after =
        how === 'added' ? before : { ...before, first_day: '2026-11-01' };
      const answer = awayChanged(after, null, {
        month: {
          month: '2026-11-01',
          cells: [],
          day_totals: [],
          column_totals: [],
          total: '0',
        },
      });
      worker.use(
        log.handler,
        mealMonthApi(mealMonth(), mealMonth({ month: '2026-10-01' })),
        addAwayApi(answer),
        changeAwayApi(answer),
      );
      const meals = mealsService(this.owner);
      await meals.readMonth();
      await meals.readMonth('2026-10-01');
      log.clear();

      if (how === 'added') {
        await meals.addAway({
          membership_id: MARUF_ID,
          first_day: '2026-10-30',
          last_day: '2026-11-02',
        });
      } else {
        await meals.changeAway(before, { first_day: '2026-11-01' });
      }
      await meals.readMonth();
      await meals.readMonth('2026-10-01');

      const sent = await log.sent();
      assert.deepEqual(sent.slice(1), ['GET meals?month=2026-10-01']);
    });
  }
});
