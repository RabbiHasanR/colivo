import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  DINNER_ID,
  BREAKFAST_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  askChangeApi,
  changeRequest,
  confirmMealsApi,
  gridMember,
  mealMonth,
  novemberDays,
  refuseHomeGuestsApi,
  refuseMealsApi,
  saveHomeGuestsApi,
  saveMealsApi,
  sessionDay,
  type ChangeRequestFields,
  type ConfirmFields,
  type MealDayFields,
  type MealEntryFields,
} from 'colivo-web/tests/helpers/meals';
import MealGrid from 'colivo-web/components/meals/meal-grid';

/** November with Maruf's lunch and guest on 20 Nov, Rabbi's half dinner today. */
const november = mealMonth({
  entries: [
    {
      membership_id: MARUF_ID,
      meal_session_id: LUNCH_ID,
      served_on: '2026-11-20',
      own: '1.0',
      guests: '1.0',
      sure: false,
      is_default: false,
    },
    {
      membership_id: RABBI_ID,
      meal_session_id: DINNER_ID,
      served_on: '2026-11-21',
      own: '0.5',
      guests: '0.0',
      sure: false,
      is_default: false,
    },
  ],
  day_totals: novemberDays().map((served_on) => ({
    served_on,
    total: { '2026-11-20': '2.0', '2026-11-21': '0.5' }[served_on] ?? '0.0',
  })),
  column_totals: [
    { membership_id: MARUF_ID, meal_session_id: LUNCH_ID, total: '2.0' },
    { membership_id: RABBI_ID, meal_session_id: DINNER_ID, total: '0.5' },
  ],
  total: '2.5',
});

