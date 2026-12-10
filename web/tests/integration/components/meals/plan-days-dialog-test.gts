import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import type MealsService from 'colivo-web/services/meals';
import {
  DINNER_ID,
  HIJAM_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  planMealsApi,
  plannedMealsApi,
  plannedRun,
  todayMember,
  todaySession,
  todaysMeals,
  undoMealsApi,
  type MealPlanFields,
  type MealUndoFields,
} from 'colivo-web/tests/helpers/meals';
import PlanDaysDialog from 'colivo-web/components/meals/plan-days-dialog';

const SESSIONS = [
  todaySession(LUNCH_ID, 'Lunch', '0'),
  todaySession(DINNER_ID, 'Dinner', '0'),
];

/** The meals service, whose `today` says who I am. */
function meals(owner: { lookup(name: string): unknown }): MealsService {
  return owner.lookup('service:meals') as MealsService;
}

/** Who lives in the home today, A to Z. */
const MEMBERS = [
  todayMember(MARUF_ID, 'Maruf', ['1.0', '0'], ['1.0', '0'], '2'),
  todayMember(RABBI_ID, 'Rabbi Hasan', ['1.0', '0'], ['1.0', '0'], '2'),
];

module('Integration | Component | meals/plan-days-dialog', function (hooks) {
  setupRenderingTest(hooks);
  // Nothing planned, unless a test says otherwise.
  setupMsw(hooks, plannedMealsApi());

  test('Plan days lists each planned run with Edit and Clear, or Nothing planned yet', async function (assert) {
    // GIVEN Maruf planned not eating lunch and dinner 27–29 Nov and eating
    //       lunch 2 on 30 Nov; or nothing
    // WHEN  Plan days opens
    // THEN  each run has a line with Edit and Clear; with none, "Nothing
    //       planned yet."
    const runs = [
      plannedRun('2026-11-27', '2026-11-29', [
        [LUNCH_ID, '0.0'],
        [DINNER_ID, '0.0'],
      ]),
      plannedRun('2026-11-30', '2026-11-30', [[LUNCH_ID, '2.0']]),
    ];
    worker.use(plannedMealsApi(runs));
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @lastDay="2026-11-30"
          @onClose={{close}}
        />
      </template>,
    );

    assert.deepEqual(
      [...document.querySelectorAll('[data-test-planned-run]')].map((line) =>
        line.textContent?.replace(/\s+/g, ' ').trim(),
      ),
      [
        '✗ Not eating · 27–29 Nov · Lunch, Dinner Edit Clear',
        '✓ Eating · 30 Nov · Lunch 2 Edit Clear',
      ],
    );
    assert.dom('[data-test-planned-none]').doesNotExist();

    worker.use(plannedMealsApi([]));
    this.owner.lookup('service:store').clearCache();
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @lastDay="2026-11-30"
          @onClose={{close}}
        />
      </template>,
    );
    assert.dom('[data-test-planned-run]').doesNotExist();
    assert.dom('[data-test-planned-none]').hasText('Nothing planned yet.');
  });

  const edits = [
    {
      name: 'not eating 27–29 Nov in lunch and dinner',
      run: plannedRun('2026-11-27', '2026-11-29', [
        [LUNCH_ID, '0.0'],
        [DINNER_ID, '0.0'],
      ]),
      answer: 'not-eating',
      ticked: [true, true],
      from: '2026-11-27',
      for: 'days',
    },
    {
      name: 'eating lunch 2 on 30 Nov',
      run: plannedRun('2026-11-30', '2026-11-30', [[LUNCH_ID, '2.0']]),
      answer: 'eating',
      ticked: [true, false],
      from: '2026-11-30',
      for: 'one',
    },
  ];
  for (const edit of edits) {
    test(`Edit fills the form with the run (${edit.name})`, async function (assert) {
      // GIVEN Plan days is open on 21 Nov with one planned run
      // WHEN  Maruf presses Edit on it
      // THEN  the form has its answer, its sessions ticked (with their
      //       counts when eating), its first day and its days
      worker.use(plannedMealsApi([edit.run]));
      const close = () => {};
      await render(
        <template>
          <PlanDaysDialog
            @sessions={{SESSIONS}}
            @today="2026-11-21"
            @lastDay="2026-11-30"
            @onClose={{close}}
          />
        </template>,
      );

      await click(`[data-test-planned-edit="${edit.run.id}"]`);

      assert.dom(`[data-test-plan-${edit.answer}]`).hasAria('pressed', 'true');
      assert.deepEqual(
        [LUNCH_ID, DINNER_ID].map(
          (id) =>
            document.querySelector<HTMLInputElement>(
              `[data-test-plan-session="${id}"]`,
            )?.checked,
        ),
        edit.ticked,
      );
      assert.dom('[data-test-plan-from]').hasValue(edit.from);
      assert
        .dom(`[data-test-plan-for="${edit.for}"]`)
        .hasAria('pressed', 'true');
      if (edit.for === 'days') {
        assert.dom('[data-test-plan-days-count]').hasValue('3');
      } else {
        assert.dom(`[data-test-count="plan:${LUNCH_ID}"]`).hasText('2');
      }
    });
  }

  test('Clear sends one undo for the run and reads the list again', async function (assert) {
    // GIVEN Plan days is open with not eating lunch and dinner 27–29 Nov
    // WHEN  Maruf presses Clear on it
    // THEN  one undo is sent for lunch and dinner over 27–29 Nov, the list
    //       is read again, and nothing is planned
    const undos: MealUndoFields[] = [];
    const log = requestLog();
    const away = plannedRun('2026-11-27', '2026-11-29', [
      [LUNCH_ID, '0.0'],
      [DINNER_ID, '0.0'],
    ]);
    worker.use(
      log.handler,
      plannedMealsApi([away], []),
      undoMealsApi([todaysMeals()], undos),
    );
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @lastDay="2026-11-30"
          @onClose={{close}}
        />
      </template>,
    );

    await click(`[data-test-planned-clear="${away.id}"]`);

    assert.deepEqual(undos, [
      {
        served_on: '2026-11-27',
        until: '2026-11-29',
        meal_session_ids: [LUNCH_ID, DINNER_ID],
      },
    ]);
    assert.deepEqual(await log.sent(), [
      'GET meal-entries/planned',
      'POST meal-entries/undo',
      'GET meal-entries/planned',
    ]);
    assert.dom('[data-test-planned-none]').hasText('Nothing planned yet.');
  });

  test("Clear's skips show as Save's do", async function (assert) {
    // GIVEN Plan days is open on 26 Nov with not eating lunch and dinner
    //       26–27 Nov, and today's lunch and dinner have closed
    // WHEN  Maruf presses Clear on it, and the answer puts 27 Nov back and
    //       skips 26 Nov
    // THEN  "Saved 2. Skipped: Lunch, 26 Nov, closed · Dinner, 26 Nov,
    //       closed" shows in the popup
    const away = plannedRun('2026-11-26', '2026-11-27', [
      [LUNCH_ID, '0.0'],
      [DINNER_ID, '0.0'],
    ]);
    worker.use(
      plannedMealsApi([away]),
      undoMealsApi([todaysMeals()], [], {
        saved: 2,
        skipped: [LUNCH_ID, DINNER_ID].map((meal_session_id) => ({
          membership_id: MARUF_ID,
          meal_session_id,
          served_on: '2026-11-26',
          reason: 'locked' as const,
        })),
      }),
    );
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-26"
          @lastDay="2026-11-30"
          @onClose={{close}}
        />
      </template>,
    );

    await click(`[data-test-planned-clear="${away.id}"]`);

    assert
      .dom('[data-test-plan-skipped]')
      .hasText(
        'Saved 2. Skipped: Lunch, 26 Nov, closed · Dinner, 26 Nov, closed',
      );
  });

  test("a refused Clear shows the API's message", async function (assert) {
    // GIVEN Plan days is open with a planned run; the API refuses the undo
    // WHEN  Maruf presses Clear on it
    // THEN  the API's message shows in the popup
    const message = 'Plan from today up to 31 Dec 2026.';
    const away = plannedRun('2026-11-27', '2026-11-27', [[LUNCH_ID, '0.0']]);
    worker.use(
      plannedMealsApi([away]),
      http.post('*/api/v1/meal-entries/undo', () =>
        HttpResponse.json(
          { success: false, message, errors: [message] },
          { status: 400 },
        ),
      ),
    );
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @lastDay="2026-11-30"
          @onClose={{close}}
        />
      </template>,
    );

    await click(`[data-test-planned-clear="${away.id}"]`);

    assert.dom('[data-test-plan-refusal]').hasText(message);
  });

  test('after a Save that keeps the popup open, the list is read again', async function (assert) {
    // GIVEN Plan days is open on 21 Nov with nothing planned
    // WHEN  Maruf saves not eating today and tomorrow in lunch, and the
    //       answer skips today's lunch (closed)
    // THEN  the plan is sent, the list is read again, and it shows the new
    //       run
    const log = requestLog();
    const tomorrow = plannedRun('2026-11-22', '2026-11-22', [
      [LUNCH_ID, '0.0'],
    ]);
    worker.use(
      log.handler,
      plannedMealsApi([], [tomorrow]),
      planMealsApi([todaysMeals()], [], {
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
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @lastDay="2026-11-30"
          @onClose={{close}}
        />
      </template>,
    );

    await click('[data-test-plan-not-eating]');
    await click(`[data-test-plan-session="${DINNER_ID}"]`);
    await click('[data-test-plan-for="days"]');
    await click('[data-test-plan-save]');

    assert.deepEqual(await log.sent(), [
      'GET meal-entries/planned',
      'POST meal-entries/plan',
      'GET meal-entries/planned',
    ]);
    assert.dom(`[data-test-planned-run="${tomorrow.id}"]`).exists();
  });

  test('after a plan for others that keeps the popup open, the list is read again', async function (assert) {
    // GIVEN a manager's Plan days on 21 Nov with nothing planned, where
    //       Maruf and Rabbi live
    // WHEN  they save not eating lunch for Everyone, and the answer skips
    //       Rabbi's lunch today (confirmed)
    // THEN  the plan is sent, the list is read again, and Maruf's new run
    //       shows under his name
    const log = requestLog();
    const marufs = plannedRun('2026-11-21', '2026-11-21', [[LUNCH_ID, '0.0']]);
    worker.use(
      log.handler,
      plannedMealsApi([], [marufs]),
      planMealsApi([todaysMeals()], [], {
        saved: 1,
        skipped: [
          {
            membership_id: RABBI_ID,
            meal_session_id: LUNCH_ID,
            served_on: '2026-11-21',
            reason: 'confirmed',
          },
        ],
      }),
    );
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @lastDay="2026-11-30"
          @canManage={{true}}
          @members={{MEMBERS}}
          @onClose={{close}}
        />
      </template>,
    );

    await click('[data-test-plan-whose="everyone"]');
    await click('[data-test-plan-not-eating]');
    await click(`[data-test-plan-session="${DINNER_ID}"]`);
    await click('[data-test-plan-save]');

    assert.deepEqual(await log.sent(), [
      'GET meal-entries/planned',
      'POST meal-entries/plan',
      'GET meal-entries/planned',
    ]);
    assert
      .dom(
        `[data-test-planned-member="${MARUF_ID}"] [data-test-planned-run="${marufs.id}"]`,
      )
      .exists();
  });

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
          @lastDay="2026-11-30"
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
          @lastDay="2026-11-30"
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
          @lastDay="2026-11-30"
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
            membership_id: MARUF_ID,
            meal_session_id: LUNCH_ID,
            served_on: '2026-11-26',
            reason: 'locked',
          },
          {
            membership_id: MARUF_ID,
            meal_session_id: DINNER_ID,
            served_on: '2026-11-27',
            reason: 'off',
          },
          {
            membership_id: MARUF_ID,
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
          @lastDay="2026-11-30"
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
          @lastDay="2026-11-30"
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
          @lastDay="2026-11-30"
          @onClose={{close}}
        />
      </template>,
    );

    await click('[data-test-plan-save]');

    assert.dom('[data-test-plan-refusal]').hasText(message);
    assert.false(closed);
  });

  test("Plan days' From stops at the last day", async function (assert) {
    // GIVEN Plan days opens on 21 Nov; meals can be set up to 30 Nov
    // WHEN  it renders
    // THEN  From can be picked from 21 to 30 Nov
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @lastDay="2026-11-30"
          @onClose={{close}}
        />
      </template>,
    );

    assert.dom('[data-test-plan-from]').hasAttribute('min', '2026-11-21');
    assert.dom('[data-test-plan-from]').hasAttribute('max', '2026-11-30');
  });

  test('Next N days stop at the last day', async function (assert) {
    // GIVEN Plan days is open on 21 Nov; meals can be set up to 30 Nov
    // WHEN  Maruf picks From 28 Nov, Next N days, types 5 and saves
    // THEN  the days read 3, and the plan is sent from 28 to 30 Nov
    const plans: MealPlanFields[] = [];
    worker.use(planMealsApi([todaysMeals()], plans));
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @lastDay="2026-11-30"
          @onClose={{close}}
        />
      </template>,
    );

    await fillIn('[data-test-plan-from]', '2026-11-28');
    await click('[data-test-plan-for="days"]');
    await fillIn('[data-test-plan-days-count]', '5');

    assert.dom('[data-test-plan-days-count]').hasValue('3');
    await click('[data-test-plan-save]');
    assert.deepEqual(
      plans.map((plan) => [plan.served_on, plan.until]),
      [['2026-11-28', '2026-11-30']],
    );
  });

  test('Whose meals shows only for the owner and managers', async function (assert) {
    // GIVEN Plan days opens on 21 Nov, where Maruf and Rabbi live
    // WHEN  it opens for a manager, or for a member
    // THEN  the manager sees Whose meals: Me (pressed), Everyone, Chosen
    //       members; the member doesn't
    const close = () => {};
    const seen: string[][] = [];
    for (const canManage of [true, false]) {
      await render(
        <template>
          <PlanDaysDialog
            @sessions={{SESSIONS}}
            @today="2026-11-21"
            @lastDay="2026-11-30"
            @canManage={{canManage}}
            @members={{MEMBERS}}
            @onClose={{close}}
          />
        </template>,
      );
      seen.push(
        [...document.querySelectorAll('[data-test-plan-whose]')].map(
          (button) =>
            `${button.textContent?.trim()}: ${button.getAttribute('aria-pressed')}`,
        ),
      );
    }

    assert.deepEqual(seen, [
      ['Me: true', 'Everyone: false', 'Chosen members: false'],
      [],
    ]);
  });

  test("Everyone sends every member's id; Chosen members sends the ticked ones, Save off until one is ticked", async function (assert) {
    // GIVEN a manager's Plan days on 21 Nov, where Maruf and Rabbi live
    // WHEN  they save lunch for Everyone; then choose Chosen members, tick
    //       Rabbi and save
    // THEN  the first plan names Maruf and Rabbi; with Chosen members Save
    //       is off until Rabbi is ticked, and the second plan names Rabbi
    const plans: MealPlanFields[] = [];
    worker.use(planMealsApi([todaysMeals()], plans));
    const close = () => {};
    const renderDialog = () =>
      render(
        <template>
          <PlanDaysDialog
            @sessions={{SESSIONS}}
            @today="2026-11-21"
            @lastDay="2026-11-30"
            @canManage={{true}}
            @members={{MEMBERS}}
            @onClose={{close}}
          />
        </template>,
      );

    await renderDialog();
    await click('[data-test-plan-whose="everyone"]');
    await click('[data-test-plan-save]');
    await renderDialog();
    await click('[data-test-plan-whose="chosen"]');
    assert.dom('[data-test-plan-save]').isDisabled();
    await click(`[data-test-plan-member="${RABBI_ID}"]`);
    await click('[data-test-plan-save]');

    assert.deepEqual(
      plans.map((plan) => plan.membership_ids),
      [[MARUF_ID, RABBI_ID], [RABBI_ID]],
    );
  });

  test("the Planned list follows Whose meals: mine, everyone's under their names, or the chosen members'", async function (assert) {
    // GIVEN Hijam's (manager) Plan days on 21 Nov, where Hijam, Maruf and
    //       Rabbi live; Hijam and Maruf have a planned run each
    // WHEN  he looks with Me, Everyone, then Chosen members with Maruf ticked
    // THEN  Me lists his run alone; Everyone lists each member with runs
    //       under their name (Hijam, Maruf); Chosen members lists Maruf's
    const mine = plannedRun(
      '2026-11-27',
      '2026-11-27',
      [[LUNCH_ID, '0.0']],
      HIJAM_ID,
    );
    const marufs = plannedRun('2026-11-28', '2026-11-29', [[DINNER_ID, '0.0']]);
    worker.use(plannedMealsApi([mine, marufs]));
    meals(this.owner).today = todaysMeals({ my_membership_id: HIJAM_ID });
    const members = [
      todayMember(HIJAM_ID, 'Hijam Shusil', ['1.0', '0'], ['1.0', '0'], '2'),
      ...MEMBERS,
    ];
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @lastDay="2026-11-30"
          @canManage={{true}}
          @members={{members}}
          @onClose={{close}}
        />
      </template>,
    );
    const listed = () => {
      const groups = [
        ...document.querySelectorAll('[data-test-planned-member]'),
      ].map(
        (group) =>
          `${group.querySelector('[data-test-planned-name]')?.textContent?.trim()}: ${[
            ...group.querySelectorAll('[data-test-planned-run]'),
          ]
            .map((run) => run.getAttribute('data-test-planned-run'))
            .join(', ')}`,
      );
      return groups.length
        ? groups
        : [...document.querySelectorAll('[data-test-planned-run]')].map((run) =>
            run.getAttribute('data-test-planned-run'),
          );
    };

    const me = listed();
    await click('[data-test-plan-whose="everyone"]');
    const everyone = listed();
    await click('[data-test-plan-whose="chosen"]');
    await click(`[data-test-plan-member="${MARUF_ID}"]`);
    const chosen = listed();

    assert.deepEqual(me, [mine.id]);
    assert.deepEqual(everyone, [
      `Hijam Shusil: ${mine.id}`,
      `Maruf: ${marufs.id}`,
    ]);
    assert.deepEqual(chosen, [`Maruf: ${marufs.id}`]);
  });

  test("Edit on a member's run picks Chosen members with only them ticked and fills the form", async function (assert) {
    // GIVEN a manager's Plan days on 21 Nov, where Maruf and Rabbi live;
    //       Maruf planned not eating lunch 27–28 Nov
    // WHEN  they choose Everyone and Edit Maruf's run
    // THEN  Chosen members is pressed with only Maruf ticked; the form has
    //       Not eating, lunch alone and From 27 Nov
    const run = plannedRun('2026-11-27', '2026-11-28', [[LUNCH_ID, '0.0']]);
    worker.use(plannedMealsApi([run]));
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @lastDay="2026-11-30"
          @canManage={{true}}
          @members={{MEMBERS}}
          @onClose={{close}}
        />
      </template>,
    );

    await click('[data-test-plan-whose="everyone"]');
    await click(`[data-test-planned-edit="${run.id}"]`);

    assert.dom('[data-test-plan-whose="chosen"]').hasAria('pressed', 'true');
    assert.dom(`[data-test-plan-member="${MARUF_ID}"]`).isChecked();
    assert.dom(`[data-test-plan-member="${RABBI_ID}"]`).isNotChecked();
    assert.dom('[data-test-plan-not-eating]').hasAria('pressed', 'true');
    assert.dom(`[data-test-plan-session="${LUNCH_ID}"]`).isChecked();
    assert.dom(`[data-test-plan-session="${DINNER_ID}"]`).isNotChecked();
    assert.dom('[data-test-plan-from]').hasValue('2026-11-27');
  });

  test("Clear on a member's run sends one undo naming them", async function (assert) {
    // GIVEN a manager's Plan days on 21 Nov, where Maruf and Rabbi live;
    //       Maruf planned not eating lunch 27–28 Nov
    // WHEN  they choose Everyone and Clear Maruf's run
    // THEN  one undo is sent for the run's days and lunch, naming Maruf
    const undos: MealUndoFields[] = [];
    const run = plannedRun('2026-11-27', '2026-11-28', [[LUNCH_ID, '0.0']]);
    worker.use(
      plannedMealsApi([run], []),
      undoMealsApi([todaysMeals()], undos),
    );
    const close = () => {};
    await render(
      <template>
        <PlanDaysDialog
          @sessions={{SESSIONS}}
          @today="2026-11-21"
          @lastDay="2026-11-30"
          @canManage={{true}}
          @members={{MEMBERS}}
          @onClose={{close}}
        />
      </template>,
    );

    await click('[data-test-plan-whose="everyone"]');
    await click(`[data-test-planned-clear="${run.id}"]`);

    assert.deepEqual(undos, [
      {
        served_on: '2026-11-27',
        until: '2026-11-28',
        meal_session_ids: [LUNCH_ID],
        membership_ids: [MARUF_ID],
      },
    ]);
  });
});
