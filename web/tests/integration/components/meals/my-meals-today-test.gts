import { module, test } from 'qunit';
import { click, fillIn, render, settled } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  BREAKFAST_ID,
  DINNER_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  addAwayApi,
  askChangeApi,
  awayChanged,
  awayDay,
  awayDaysApi,
  planMealsApi,
  plannedMealsApi,
  undoMealsApi,
  refuseMealsApi,
  saveMealsApi,
  todaySession,
  todayMember,
  todaysMeals,
  type ChangeRequestFields,
  type MealEntryFields,
  type MealPlanFields,
  type TodaySession,
  type TodaysMeals,
  type MealUndoFields,
} from 'colivo-web/tests/helpers/meals';
import MyMealsToday from 'colivo-web/components/meals/my-meals-today';
import TodaysMealsCard from 'colivo-web/components/meals/todays-meals';
import { requestLog } from 'colivo-web/tests/helpers/requests';

const ALREADY_ASKED =
  'You already asked to change lunch on 21 Nov 2026. Wait for the owner or a manager.';

/** Maruf's day with these sessions, and no meals. */
function marufDay(sessions: TodaySession[]): TodaysMeals {
  const maruf = todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0');
  maruf.meals = sessions.map((session) => ({
    meal_session_id: session.id,
    own: '0.0',
    guests: '0.0',
    sure: false,
    is_default: false,
  }));
  return todaysMeals({
    sessions,
    members: [maruf],
    my_membership_id: MARUF_ID,
  });
}

/**
 * Today (21 Nov) as Maruf sees it, his lunch and dinner as given: `[own,
 * marked]`; with `sessions`, its other sessions too, his meals 0 in them.
 */
function marufAnswers(
  lunch: [string, boolean],
  dinner: [string, boolean],
  sessions?: TodaySession[],
): TodaysMeals {
  const day = marufDay(
    sessions ?? [
      todaySession(LUNCH_ID, 'Lunch', '1'),
      todaySession(DINNER_ID, 'Dinner', '1'),
    ],
  );
  const [maruf] = day.members;
  for (const [id, [own, sure]] of [
    [LUNCH_ID, lunch],
    [DINNER_ID, dinner],
  ] as const) {
    const meal = maruf!.meals.find((each) => each.meal_session_id === id)!;
    Object.assign(meal, { own, sure });
  }
  return day;
}

/** Today (21 Nov) as Maruf sees it: no lunch, dinner 1. */
const marufsDay = todaysMeals({
  members: [
    todayMember(MARUF_ID, 'Maruf', ['0.0', '0.0'], ['1.0', '0.0'], '1.0'),
    todayMember(RABBI_ID, 'Rabbi Hasan', ['1.0', '0.0'], ['1.0', '0.0'], '2.0'),
  ],
  my_membership_id: MARUF_ID,
});

