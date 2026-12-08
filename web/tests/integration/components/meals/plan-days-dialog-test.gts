import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  DINNER_ID,
  LUNCH_ID,
  planMealsApi,
  todaySession,
  todaysMeals,
  type MealPlanFields,
} from 'colivo-web/tests/helpers/meals';
import PlanDaysDialog from 'colivo-web/components/meals/plan-days-dialog';

const SESSIONS = [
  todaySession(LUNCH_ID, 'Lunch', '0'),
  todaySession(DINNER_ID, 'Dinner', '0'),
];

module('Integration | Component | meals/plan-days-dialog', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('eating with lunch 2 and dinner left at default, for the rest of the month, sends one plan', async function (assert) {
    // GIVEN Plan days is open on 21 Nov, with lunch and dinner
    // WHEN  Maruf keeps Eating, presses + four times on lunch, leaves dinner
    //       at "default", chooses Rest of month and saves
    // THEN  one plan is sent from 21 to 30 Nov, lunch with own 2 and dinner
    //       with no count; nothing was skipped, so the popup closes
    const plans: MealPlanFields[] = [];
    worker.use(planMealsApi([todaysMeals()], plans));
    let closed = false;
    const close = () => (closed = true);
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @onClose={{close}}
        />
      </template>,
    );

    for (let press = 0; press < 4; press += 1) {
      await click(`[data-test-more="plan:${LUNCH_ID}"]`);
    }
    await click('[data-test-plan-for="month"]');
    await click('[data-test-plan-save]');

    assert.deepEqual(plans, [
      {
        served_on: '2026-11-21',
        until: '2026-11-30',
        eating: true,
        sessions: [
          { meal_session_id: LUNCH_ID, own: '2' },
          { meal_session_id: DINNER_ID },
        ],
      },
    ]);
    assert.true(closed);
  });

  test("an unticked session isn't sent, and with none ticked Save is off", async function (assert) {
    // GIVEN Plan days is open with lunch and dinner, both ticked
    // WHEN  Maruf unticks dinner and saves; then unticks lunch too
    // THEN  the plan has lunch only; with none ticked, Save is off
    const plans: MealPlanFields[] = [];
    worker.use(planMealsApi([todaysMeals()], plans));
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @onClose={{close}}
        />
      </template>,
    );

    await click(`[data-test-plan-session="${DINNER_ID}"]`);
    await click('[data-test-plan-save]');
    await click(`[data-test-plan-session="${LUNCH_ID}"]`);

    assert.deepEqual(
      plans.map((plan) => plan.sessions),
      [[{ meal_session_id: LUNCH_ID }]],
    );
    assert.dom('[data-test-plan-save]').isDisabled();
  });

  test('"default" sits where 0 would be: + gives 0.5, and − at 0.5 gives "default" again', async function (assert) {
    // GIVEN Plan days is open; lunch reads "default"
    // WHEN  Maruf presses + on lunch, then −, then − again
    // THEN  lunch reads 0.5, then "default", and stays "default"
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @onClose={{close}}
        />
      </template>,
    );
    const lunch = `[data-test-count="plan:${LUNCH_ID}"]`;
    assert.dom(lunch).hasText('default');

    await click(`[data-test-more="plan:${LUNCH_ID}"]`);
    assert.dom(lunch).hasText('0.5');
    await click(`[data-test-less="plan:${LUNCH_ID}"]`);
    assert.dom(lunch).hasText('default');
    await click(`[data-test-less="plan:${LUNCH_ID}"]`);
    assert.dom(lunch).hasText('default');
  });

  test('a plan with skips keeps the popup open and lists them, with why', async function (assert) {
    // GIVEN Plan days is open on 26 Nov; the API saves 3 and skips lunch on
    //       26 Nov (locked), dinner on 27 Nov (off) and lunch on 30 Nov
    //       (outside Maruf's stay)
    // WHEN  Maruf saves
    // THEN  the popup stays open and reads "Saved 3. Skipped: Lunch, 26 Nov,
    //       closed · Dinner, 27 Nov, off · Lunch, 30 Nov, not living here"
    worker.use(
      planMealsApi([todaysMeals()], [], {
        saved: 3,
        skipped: [
          {
            meal_session_id: LUNCH_ID,
            served_on: '2026-11-26',
            reason: 'locked',
          },
          {
            meal_session_id: DINNER_ID,
            served_on: '2026-11-27',
            reason: 'off',
          },
          {
            meal_session_id: LUNCH_ID,
            served_on: '2026-11-30',
            reason: 'outside_stay',
          },
        ],
      }),
    );
    let closed = false;
    const close = () => (closed = true);
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-26"
          @onClose={{close}}
        />
      </template>,
    );

    await click('[data-test-plan-save]');

    assert.false(closed);
    assert
      .dom('[data-test-plan-skipped]')
      .hasText(
        'Saved 3. Skipped: Lunch, 26 Nov, closed · Dinner, 27 Nov, off · Lunch, 30 Nov, not living here',
      );
  });

  test('Not eating hides the steppers and sends no counts', async function (assert) {
    // GIVEN Plan days is open; Maruf pressed + on lunch (0.5)
    // WHEN  he chooses Not eating and saves
    // THEN  no stepper shows, and the plan is not eating, with no counts
    const plans: MealPlanFields[] = [];
    worker.use(planMealsApi([todaysMeals()], plans));
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @onClose={{close}}
        />
      </template>,
    );
    await click(`[data-test-more="plan:${LUNCH_ID}"]`);

    await click('[data-test-plan-not-eating]');
    assert.dom(`[data-test-count="plan:${LUNCH_ID}"]`).doesNotExist();
    await click('[data-test-plan-save]');

    assert.deepEqual(
      plans.map(({ eating, sessions }) => [eating, sessions]),
      [
        [
          false,
          [{ meal_session_id: LUNCH_ID }, { meal_session_id: DINNER_ID }],
        ],
      ],
    );
  });

  test("a refused plan shows the API's message, and the popup stays open", async function (assert) {
    // GIVEN Plan days is open; the API refuses: too far ahead
    // WHEN  Maruf saves
    // THEN  the API's message shows in the popup, which stays open
    const message = 'Plan from today up to 31 Dec 2026.';
    worker.use(
      http.post('*/api/v1/meal-entries/plan', () =>
        HttpResponse.json(
          { success: false, message, errors: [message] },
          { status: 400 },
        ),
      ),
    );
    let closed = false;
    const close = () => (closed = true);
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @onClose={{close}}
        />
      </template>,
    );

    await click('[data-test-plan-save]');

    assert.dom('[data-test-plan-refusal]').hasText(message);
    assert.false(closed);
  });
});
