import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  DINNER_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  refuseMealsApi,
  saveMealsApi,
  todaySession,
  todayMember,
  todaysMeals,
  type MealEntryFields,
} from 'colivo-web/tests/helpers/meals';
import MyMealsToday from 'colivo-web/components/meals/my-meals-today';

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
      click('[data-test-more="lunch"]'),
      click('[data-test-more="lunch"]'),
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
    assert.dom('[data-test-count="lunch"]').hasText('1');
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

    await click('[data-test-more="lunch"]');

    assert.dom('[data-test-meals-refusal]').hasText(ended);
    assert.dom('[data-test-count="lunch"]').hasText('0');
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
        todaySession(LUNCH_ID, 'lunch', '1', {
          confirmed_by: 'Rabbi Hasan',
          confirmed_at: '2026-11-21T14:10:00+06:00',
          locked: true,
        }),
        todaySession(DINNER_ID, 'dinner', '2'),
      ],
    };

    await render(<template><MyMealsToday /></template>);

    assert
      .dom('[data-test-my-session="lunch"]')
      .hasText('Lunch · confirmed, locked');
    assert.dom('[data-test-more="lunch"]').isDisabled();
    assert.dom('[data-test-less="lunch"]').isDisabled();
    assert.dom('[data-test-more="dinner"]').isNotDisabled();
    assert
      .dom('[data-test-my-meals-note]')
      .hasText(
        'Lunch was confirmed by Rabbi, so only the owner or a manager can change it now. You can change dinner until it closes or is confirmed. Bringing a guest? Add it in the meal grid.',
      );
    assert.dom('[data-test-my-meals-note] a').hasAttribute('href', '/meals');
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
        todaySession(LUNCH_ID, 'lunch', '1', { locked: true }),
        todaySession(DINNER_ID, 'dinner', '2'),
      ],
    };

    await render(<template><MyMealsToday /></template>);

    assert
      .dom('[data-test-my-session="lunch"]')
      .hasText('Lunch · closed, locked');
    assert.dom('[data-test-more="lunch"]').isDisabled();
    assert.dom('[data-test-less="lunch"]').isDisabled();
    assert
      .dom('[data-test-my-meals-note]')
      .hasText(
        'Lunch closed at 12:00 pm. Ask the owner or a manager to change it. You can change dinner until it closes or is confirmed. Bringing a guest? Add it in the meal grid.',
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
      .dom('[data-test-my-session="lunch"]')
      .hasText('Lunch · closes 12:00 pm');
    assert
      .dom('[data-test-my-session="dinner"]')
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

    await Promise.all([1, 2, 3].map(() => click('[data-test-more="lunch"]')));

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

    await click('[data-test-more="lunch"]');

    assert.dom('[data-test-count="lunch"]').hasText('10');
    assert.deepEqual(sent, []);
  });
});