module('Integration | Component | meals/meal-grid', function (hooks) {
  setupRenderingTest(hooks);

  test("shows a row per date, a column per member and session, each cell's meals and the totals", async function (assert) {
    // GIVEN November: Maruf had lunch with a guest on 20 Nov; Rabbi has half
    //       a dinner today (21 Nov); the API's totals
    // WHEN  the meal grid is rendered
    // THEN  30 dates ("21 Nov · today"), columns "Maruf L" …, cells "1+1",
    //       "0.5" and "0", the day totals, the Month row and the month's total
    await render(<template><MealGrid @grid={{november}} /></template>);

    assert.dom('[data-test-day]').exists({ count: 30 });
    assert.dom('[data-test-day="2026-11-20"]').hasText('20 Nov');
    assert.dom('[data-test-day="2026-11-21"]').hasText('21 Nov · today');
    assert.dom('[data-test-column]').exists({ count: 6 });
    assert
      .dom(`[data-test-column="${MARUF_ID}:${LUNCH_ID}"]`)
      .hasText('Maruf L');
    assert
      .dom(`[data-test-column="${RABBI_ID}:${DINNER_ID}"]`)
      .hasText('Rabbi D');
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`)
      .hasText('1+1');
    assert
      .dom(`[data-test-cell="${RABBI_ID}:${DINNER_ID}:2026-11-21"]`)
      .hasText('0.5');
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${DINNER_ID}:2026-11-20"]`)
      .hasText('0');
    assert.dom('[data-test-day-total="2026-11-20"]').hasText('2');
    assert
      .dom(`[data-test-column-total="${MARUF_ID}:${LUNCH_ID}"]`)
      .hasText('2');
    assert
      .dom(`[data-test-column-total="${MARUF_ID}:${DINNER_ID}"]`)
      .hasText('0');
    assert.dom('[data-test-month-total]').hasText('2.5');
  });

  test("shows — on a day a member didn't live in the home, and it doesn't open", async function (assert) {
    // GIVEN Maruf moved in on 10 Nov
    // WHEN  November's grid is rendered
    // THEN  his cells on 9 Nov show "—" and can't be opened; 10 Nov shows 0
    const movedIn = mealMonth({
      members: [gridMember(MARUF_ID, 'Maruf', undefined, novemberDays(10))],
    });

    await render(<template><MealGrid @grid={{movedIn}} /></template>);

    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-09"]`)
      .hasText('—');
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-09"]`)
      .doesNotMatchSelector('button');
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-10"]`)
      .hasText('0');
  });

  test("pressing — says the member didn't live here that day, and opens nothing else", async function (assert) {
    // GIVEN Maruf moved in on 10 Nov
    // WHEN  his "—" on 9 Nov at lunch is pressed
    // THEN  a note reads "Maruf didn't live here on 9 Nov"; no meal or
    //       request popup opens
    const movedIn = mealMonth({
      members: [gridMember(MARUF_ID, 'Maruf', undefined, novemberDays(10))],
    });
    const cell = `${MARUF_ID}:${LUNCH_ID}:2026-11-09`;
    await render(<template><MealGrid @grid={{movedIn}} /></template>);

    await click(`[data-test-cell="${cell}"] button`);

    assert
      .dom(`[data-test-not-living="${cell}"]`)
      .matchesSelector(':popover-open')
      .hasText("Maruf didn't live here on 9 Nov");
    assert.dom('[data-test-meal-dialog]').doesNotExist();
    assert.dom('[data-test-ask-dialog]').doesNotExist();
  });

  test("shows the home guests of each session per day, and the month's", async function (assert) {
    // GIVEN 1 home guest at dinner today (21 Nov), none at lunch, and none
    //       on other days
    // WHEN  the meal grid is rendered
    // THEN  today's Home guests reads "0 · 1" (lunch · dinner), other days
    //       "0", and the Month row 1
    const grid = mealMonth({
      days: [sessionDay(DINNER_ID, '2026-11-21', { home_guests: 1 })],
      home_guests_total: 1,
    });

    await render(<template><MealGrid @grid={{grid}} /></template>);

    assert.dom('[data-test-home-guests="2026-11-21"]').hasText('0 · 1');
    assert.dom('[data-test-home-guests="2026-11-20"]').hasText('0');
    assert.dom('[data-test-home-guests-total]').hasText('1');
  });

  test('a default count reads "1, default"', async function (assert) {
    // GIVEN November: Maruf's lunch on 20 Nov is his default 1
    // WHEN  the meal grid is rendered
    // THEN  that cell reads "1, default" (muted, the words for screen
    //       readers); Rabbi's half dinner today reads 0.5
    const grid = mealMonth({
      entries: [
        {
          membership_id: MARUF_ID,
          meal_session_id: LUNCH_ID,
          served_on: '2026-11-20',
          own: '1.0',
          guests: '0.0',
          sure: false,
          is_default: true,
        },
        {
          membership_id: RABBI_ID,
          meal_session_id: DINNER_ID,
          served_on: '2026-11-21',
          own: '0.5',
          guests: '0.0',
          sure: false,
          is_default: false,
        },
      ],
    });

    await render(<template><MealGrid @grid={{grid}} /></template>);

    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`)
      .hasText('1, default');
    assert
      .dom(`[data-test-cell="${RABBI_ID}:${DINNER_ID}:2026-11-21"]`)
      .hasText('0.5');
  });

  test('a cell its member answered shows ✓ for eating and ✗ for not eating', async function (assert) {
    // GIVEN November: on 20 Nov Maruf said he is eating lunch (1) and not
    //       eating dinner (0); Rabbi's half dinner today has no answer
    // WHEN  the meal grid is rendered
    // THEN  Maruf's lunch reads "1 ✓" (eating) and his dinner "0 ✗" (not
    //       eating); Rabbi's dinner reads 0.5 with no mark
    const answer = (meal_session_id: string, own: string) => ({
      membership_id: MARUF_ID,
      meal_session_id,
      served_on: '2026-11-20',
      own,
      guests: '0.0',
      sure: true,
      is_default: false,
    });
    const grid = mealMonth({
      entries: [
        answer(LUNCH_ID, '1.0'),
        answer(DINNER_ID, '0.0'),
        {
          membership_id: RABBI_ID,
          meal_session_id: DINNER_ID,
          served_on: '2026-11-21',
          own: '0.5',
          guests: '0.0',
          sure: false,
          is_default: false,
        },
      ],
    });

    await render(<template><MealGrid @grid={{grid}} /></template>);

    const lunch = `[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`;
    const dinner = `[data-test-cell="${MARUF_ID}:${DINNER_ID}:2026-11-20"]`;
    assert.dom(lunch).hasText('1 ✓');
    assert.dom(`${lunch} [data-test-sure-mark]`).hasAria('label', 'eating');
    assert.dom(dinner).hasText('0 ✗');
    assert
      .dom(`${dinner} [data-test-not-eating-mark]`)
      .hasAria('label', 'not eating');
    assert
      .dom(`[data-test-cell="${RABBI_ID}:${DINNER_ID}:2026-11-21"]`)
      .hasText('0.5');
  });

  test('shades a member\'s cells on their away days, read "away"', async function (assert) {
    // GIVEN Maruf is away 20–22 Nov
    // WHEN  the November grid is shown
    // THEN  his lunch and dinner cells on 20–22 Nov read "away" and are
    //       shaded; his 19 Nov and Rabbi's 20 Nov are neither
    const grid = mealMonth({
      members: [
        {
          ...gridMember(MARUF_ID, 'Maruf'),
          away: [
            { id: 'away-1', first_day: '2026-11-20', last_day: '2026-11-22' },
          ],
        },
        gridMember(RABBI_ID, 'Rabbi Hasan'),
      ],
    });

    await render(<template><MealGrid @grid={{grid}} /></template>);

    for (const day of ['2026-11-20', '2026-11-21', '2026-11-22']) {
      for (const session of [LUNCH_ID, DINNER_ID]) {
        assert
          .dom(
            `[data-test-cell="${MARUF_ID}:${session}:${day}"] [data-test-away]`,
          )
          .hasText('away', day);
        assert
          .dom(`[data-test-away-cell="${MARUF_ID}:${session}:${day}"]`)
          .exists(day);
      }
    }
    for (const cell of [
      `${MARUF_ID}:${LUNCH_ID}:2026-11-19`,
      `${RABBI_ID}:${LUNCH_ID}:2026-11-20`,
    ]) {
      assert.dom(`[data-test-cell="${cell}"] [data-test-away]`).doesNotExist();
      assert.dom(`[data-test-away-cell="${cell}"]`).doesNotExist();
    }
  });
});

/** November as Maruf (member) sees it on 21 Nov: his own days from today open; dinner off. */
const marufsNovember = mealMonth({
  members: [
    gridMember(MARUF_ID, 'Maruf', novemberDays(21)),
    gridMember(RABBI_ID, 'Rabbi Hasan', []),
  ],
  sessions: [
    { id: LUNCH_ID, name: 'Lunch', is_on: true, closed_today: false },
    { id: DINNER_ID, name: 'Dinner', is_on: false, closed_today: false },
  ],
});

module('Integration | Component | meals/meal-grid | popup', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('only cells on an open day of a session that is on open the popup', async function (assert) {
    // GIVEN Maruf's November: his days from 21 Nov open, none of Rabbi's;
    //       lunch on, dinner off
    // WHEN  the grid is rendered and his lunch today is clicked
    // THEN  only his 10 lunches from 21 Nov can be opened, and it opens the popup
    await render(<template><MealGrid @grid={{marufsNovember}} /></template>);

    assert.dom('button[data-test-cell]').exists({ count: 10 });
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`)
      .doesNotMatchSelector('button');
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${DINNER_ID}:2026-11-21"]`)
      .doesNotMatchSelector('button');
    assert
      .dom(`[data-test-cell="${RABBI_ID}:${LUNCH_ID}:2026-11-21"]`)
      .doesNotMatchSelector('button');

    await click(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-21"]`);

    assert.dom('[data-test-meal-dialog]').exists();
  });

  test("the popup's + Own and + Guests, then Save, send one save with both and close it", async function (assert) {
    // GIVEN a manager's November grid; Maruf had no lunch on 20 Nov
    // WHEN  they open it, press + Own and + Guests, and save
    // THEN  one save is sent with own 0.5 and guests 0.5, and the popup closes
    const sent: MealEntryFields[] = [];
    worker.use(
      saveMealsApi(
        { member_total: '1', cook_for: '1', cook_for_total: '1' },
        sent,
      ),
    );
    const november = mealMonth();
    await render(<template><MealGrid @grid={{november}} /></template>);

    await click(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`);
    await click('[data-test-meal-dialog] [data-test-more="own"]');
    await click('[data-test-meal-dialog] [data-test-more="guests"]');
    await click('[data-test-meal-save]');

    assert.deepEqual(sent, [
      {
        membership_id: MARUF_ID,
        meal_session_id: LUNCH_ID,
        served_on: '2026-11-20',
        own: '0.5',
        guests: '0.5',
      },
    ]);
    assert.dom('[data-test-meal-dialog]').doesNotExist();
  });

  test("the popup's + Own goes past 1: from 1 it shows 1.5 and saves own 1.5", async function (assert) {
    // GIVEN a manager's November grid; Maruf had lunch 1 on 20 Nov
    // WHEN  they open it, press + Own and save
    // THEN  Own shows 1.5, and the save sends own 1.5
    const sent: MealEntryFields[] = [];
    worker.use(
      saveMealsApi(
        { member_total: '1.5', cook_for: '1.5', cook_for_total: '1.5' },
        sent,
      ),
    );
    const november = mealMonth({
      entries: [
        {
          membership_id: MARUF_ID,
          meal_session_id: LUNCH_ID,
          served_on: '2026-11-20',
          own: '1.0',
          guests: '0.0',
          sure: false,
          is_default: false,
        },
      ],
    });
    await render(<template><MealGrid @grid={{november}} /></template>);
    await click(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`);

    await click('[data-test-meal-dialog] [data-test-more="own"]');
    assert
      .dom('[data-test-meal-dialog] [data-test-count="own"]')
      .hasText('1.5');
    await click('[data-test-meal-save]');

    assert.deepEqual(
      sent.map(({ own }) => own),
      ['1.5'],
    );
  });

  test('Save is disabled until a count changes', async function (assert) {
    // GIVEN a manager's November grid; Maruf had lunch 1 on 20 Nov
    // WHEN  they open it, press + Own then − Own (back to 1), then − Own
    // THEN  Save stays disabled at 1, and is enabled at 0.5
    const november = mealMonth({
      entries: [
        {
          membership_id: MARUF_ID,
          meal_session_id: LUNCH_ID,
          served_on: '2026-11-20',
          own: '1.0',
          guests: '0.0',
          sure: false,
          is_default: false,
        },
      ],
    });
    await render(<template><MealGrid @grid={{november}} /></template>);
    await click(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`);

    await click('[data-test-meal-dialog] [data-test-more="own"]');
    await click('[data-test-meal-dialog] [data-test-less="own"]');
    assert.dom('[data-test-meal-save]').isDisabled();

    await click('[data-test-meal-dialog] [data-test-less="own"]');
    assert.dom('[data-test-meal-save]').isNotDisabled();
  });

  test("a refused save shows the API's message in the popup, which stays open", async function (assert) {
    // GIVEN a manager's November grid; the API refuses Maruf's lunch on 20 Nov
    // WHEN  they press + Own and save
    // THEN  the popup stays open and shows the API's message
    worker.use(
      refuseMealsApi(400, "Maruf doesn't live in the home on 20 Nov."),
    );
    const november = mealMonth();
    await render(<template><MealGrid @grid={{november}} /></template>);
    await click(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`);
    await click('[data-test-meal-dialog] [data-test-more="own"]');

    await click('[data-test-meal-save]');

    assert.dom('[data-test-meal-dialog]').exists();
    assert
      .dom('[data-test-meal-refusal]')
      .hasText("Maruf doesn't live in the home on 20 Nov.");
  });

  test("a cell in a session locked for the one looking doesn't open", async function (assert) {
    // GIVEN Maruf (member) sees November on 21 Nov; lunch today was
    //       confirmed, so it is locked for him
    // WHEN  the grid is rendered
    // THEN  his lunch today can't be opened; his lunch tomorrow still can
    const lockedToday = mealMonth({
      members: [gridMember(MARUF_ID, 'Maruf', novemberDays(21))],
      days: [
        sessionDay(LUNCH_ID, '2026-11-21', {
          confirmed_by: 'Rabbi Hasan',
          confirmed_at: '2026-11-21T14:10:00+06:00',
          locked: true,
        }),
      ],
    });

    await render(<template><MealGrid @grid={{lockedToday}} /></template>);

    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-21"]`)
      .doesNotMatchSelector('button');
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-22"]`)
      .matchesSelector('button');
  });

  test("a session closed today for the viewer doesn't open", async function (assert) {
    // GIVEN Maruf (member) sees November at 12:30 on 21 Nov; his open day is
    //       today, and Lunch has closed today for him
    // WHEN  the grid is rendered
    // THEN  his lunch today is text; his dinner today opens
    const lunchClosed = mealMonth({
      sessions: [
        { id: LUNCH_ID, name: 'Lunch', is_on: true, closed_today: true },
        { id: DINNER_ID, name: 'Dinner', is_on: true, closed_today: false },
      ],
      members: [gridMember(MARUF_ID, 'Maruf', ['2026-11-21'])],
    });

    await render(<template><MealGrid @grid={{lunchClosed}} /></template>);

    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-21"]`)
      .doesNotMatchSelector('button');
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${DINNER_ID}:2026-11-21"]`)
      .matchesSelector('button');
  });
});