module('Integration | Component | meals/my-meals-today', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('tapping + twice on lunch saves once, with own 1', async function (assert) {
    // GIVEN Maruf lives here; his lunch today is 0
    // WHEN  he taps + on lunch twice, quickly
    // THEN  one save is sent, with own 1, and his lunch shows 1
    const sent: MealEntryFields[] = [];
    worker.use(
      saveMealsApi(
        { member_total: '2.0', cook_for: '2.0', cook_for_total: '4.0' },
        sent,
      ),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = marufsDay;
    await render(<template><MyMealsToday /></template>);

    await Promise.all([
      click(`[data-test-more="${LUNCH_ID}"]`),
      click(`[data-test-more="${LUNCH_ID}"]`),
    ]);

    assert.deepEqual(sent, [
      {
        membership_id: MARUF_ID,
        meal_session_id: LUNCH_ID,
        served_on: '2026-11-21',
        own: '1',
        guests: '0.0',
      },
    ]);
    assert.dom(`[data-test-count="${LUNCH_ID}"]`).hasText('1');
  });

  test('tapping own + and Guests + on one lunch saves once, with both counts', async function (assert) {
    // GIVEN Maruf's lunch today is 1, with no guests
    // WHEN  he taps + on his own lunch, then + on lunch's Guests, quickly
    // THEN  one save is sent, with own 1.5 and guests 0.5
    const sent: MealEntryFields[] = [];
    worker.use(
      saveMealsApi(
        { member_total: '2.0', cook_for: '2.0', cook_for_total: '3.0' },
        sent,
      ),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = todaysMeals({
      members: [
        todayMember(MARUF_ID, 'Maruf', ['1.0', '0.0'], ['0.0', '0.0'], '1.0'),
      ],
      my_membership_id: MARUF_ID,
    });
    await render(<template><MyMealsToday /></template>);

    await Promise.all([
      click(`[data-test-more="${LUNCH_ID}"]`),
      click(`[data-test-more="guests:${LUNCH_ID}"]`),
    ]);

    assert.deepEqual(
      sent.map(({ meal_session_id, own, guests }) => [
        meal_session_id,
        own,
        guests,
      ]),
      [[LUNCH_ID, '1.5', '0.5']],
    );
  });

  test('a locked session has no Guests stepper', async function (assert) {
    // GIVEN Rabbi confirmed lunch today, so it is locked for Maruf; dinner
    //       is open
    // WHEN  Maruf sees My meals today
    // THEN  only dinner has a Guests stepper
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const meals = this.owner.lookup('service:meals');
    meals.today = {
      ...marufsDay,
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '1', {
          confirmed_by: 'Rabbi Hasan',
          locked: true,
        }),
        todaySession(DINNER_ID, 'Dinner', '2'),
      ],
    };

    await render(<template><MyMealsToday /></template>);

    assert.dom(`[data-test-count="guests:${LUNCH_ID}"]`).doesNotExist();
    assert.dom(`[data-test-count="guests:${DINNER_ID}"]`).exists();
  });

  test("a refused save shows the API's message and puts the old count back", async function (assert) {
    // GIVEN Maruf's lunch today is 0; the API refuses the save
    // WHEN  he taps + on lunch
    // THEN  the API's message shows, and his lunch is 0 again
    const ended =
      'This day has ended. Ask the owner or a manager to change it.';
    worker.use(refuseMealsApi(400, ended));
    const meals = this.owner.lookup('service:meals');
    meals.today = marufsDay;
    await render(<template><MyMealsToday /></template>);

    await click(`[data-test-more="${LUNCH_ID}"]`);

    assert.dom('[data-test-meals-refusal]').hasText(ended);
    assert.dom(`[data-test-count="${LUNCH_ID}"]`).hasText('0');
  });

  test('a session locked for me shows confirmed, its stepper is off, and the sentence says why', async function (assert) {
    // GIVEN Rabbi confirmed lunch today, so it is locked for Maruf; dinner
    //       waits
    // WHEN  Maruf sees My meals today
    // THEN  lunch reads "Lunch · confirmed, locked" with its − and + off;
    //       dinner can still change; the sentence names who confirmed lunch
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const meals = this.owner.lookup('service:meals');
    meals.today = {
      ...marufsDay,
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '1', {
          confirmed_by: 'Rabbi Hasan',
          confirmed_at: '2026-11-21T14:10:00+06:00',
          locked: true,
        }),
        todaySession(DINNER_ID, 'Dinner', '2'),
      ],
    };

    await render(<template><MyMealsToday /></template>);

    assert
      .dom(`[data-test-my-session="${LUNCH_ID}"]`)
      .hasText('Lunch · confirmed, locked');
    assert.dom(`[data-test-more="${LUNCH_ID}"]`).isDisabled();
    assert.dom(`[data-test-less="${LUNCH_ID}"]`).isDisabled();
    assert.dom(`[data-test-more="${DINNER_ID}"]`).isNotDisabled();
    assert
      .dom('[data-test-my-meals-note]')
      .hasText(
        'Lunch was confirmed by Rabbi, so only the owner or a manager can change it now. You can change dinner until it closes or is confirmed. Bringing a guest? Ask to change.',
      );
  });

  test('a closed session reads closed, its stepper is off, and the sentence says when it closed', async function (assert) {
    // GIVEN it is past 12:00, so lunch has closed for Maruf; nobody has
    //       confirmed it; dinner is open
    // WHEN  Maruf sees My meals today
    // THEN  lunch reads "Lunch · closed, locked" with its − and + off, and
    //       the sentence says when lunch closed and that dinner can change
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const meals = this.owner.lookup('service:meals');
    meals.today = {
      ...marufsDay,
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '1', { locked: true }),
        todaySession(DINNER_ID, 'Dinner', '2'),
      ],
    };

    await render(<template><MyMealsToday /></template>);

    assert
      .dom(`[data-test-my-session="${LUNCH_ID}"]`)
      .hasText('Lunch · closed, locked');
    assert.dom(`[data-test-more="${LUNCH_ID}"]`).isDisabled();
    assert.dom(`[data-test-less="${LUNCH_ID}"]`).isDisabled();
    assert
      .dom('[data-test-my-meals-note]')
      .hasText(
        'Lunch closed at 12:00 pm. Ask the owner or a manager to change it. You can change dinner until it closes or is confirmed. Bringing a guest? Ask to change.',
      );
  });

  test('each session shows when it closes', async function (assert) {
    // GIVEN Lunch closes at 12:00 and Dinner at 6:00 pm, neither locked
    // WHEN  Maruf sees My meals today
    // THEN  they read "Lunch · closes 12:00 pm" and "Dinner · closes 6:00 pm"
    const meals = this.owner.lookup('service:meals');
    meals.today = marufsDay;

    await render(<template><MyMealsToday /></template>);

    assert
      .dom(`[data-test-my-session="${LUNCH_ID}"]`)
      .hasText('Lunch · closes 12:00 pm');
    assert
      .dom(`[data-test-my-session="${DINNER_ID}"]`)
      .hasText('Dinner · closes 6:00 pm');
  });

  test('tapping + three times on a lunch of 1 saves own 2.5', async function (assert) {
    // GIVEN Maruf's lunch today is 1
    // WHEN  he taps + on lunch three times, quickly
    // THEN  one save is sent, with own 2.5
    const sent: MealEntryFields[] = [];
    worker.use(
      saveMealsApi(
        { member_total: '3.5', cook_for: '3.5', cook_for_total: '4.5' },
        sent,
      ),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = {
      ...marufsDay,
      members: [
        todayMember(MARUF_ID, 'Maruf', ['1.0', '0.0'], ['1.0', '0.0'], '2.0'),
      ],
    };
    await render(<template><MyMealsToday /></template>);

    await Promise.all(
      [1, 2, 3].map(() => click(`[data-test-more="${LUNCH_ID}"]`)),
    );

    assert.deepEqual(
      sent.map(({ own }) => own),
      ['2.5'],
    );
  });

  test('tapping + on a lunch of 10 keeps 10 and sends no save', async function (assert) {
    // GIVEN Maruf's lunch today is 10, the most
    // WHEN  he taps + on lunch
    // THEN  his lunch still shows 10, and nothing is saved
    const sent: MealEntryFields[] = [];
    worker.use(
      saveMealsApi(
        { member_total: '11.0', cook_for: '10.0', cook_for_total: '11.0' },
        sent,
      ),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = {
      ...marufsDay,
      members: [
        todayMember(MARUF_ID, 'Maruf', ['10.0', '0.0'], ['1.0', '0.0'], '11.0'),
      ],
    };
    await render(<template><MyMealsToday /></template>);

    await click(`[data-test-more="${LUNCH_ID}"]`);

    assert.dom(`[data-test-count="${LUNCH_ID}"]`).hasText('10');
    assert.deepEqual(sent, []);
  });

  test('a locked lunch offers Ask to change, which sends one request', async function (assert) {
    // GIVEN at 12:30 pm Maruf's lunch (1) is locked; his dinner is open
    // WHEN  he presses Ask to change on lunch, + twice on Own, and Send
    // THEN  dinner offers no Ask to change; one request is sent with own 2
    //       and his guests as they are, the popup closes, and lunch reads
    //       "Asked · waiting"
    const sent: ChangeRequestFields[] = [];
    worker.use(askChangeApi(sent));
    const meals = this.owner.lookup('service:meals');
    meals.today = {
      ...marufsDay,
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '2', { locked: true }),
        todaySession(DINNER_ID, 'Dinner', '2'),
      ],
      members: [
        todayMember(MARUF_ID, 'Maruf', ['1.0', '0.0'], ['1.0', '0.0'], '2.0'),
      ],
    };
    await render(<template><MyMealsToday /></template>);

    assert.dom(`[data-test-ask-change="${DINNER_ID}"]`).doesNotExist();
    await click(`[data-test-ask-change="${LUNCH_ID}"]`);
    await click('[data-test-ask-dialog] [data-test-more="own"]');
    await click('[data-test-ask-dialog] [data-test-more="own"]');
    await click('[data-test-ask-send]');

    assert.deepEqual(sent, [
      {
        meal_session_id: LUNCH_ID,
        served_on: '2026-11-21',
        own: '2',
        guests: '0.0',
      },
    ]);
    assert.dom('[data-test-ask-dialog]').doesNotExist();
    assert
      .dom(`[data-test-my-request="${LUNCH_ID}"]`)
      .hasText('Asked · waiting');
  });

  test('a refused request shows why and keeps the popup open', async function (assert) {
    // GIVEN Maruf's lunch is locked; he already asked to change it, but
    //       this page doesn't know yet
    // WHEN  he asks again and Send is refused (400)
    // THEN  the popup stays open and shows the API's message
    worker.use(
      http.post('*/api/v1/meal-change-requests', () =>
        HttpResponse.json(
          {
            success: false,
            message: ALREADY_ASKED,
            errors: [ALREADY_ASKED],
          },
          { status: 400 },
        ),
      ),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = {
      ...marufsDay,
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '2', { locked: true }),
        todaySession(DINNER_ID, 'Dinner', '2'),
      ],
    };
    await render(<template><MyMealsToday /></template>);

    await click(`[data-test-ask-change="${LUNCH_ID}"]`);
    await click('[data-test-ask-send]');

    assert.dom('[data-test-ask-dialog]').exists();
    assert.dom('[data-test-ask-refusal]').hasText(ALREADY_ASKED);
  });

  test('a decided request shows Approved or Declined, with Ask to change to ask again', async function (assert) {
    // GIVEN Maruf's lunch is locked and his request about it was approved,
    //       or declined
    // WHEN  he sees My meals today
    // THEN  lunch reads "Approved" or "Declined", with Ask to change to ask
    //       again either way (B92)
    const meals = this.owner.lookup('service:meals');
    const cases = [
      { my_request: 'approved', text: 'Approved' },
      { my_request: 'declined', text: 'Declined' },
    ] as const;
    for (const { my_request, text } of cases) {
      meals.today = {
        ...marufsDay,
        sessions: [
          todaySession(LUNCH_ID, 'Lunch', '2', { locked: true, my_request }),
          todaySession(DINNER_ID, 'Dinner', '2'),
        ],
      };
      await render(<template><MyMealsToday /></template>);

      assert.dom(`[data-test-my-request="${LUNCH_ID}"]`).hasText(text);
      assert.dom(`[data-test-ask-change="${LUNCH_ID}"]`).exists(my_request);
    }
  });

  test("I'm eating on an open lunch of 0 plans it with no count and shows the answer", async function (assert) {
    // GIVEN Maruf's lunch (0) is open; his dinner is locked
    // WHEN  he presses "✓ I'm eating" on lunch
    // THEN  dinner has none; one plan is sent for lunch today with no
    //       count (the API fills his default), and lunch shows the answer's
    //       1 with ✓ pressed
    const sent: MealPlanFields[] = [];
    const eating = todayMember(
      MARUF_ID,
      'Maruf',
      ['1.0', '0.0'],
      ['1.0', '0.0'],
      '2.0',
    );
    eating.meals[0]!.sure = true;
    const sessions = [
      todaySession(LUNCH_ID, 'Lunch', '1'),
      todaySession(DINNER_ID, 'Dinner', '2', { locked: true }),
    ];
    worker.use(
      planMealsApi(
        [
          todaysMeals({
            sessions,
            members: [eating],
            my_membership_id: MARUF_ID,
          }),
        ],
        sent,
      ),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = { ...marufsDay, sessions };
    await render(<template><MyMealsToday /></template>);

    assert.dom(`[data-test-sure="${DINNER_ID}"]`).doesNotExist();
    await click(`[data-test-sure="${LUNCH_ID}"]`);

    assert.deepEqual(sent, [
      {
        served_on: '2026-11-21',
        eating: true,
        sessions: [{ meal_session_id: LUNCH_ID }],
      },
    ]);
    assert.dom(`[data-test-count="${LUNCH_ID}"]`).hasText('1');
    assert
      .dom(`[data-test-sure="${LUNCH_ID}"]`)
      .hasText("✓ I'm eating")
      .hasAria('pressed', 'true');
  });

  test("I'm eating on a lunch of 2 sends its count", async function (assert) {
    // GIVEN Maruf's lunch today is 2, unmarked
    // WHEN  he presses "✓ I'm eating" on lunch
    // THEN  the plan sends own 2.0, the count shown
    const sent: MealPlanFields[] = [];
    const maruf = todayMember(
      MARUF_ID,
      'Maruf',
      ['2.0', '0.0'],
      ['0.0', '0.0'],
      '2.0',
    );
    const day = todaysMeals({ members: [maruf], my_membership_id: MARUF_ID });
    worker.use(planMealsApi([day], sent));
    const meals = this.owner.lookup('service:meals');
    meals.today = day;
    await render(<template><MyMealsToday /></template>);

    await click(`[data-test-sure="${LUNCH_ID}"]`);

    assert.deepEqual(sent[0]?.sessions, [
      { meal_session_id: LUNCH_ID, own: '2.0' },
    ]);
  });

  test("a refused plan shows the API's message", async function (assert) {
    // GIVEN Maruf's lunch is open; the API refuses the plan
    // WHEN  he presses "✓ I'm eating" on lunch
    // THEN  the API's message shows
    const message = 'Meal session not found.';
    worker.use(
      http.post('*/api/v1/meal-entries/plan', () =>
        HttpResponse.json(
          { success: false, message, errors: [message] },
          { status: 404 },
        ),
      ),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = marufsDay;
    await render(<template><MyMealsToday /></template>);

    await click(`[data-test-sure="${LUNCH_ID}"]`);

    assert.dom('[data-test-meals-refusal]').hasText(message);
  });

  test('Not eating on lunch plans 0 and shows it with ✗ pressed', async function (assert) {
    // GIVEN Maruf's lunch today is 1, open
    // WHEN  he presses "✗ Not eating" on lunch
    // THEN  one plan is sent for lunch today, not eating; lunch shows the
    //       answer's 0 with ✗ pressed
    const sent: MealPlanFields[] = [];
    const notEating = todayMember(
      MARUF_ID,
      'Maruf',
      ['0.0', '0.0'],
      ['1.0', '0.0'],
      '1.0',
    );
    notEating.meals[0]!.sure = true;
    worker.use(
      planMealsApi(
        [todaysMeals({ members: [notEating], my_membership_id: MARUF_ID })],
        sent,
      ),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = marufsDay;
    await render(<template><MyMealsToday /></template>);

    await click(`[data-test-not-eating="${LUNCH_ID}"]`);

    assert.deepEqual(sent, [
      {
        served_on: '2026-11-21',
        eating: false,
        sessions: [{ meal_session_id: LUNCH_ID }],
      },
    ]);
    assert.dom(`[data-test-count="${LUNCH_ID}"]`).hasText('0');
    assert
      .dom(`[data-test-not-eating="${LUNCH_ID}"]`)
      .hasText('✗ Not eating')
      .hasAria('pressed', 'true');
    assert.dom(`[data-test-sure="${LUNCH_ID}"]`).hasAria('pressed', 'false');
  });

  test('Eating today on lunch 2 and dinner 0 sends lunch with own 2 and dinner with no count', async function (assert) {
    // GIVEN Maruf's lunch today shows 2 and his dinner 0, neither answered
    // WHEN  he presses "✓ Eating today"
    // THEN  one plan is sent, eating, with lunch at the 2 shown and dinner
    //       with no count (the API fills his default)
    const sent: MealPlanFields[] = [];
    worker.use(
      planMealsApi([marufAnswers(['2.0', true], ['1.0', true])], sent),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = marufAnswers(['2.0', false], ['0.0', false]);
    await render(<template><MyMealsToday /></template>);

    await click('[data-test-eating-today]');

    assert.deepEqual(sent, [
      {
        served_on: '2026-11-21',
        eating: true,
        sessions: [
          { meal_session_id: LUNCH_ID, own: '2.0' },
          { meal_session_id: DINNER_ID },
        ],
      },
    ]);
  });

  test('a today button shows pressed only when every open session has its answer', async function (assert) {
    // GIVEN Maruf answered ✓ for lunch and nothing for dinner; then ✓ for
    //       both; then ✗ for both
    // WHEN  he sees My meals today each time
    // THEN  neither today button is pressed at first; then only Eating
    //       today is; then only Not eating today is
    const meals = this.owner.lookup('service:meals');
    meals.today = marufAnswers(['1.0', true], ['1.0', false]);
    await render(<template><MyMealsToday /></template>);
    const pressed = () =>
      ['eating-today', 'not-eating-today'].map((button) =>
        document
          .querySelector(`[data-test-${button}]`)
          ?.getAttribute('aria-pressed'),
      );

    assert.deepEqual(pressed(), ['false', 'false']);
    meals.today = marufAnswers(['1.0', true], ['1.0', true]);
    await settled();
    assert.deepEqual(pressed(), ['true', 'false']);
    meals.today = marufAnswers(['0.0', true], ['0.0', true]);
    await settled();
    assert.deepEqual(pressed(), ['false', 'true']);
  });

  const onlyChanged: Array<[string, boolean, string]> = [
    // [the button, eating, Maruf's lunch already so]
    ['eating-today', true, '1.0'],
    ['not-eating-today', false, '0.0'],
  ];
  for (const [button, eating, own] of onlyChanged) {
    test(`${button} with lunch already so sends only dinner`, async function (assert) {
      // GIVEN Maruf already answered lunch that way; dinner has no answer
      // WHEN  he presses the today button
      // THEN  one plan is sent, with dinner only
      const sent: MealPlanFields[] = [];
      worker.use(planMealsApi([marufAnswers([own, true], [own, true])], sent));
      const meals = this.owner.lookup('service:meals');
      meals.today = marufAnswers([own, true], ['0.0', false]);
      await render(<template><MyMealsToday /></template>);

      await click(`[data-test-${button}]`);

      assert.deepEqual(
        sent.map((plan) => [plan.eating, plan.sessions]),
        [[eating, [{ meal_session_id: DINNER_ID }]]],
      );
    });
  }

  for (const [button, , own] of onlyChanged) {
    test(`pressing the pressed ${button} sends one undo for every open session`, async function (assert) {
      // GIVEN breakfast has closed; Maruf answered lunch and dinner that way,
      //       so the today button is pressed
      // WHEN  he presses it again
      // THEN  one undo is sent for lunch and dinner, not breakfast
      const sent: MealUndoFields[] = [];
      const sessions = [
        todaySession(BREAKFAST_ID, 'Breakfast', '0', { locked: true }),
        todaySession(LUNCH_ID, 'Lunch', '1'),
        todaySession(DINNER_ID, 'Dinner', '1'),
      ];
      worker.use(
        undoMealsApi(
          [marufAnswers(['1.0', false], ['1.0', false], sessions)],
          sent,
        ),
      );
      const meals = this.owner.lookup('service:meals');
      meals.today = marufAnswers([own, true], [own, true], sessions);
      await render(<template><MyMealsToday /></template>);
      assert.dom(`[data-test-${button}]`).hasAria('pressed', 'true');

      await click(`[data-test-${button}]`);

      assert.deepEqual(sent, [
        { served_on: '2026-11-21', meal_session_ids: [LUNCH_ID, DINNER_ID] },
      ]);
    });
  }

  test('skips from a today button show under the sessions', async function (assert) {
    // GIVEN lunch and dinner look open, but lunch closed meanwhile
    // WHEN  Maruf presses "Not eating today", and the answer saved dinner
    //       and skipped lunch as closed
    // THEN  "Saved 1. Skipped: Lunch, 21 Nov, closed" shows under the
    //       sessions
    worker.use(
      planMealsApi([marufAnswers(['1.0', false], ['0.0', true])], [], {
        saved: 1,
        skipped: [
          {
            membership_id: MARUF_ID,
            meal_session_id: LUNCH_ID,
            served_on: '2026-11-21',
            reason: 'locked',
          },
        ],
      }),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = marufAnswers(['1.0', false], ['1.0', false]);
    await render(<template><MyMealsToday /></template>);

    await click('[data-test-not-eating-today]');

    assert
      .dom('[data-test-meals-refusal]')
      .hasText('Saved 1. Skipped: Lunch, 21 Nov, closed');
  });

  test('Not eating today plans every open session; with none open there is no button', async function (assert) {
    // GIVEN breakfast has closed; lunch and dinner are open
    // WHEN  Maruf presses "Not eating today"; then every session is locked
    // THEN  one plan is sent, not eating, in lunch and dinner only; with
    //       nothing open the button is gone
    const sent: MealPlanFields[] = [];
    const sessions = [
      todaySession(BREAKFAST_ID, 'Breakfast', '0', { locked: true }),
      todaySession(LUNCH_ID, 'Lunch', '1'),
      todaySession(DINNER_ID, 'Dinner', '2'),
    ];
    worker.use(planMealsApi([{ ...marufDay(sessions) }], sent));
    const meals = this.owner.lookup('service:meals');
    meals.today = marufDay(sessions);
    await render(<template><MyMealsToday /></template>);

    await click('[data-test-not-eating-today]');

    assert.deepEqual(sent, [
      {
        served_on: '2026-11-21',
        eating: false,
        sessions: [
          { meal_session_id: LUNCH_ID },
          { meal_session_id: DINNER_ID },
        ],
      },
    ]);
    meals.today = marufDay(
      sessions.map((session) => ({ ...session, locked: true })),
    );
    await settled();
    assert.dom('[data-test-not-eating-today]').doesNotExist();
  });

  const answered: Array<[string, string]> = [
    // [the button pressed, Maruf's lunch]
    ['sure', '1.0'],
    ['not-eating', '0.0'],
  ];
  for (const [button, own] of answered) {
    test(`pressing the pressed ${button} button undoes it, back to the default`, async function (assert) {
      // GIVEN Maruf's lunch today is marked: eating (1) or not eating (0)
      // WHEN  he presses that pressed button again
      // THEN  one undo is sent for lunch today, and lunch shows the
      //       answer's "1 · default" with nothing pressed
      const sent: MealUndoFields[] = [];
      const back = todayMember(
        MARUF_ID,
        'Maruf',
        ['1.0', '0'],
        ['0', '0'],
        '1',
      );
      back.meals[0]!.is_default = true;
      worker.use(
        undoMealsApi(
          [todaysMeals({ members: [back], my_membership_id: MARUF_ID })],
          sent,
        ),
      );
      const maruf = todayMember(
        MARUF_ID,
        'Maruf',
        [own, '0.0'],
        ['0', '0'],
        own,
      );
      maruf.meals[0]!.sure = true;
      const meals = this.owner.lookup('service:meals');
      meals.today = todaysMeals({
        members: [maruf],
        my_membership_id: MARUF_ID,
      });
      await render(<template><MyMealsToday /></template>);
      assert
        .dom(`[data-test-${button}="${LUNCH_ID}"]`)
        .hasAria('pressed', 'true');

      await click(`[data-test-${button}="${LUNCH_ID}"]`);

      assert.deepEqual(sent, [
        { served_on: '2026-11-21', meal_session_ids: [LUNCH_ID] },
      ]);
      assert.dom(`[data-test-count="${LUNCH_ID}"]`).hasText('1');
      assert.dom(`[data-test-my-default="${LUNCH_ID}"]`).hasText('· default');
      assert.dom(`[data-test-sure="${LUNCH_ID}"]`).hasAria('pressed', 'false');
      assert
        .dom(`[data-test-not-eating="${LUNCH_ID}"]`)
        .hasAria('pressed', 'false');
    });
  }

  test('a default count shows "· default" until a count is saved', async function (assert) {
    // GIVEN Maruf's lunch today is his default 1; his dinner 1 was set
    // WHEN  he sees My meals today, then taps + on lunch
    // THEN  lunch reads "1 · default" and dinner just 1; after the save,
    //       lunch reads 1.5, no longer a default
    worker.use(
      saveMealsApi({
        member_total: '2.5',
        cook_for: '1.5',
        cook_for_total: '2.5',
      }),
    );
    const maruf = todayMember(
      MARUF_ID,
      'Maruf',
      ['1.0', '0.0'],
      ['1.0', '0.0'],
      '2.0',
    );
    maruf.meals[0]!.is_default = true;
    const meals = this.owner.lookup('service:meals');
    meals.today = todaysMeals({ members: [maruf], my_membership_id: MARUF_ID });
    await render(<template><MyMealsToday /></template>);

    assert.dom(`[data-test-count="${LUNCH_ID}"]`).hasText('1');
    assert.dom(`[data-test-my-default="${LUNCH_ID}"]`).hasText('· default');
    assert.dom(`[data-test-my-default="${DINNER_ID}"]`).doesNotExist();
    await click(`[data-test-more="${LUNCH_ID}"]`);

    assert.dom(`[data-test-count="${LUNCH_ID}"]`).hasText('1.5');
    assert.dom(`[data-test-my-default="${LUNCH_ID}"]`).doesNotExist();
  });

  test("I'm away… beside Plan days opens the away popup", async function (assert) {
    // GIVEN Maruf lives here, with no away days
    // WHEN  he presses I'm away…
    // THEN  the away popup opens
    worker.use(awayDaysApi([]));
    const meals = this.owner.lookup('service:meals');
    meals.today = marufsDay;
    await render(<template><MyMealsToday /></template>);

    await click('[data-test-away-days]');

    assert.dom('[data-test-away-days]').hasText("I'm away…");
    assert.dom('[data-test-away-dialog]').exists();
  });

  test('saving away days from today shows them on Home from the answer', async function (assert) {
    // GIVEN Maruf and Rabbi eat lunch and dinner today; nobody is away
    // WHEN  Maruf says he's away from today to 23 Nov
    // THEN  Today's meals says "Away: Maruf, 21–23 Nov" and his total
    //       reads 0, from the answer: today's meals aren't read again
    const log = requestLog();
    const away = todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0');
    away.meals = away.meals.map((meal) => ({ ...meal, sure: true }));
    const after = todaysMeals({
      members: [away, marufsDay.members[1]!],
      my_membership_id: MARUF_ID,
    });
    worker.use(
      log.handler,
      awayDaysApi([]),
      addAwayApi(
        awayChanged(awayDay('away-1', '2026-11-21', '2026-11-23'), after),
      ),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = marufsDay;
    await render(
      <template>
        <MyMealsToday />
        {{#if meals.today}}
          <TodaysMealsCard @today={{meals.today}} />
        {{/if}}
      </template>,
    );

    await click('[data-test-away-days]');
    await fillIn('[data-test-away-to]', '2026-11-23');
    await click('[data-test-away-save]');

    assert.deepEqual(await log.sent(), ['GET away-days', 'POST away-days']);
    assert.dom('[data-test-away-today]').hasText('Away: Maruf, 21–23 Nov');
    assert.dom(`[data-test-member-total="${MARUF_ID}"]`).hasText('0');
  });

  test("when I'm away today my meals say so instead of the steppers", async function (assert) {
    // GIVEN Maruf is away today, until 23 Nov
    // WHEN  My meals today is rendered
    // THEN  it says "You're away until 23 Nov. Shorten your away days
    //       first."; no stepper, ✓ or ✗; I'm away… is still there
    const meals = this.owner.lookup('service:meals');
    meals.today = {
      ...marufsDay,
      members: marufsDay.members.map((member) =>
        member.membership_id === MARUF_ID
          ? { ...member, away_until: '2026-11-23' }
          : member,
      ),
    };

    await render(<template><MyMealsToday /></template>);

    assert
      .dom('[data-test-my-away]')
      .hasText("You're away until 23 Nov. Shorten your away days first.");
    assert.dom(`[data-test-more="${LUNCH_ID}"]`).doesNotExist();
    assert.dom(`[data-test-sure="${LUNCH_ID}"]`).doesNotExist();
    assert.dom('[data-test-not-eating-today]').doesNotExist();
    assert.dom('[data-test-away-days]').exists();
  });

  test("I'm away… says until when while I'm away today", async function (assert) {
    // GIVEN Maruf is away today until 23 Nov, or isn't away
    // WHEN  My meals today is rendered
    // THEN  the button reads "I'm away · until 23 Nov", or "I'm away…"
    const meals = this.owner.lookup('service:meals');
    const cases: Array<[string | null, string]> = [
      ['2026-11-23', "I'm away · until 23 Nov"],
      [null, "I'm away…"],
    ];
    for (const [awayUntil, text] of cases) {
      meals.today = {
        ...marufsDay,
        members: marufsDay.members.map((member) =>
          member.membership_id === MARUF_ID
            ? { ...member, away_until: awayUntil }
            : member,
        ),
      };

      await render(<template><MyMealsToday /></template>);

      assert.dom('[data-test-away-days]').hasText(text);
    }
  });

  test('Plan days… says my last planned day', async function (assert) {
    // GIVEN Maruf's last planned day is 25 Nov, or he has none
    // WHEN  My meals today is rendered
    // THEN  the button reads "Plan days · until 25 Nov", or "Plan days…"
    const meals = this.owner.lookup('service:meals');
    const cases: Array<[string | null, string]> = [
      ['2026-11-25', 'Plan days · until 25 Nov'],
      [null, 'Plan days…'],
    ];
    for (const [plannedUntil, text] of cases) {
      meals.today = { ...marufsDay, my_planned_until: plannedUntil };

      await render(<template><MyMealsToday /></template>);

      assert.dom('[data-test-plan-days]').hasText(text);
    }
  });

  test("after a Plan days save, Plan days… says the answer's last planned day", async function (assert) {
    // GIVEN Maruf has no planned day
    // WHEN  he plans Not eating for the next 3 days and saves
    // THEN  the button reads "Plan days · until 23 Nov", from the answer:
    //       today's meals aren't read again
    const log = requestLog();
    worker.use(
      log.handler,
      plannedMealsApi(),
      planMealsApi([marufsDay], [], { my_planned_until: '2026-11-23' }),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = marufsDay;
    await render(<template><MyMealsToday /></template>);

    await click('[data-test-plan-days]');
    await click('[data-test-plan-not-eating]');
    await click('[data-test-plan-for="days"]');
    await click('[data-test-plan-save]');

    assert.deepEqual(await log.sent(), [
      'GET meal-entries/planned',
      'POST meal-entries/plan',
    ]);
    assert.dom('[data-test-plan-days]').hasText('Plan days · until 23 Nov');
  });

  test("after saving away days, Plan days… says the answer's last planned day", async function (assert) {
    // GIVEN Maruf's last planned day is 23 Nov
    // WHEN  he says he's away from today to 23 Nov, and the answer has no
    //       planned day left
    // THEN  the button reads "Plan days…", from the answer: today's meals
    //       aren't read again
    const log = requestLog();
    const planned = { ...marufsDay, my_planned_until: '2026-11-23' };
    worker.use(
      log.handler,
      awayDaysApi([]),
      addAwayApi(
        awayChanged(awayDay('away-1', '2026-11-21', '2026-11-23'), planned, {
          my_planned_until: null,
        }),
      ),
    );
    const meals = this.owner.lookup('service:meals');
    meals.today = planned;
    await render(<template><MyMealsToday /></template>);

    await click('[data-test-away-days]');
    await fillIn('[data-test-away-to]', '2026-11-23');
    await click('[data-test-away-save]');

    assert.deepEqual(await log.sent(), ['GET away-days', 'POST away-days']);
    assert.dom('[data-test-plan-days]').hasText('Plan days…');
  });

  test("when I'm away today I still ask to change, open meals too", async function (assert) {
    // GIVEN Maruf is away today; lunch is locked, dinner is still open
    // WHEN  he presses Ask to change on dinner, + twice on Guests, and Send
    // THEN  both meals offer Ask to change; one request is sent with own 0
    //       and 1 guest; the note says only "Bringing a guest? Ask to
    //       change."
    const sent: ChangeRequestFields[] = [];
    worker.use(askChangeApi(sent));
    const meals = this.owner.lookup('service:meals');
    meals.today = {
      ...marufsDay,
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '2', { locked: true }),
        todaySession(DINNER_ID, 'Dinner', '2'),
      ],
      members: [
        {
          ...todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0'),
          away_until: '2026-11-23',
        },
      ],
    };
    await render(<template><MyMealsToday /></template>);

    assert.dom(`[data-test-ask-change="${LUNCH_ID}"]`).exists();
    await click(`[data-test-ask-change="${DINNER_ID}"]`);
    await click('[data-test-ask-dialog] [data-test-more="guests"]');
    await click('[data-test-ask-dialog] [data-test-more="guests"]');
    await click('[data-test-ask-send]');

    assert.deepEqual(sent, [
      {
        meal_session_id: DINNER_ID,
        served_on: '2026-11-21',
        own: '0',
        guests: '1',
      },
    ]);
    assert
      .dom('[data-test-my-meals-note]')
      .hasText('Bringing a guest? Ask to change.');
  });
});