module(
  'Integration | Component | meals/meal-grid | home guests',
  function (hooks) {
    setupRenderingTest(hooks);
    setupMsw(hooks);

    test('the home guests popup sends one save with only the sessions changed, and closes', async function (assert) {
      // GIVEN a manager's November grid with Breakfast, Lunch and Dinner;
      //       1 home guest at dinner today
      // WHEN  they open today's Home guests, press + on lunch and on dinner,
      //       and save
      // THEN  one save is sent with lunch 1 and dinner 2 (breakfast didn't
      //       change, so it isn't sent), and the popup closes
      const sent: MealDayFields[] = [];
      worker.use(
        saveHomeGuestsApi(
          {
            cook_for: '2',
            cook_for_total: '3',
            day_home_guests: 3,
            home_guests_total: 3,
          },
          sent,
        ),
      );
      const grid = mealMonth({
        sessions: [
          {
            id: BREAKFAST_ID,
            name: 'Breakfast',
            is_on: true,
            closed_today: false,
          },
          { id: LUNCH_ID, name: 'Lunch', is_on: true, closed_today: false },
          { id: DINNER_ID, name: 'Dinner', is_on: true, closed_today: false },
        ],
        days: [sessionDay(DINNER_ID, '2026-11-21', { home_guests: 1 })],
      });
      await render(
        <template><MealGrid @grid={{grid}} @canManage={{true}} /></template>,
      );

      await click('[data-test-home-guests="2026-11-21"]');
      await click(
        `[data-test-home-guests-dialog] [data-test-more="${LUNCH_ID}"]`,
      );
      await click(
        `[data-test-home-guests-dialog] [data-test-more="${DINNER_ID}"]`,
      );
      await click('[data-test-home-guests-save]');

      assert.deepEqual(sent, [
        {
          served_on: '2026-11-21',
          sessions: [
            { meal_session_id: LUNCH_ID, home_guests: 1 },
            { meal_session_id: DINNER_ID, home_guests: 2 },
          ],
        },
      ]);
      assert.dom('[data-test-home-guests-dialog]').doesNotExist();
    });

    test("a refused home guests save shows the API's message and stays open", async function (assert) {
      // GIVEN a manager's November grid; the API refuses the save because
      //       dinner is off
      // WHEN  they open today's Home guests, press + on dinner, and save
      // THEN  the popup stays open and shows the API's message
      worker.use(refuseHomeGuestsApi(400, 'Dinner is off in this home.'));
      const grid = mealMonth();
      await render(
        <template><MealGrid @grid={{grid}} @canManage={{true}} /></template>,
      );
      await click('[data-test-home-guests="2026-11-21"]');
      await click(
        `[data-test-home-guests-dialog] [data-test-more="${DINNER_ID}"]`,
      );

      await click('[data-test-home-guests-save]');

      assert.dom('[data-test-home-guests-dialog]').exists();
      assert
        .dom('[data-test-home-guests-refusal]')
        .hasText('Dinner is off in this home.');
    });

    test('Save with nothing changed sends nothing and closes', async function (assert) {
      // GIVEN a manager's November grid; 1 home guest at dinner today
      // WHEN  they open today's Home guests and save without a change
      // THEN  nothing is sent, and the popup closes
      const sent: MealDayFields[] = [];
      worker.use(
        saveHomeGuestsApi(
          {
            cook_for: '1',
            cook_for_total: '1',
            day_home_guests: 1,
            home_guests_total: 1,
          },
          sent,
        ),
      );
      const grid = mealMonth({
        days: [sessionDay(DINNER_ID, '2026-11-21', { home_guests: 1 })],
      });
      await render(
        <template><MealGrid @grid={{grid}} @canManage={{true}} /></template>,
      );

      await click('[data-test-home-guests="2026-11-21"]');
      await click('[data-test-home-guests-save]');

      assert.deepEqual(sent, []);
      assert.dom('[data-test-home-guests-dialog]').doesNotExist();
    });
  },
);

module(
  'Integration | Component | meals/meal-grid | confirmed',
  function (hooks) {
    setupRenderingTest(hooks);
    setupMsw(hooks);

    /** Lunch today (21 Nov) is confirmed; everything else waits. */
    const lunchConfirmedToday = mealMonth({
      days: [
        sessionDay(LUNCH_ID, '2026-11-21', {
          confirmed_by: 'Rabbi Hasan',
          confirmed_at: '2026-11-21T14:10:00+06:00',
        }),
      ],
    });

    test('shows which sessions of a day are confirmed or waiting, and nothing on later days', async function (assert) {
      // GIVEN lunch today (21 Nov) is confirmed, dinner waits
      // WHEN  a member sees the grid
      // THEN  today reads "✓ Lunch · Dinner waiting", 22 Nov is empty, and
      //       there are no Confirm buttons
      await render(
        <template><MealGrid @grid={{lunchConfirmedToday}} /></template>,
      );

      assert
        .dom('[data-test-confirmed="2026-11-21"]')
        .hasText('✓ Lunch · Dinner waiting');
      assert.dom('[data-test-confirmed="2026-11-22"]').hasText('');
      assert.dom('[data-test-confirm]').doesNotExist();
    });

    test('a manager confirms a waiting session of today or an earlier day from the column', async function (assert) {
      // GIVEN lunch today (21 Nov) is confirmed; the rest waits
      // WHEN  a manager sees the grid and presses Confirm lunch on 20 Nov
      // THEN  20 Nov has Confirm lunch and Confirm dinner, today Confirm
      //       dinner only, 22 Nov none; lunch on 20 Nov is confirmed
      const sent: ConfirmFields[] = [];
      worker.use(
        confirmMealsApi({ days: [], billable: [], billable_meals: '0' }, sent),
      );
      await render(
        <template>
          <MealGrid @grid={{lunchConfirmedToday}} @canManage={{true}} />
        </template>,
      );

      assert
        .dom(`[data-test-confirm="${LUNCH_ID}:2026-11-20"]`)
        .hasText('Confirm lunch');
      assert.dom(`[data-test-confirm="${DINNER_ID}:2026-11-20"]`).exists();
      assert.dom(`[data-test-confirm="${LUNCH_ID}:2026-11-21"]`).doesNotExist();
      assert.dom(`[data-test-confirm="${DINNER_ID}:2026-11-21"]`).exists();
      assert
        .dom('[data-test-confirmed="2026-11-22"] [data-test-confirm]')
        .doesNotExist();

      await click(`[data-test-confirm="${LUNCH_ID}:2026-11-20"]`);

      assert.deepEqual(sent, [
        { served_on: '2026-11-20', meal_session_ids: [LUNCH_ID] },
      ]);
    });
  },
);

/**
 * November as Maruf (member) sees it at 12:30 pm on 21 Nov: his day today
 * opens, but Lunch has closed for him; Rabbi's days don't open.
 */
const marufAfterLunch = mealMonth({
  members: [
    gridMember(MARUF_ID, 'Maruf', ['2026-11-21']),
    gridMember(RABBI_ID, 'Rabbi Hasan', []),
  ],
  sessions: [
    { id: LUNCH_ID, name: 'Lunch', is_on: true, closed_today: true },
    { id: DINNER_ID, name: 'Dinner', is_on: true, closed_today: false },
  ],
});

module('Integration | Component | meals/meal-grid | asking', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("a member's own earlier day and today's closed lunch open Ask to change for that date", async function (assert) {
    // GIVEN Maruf (member) sees November at 12:30 pm on 21 Nov
    // WHEN  he clicks his 20 Nov lunch, presses + Own and Send; then his
    //       lunch today
    // THEN  one request for 20 Nov lunch is sent and the popup closes;
    //       today's lunch opens Ask to change too
    const sent: ChangeRequestFields[] = [];
    worker.use(askChangeApi(sent));
    await render(
      <template>
        <MealGrid @grid={{marufAfterLunch}} @askerId={{MARUF_ID}} />
      </template>,
    );

    await click(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`);
    assert.dom('[data-test-ask-dialog]').includesText('Ask to change lunch');
    await click('[data-test-ask-dialog] [data-test-more="own"]');
    await click('[data-test-ask-send]');

    assert.deepEqual(sent, [
      {
        meal_session_id: LUNCH_ID,
        served_on: '2026-11-20',
        own: '0.5',
        guests: '0',
      },
    ]);
    assert.dom('[data-test-ask-dialog]').doesNotExist();

    await click(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-21"]`);

    assert.dom('[data-test-ask-dialog]').exists();
  });

  test("other members' cells, later days, days outside the stay, a session that is off and the owner's view don't ask", async function (assert) {
    // GIVEN Maruf lives in the home from 5 Nov; lunch is on, dinner off
    // WHEN  the grid is rendered for him, then without an asker (as the
    //       owner and managers see it)
    // THEN  only his own lunch on an earlier day of his stay asks: not
    //       Rabbi's, not 22 Nov, not 4 Nov, not dinner; with no asker none
    const fromFifth = mealMonth({
      members: [
        gridMember(MARUF_ID, 'Maruf', ['2026-11-21'], novemberDays(5)),
        gridMember(RABBI_ID, 'Rabbi Hasan', []),
      ],
      sessions: [
        { id: LUNCH_ID, name: 'Lunch', is_on: true, closed_today: false },
        { id: DINNER_ID, name: 'Dinner', is_on: false, closed_today: false },
      ],
    });
    const cell = (member: string, session: string, day: string) =>
      `[data-test-cell="${member}:${session}:${day}"]`;

    await render(
      <template>
        <MealGrid @grid={{fromFifth}} @askerId={{MARUF_ID}} />
      </template>,
    );

    assert
      .dom(cell(MARUF_ID, LUNCH_ID, '2026-11-20'))
      .matchesSelector('button');
    for (const notAsking of [
      cell(RABBI_ID, LUNCH_ID, '2026-11-20'),
      cell(MARUF_ID, LUNCH_ID, '2026-11-22'),
      cell(MARUF_ID, LUNCH_ID, '2026-11-04'),
      cell(MARUF_ID, DINNER_ID, '2026-11-20'),
    ]) {
      assert.dom(notAsking).doesNotMatchSelector('button');
    }

    await render(<template><MealGrid @grid={{fromFifth}} /></template>);

    assert
      .dom(cell(MARUF_ID, LUNCH_ID, '2026-11-20'))
      .doesNotMatchSelector('button');
  });

  test('a cell with my open request reads "Asked" and doesn\'t open', async function (assert) {
    // GIVEN Maruf asked to change his 20 Nov lunch; it waits
    // WHEN  the grid is rendered for him
    // THEN  his 20 Nov lunch reads "0 Asked" and doesn't open; 19 Nov
    //       still asks
    const asked = [changeRequest({ served_on: '2026-11-20' })];

    await render(
      <template>
        <MealGrid
          @grid={{marufAfterLunch}}
          @askerId={{MARUF_ID}}
          @requests={{asked}}
        />
      </template>,
    );

    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-20"]`)
      .hasText('0 Asked')
      .doesNotMatchSelector('button');
    assert
      .dom(`[data-test-cell="${MARUF_ID}:${LUNCH_ID}:2026-11-19"]`)
      .matchesSelector('button');
  });
});
