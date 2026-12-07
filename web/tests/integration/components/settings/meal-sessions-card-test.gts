import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  BREAKFAST_ID,
  DINNER_ID,
  LUNCH_ID,
  SNACK_ID,
  mealDefaults,
  mealDefaultsApi,
  mealSessionsApi,
  sessionDefault,
  startingSessions,
  type MealDefaultFields,
  type MealSessionFields,
  type MyDefaultsFields,
  type NewMealSessionFields,
} from 'colivo-web/tests/helpers/meals';
import MealSessionsCard from 'colivo-web/components/settings/meal-sessions-card';

/** A new home's defaults: none. */
const defaults = mealDefaults();

module(
  'Integration | Component | settings/meal-sessions-card',
  function (hooks) {
    setupRenderingTest(hooks);
    setupMsw(hooks);

    test('owner turns breakfast on and saves the three sessions once', async function (assert) {
      // GIVEN the owner's card: Breakfast off at half a meal, Lunch and Dinner
      //       on at 1
      // WHEN  they press Breakfast, then Save sessions
      // THEN  Save sessions was off until then, and one save is sent with all
      //       three sessions, Breakfast on
      const sent: MealSessionFields[][] = [];
      worker.use(...mealSessionsApi(undefined, sent));
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard
            @sessions={{sessions}}
            @defaults={{defaults}}
            @canChange={{true}}
          />
        </template>,
      );

      assert.dom('[data-test-save-sessions]').isDisabled();
      await click(`[data-test-session="${BREAKFAST_ID}"]`);
      await click('[data-test-save-sessions]');

      assert
        .dom(`[data-test-session="${BREAKFAST_ID}"]`)
        .hasAttribute('aria-pressed', 'true');
      assert.deepEqual(sent, [
        [
          {
            id: BREAKFAST_ID,
            name: 'Breakfast',
            is_on: true,
            weight: '0.5',
            closes_at: '07:00:00',
          },
          {
            id: LUNCH_ID,
            name: 'Lunch',
            is_on: true,
            weight: '1.0',
            closes_at: '12:00:00',
          },
          {
            id: DINNER_ID,
            name: 'Dinner',
            is_on: true,
            weight: '1.0',
            closes_at: '18:00:00',
          },
        ],
      ]);
    });

    test("a refused save shows the API's message", async function (assert) {
      // GIVEN the owner's card, and the API refuses every session off
      // WHEN  they turn Lunch and Dinner off and press Save sessions
      // THEN  the card shows "Keep at least one meal session on."
      const message = 'Keep at least one meal session on.';
      worker.use(
        http.put('*/api/v1/meal-sessions', () =>
          HttpResponse.json(
            { success: false, message, errors: [message] },
            { status: 400 },
          ),
        ),
      );
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard
            @sessions={{sessions}}
            @defaults={{defaults}}
            @canChange={{true}}
          />
        </template>,
      );

      await click(`[data-test-session="${LUNCH_ID}"]`);
      await click(`[data-test-session="${DINNER_ID}"]`);
      await click('[data-test-save-sessions]');

      assert.dom('[data-test-sessions-error]').hasText(message);
    });

    test('typing 0.75 in Breakfast counts as sends its weight 0.75', async function (assert) {
      // GIVEN the card: Breakfast counts as half a meal
      // WHEN  0.75 is typed in Breakfast's "counts as", then Save sessions
      // THEN  the save sends Breakfast's weight as 0.75, the others as they
      //       were
      const sent: MealSessionFields[][] = [];
      worker.use(...mealSessionsApi(undefined, sent));
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard
            @sessions={{sessions}}
            @defaults={{defaults}}
            @canChange={{true}}
          />
        </template>,
      );

      assert.dom(`[data-test-weight="${BREAKFAST_ID}"]`).hasValue('0.5');
      await fillIn(`[data-test-weight="${BREAKFAST_ID}"]`, '0.75');
      await click('[data-test-save-sessions]');

      assert.deepEqual(
        sent[0]?.map(({ name, weight }) => [name, weight]),
        [
          ['Breakfast', '0.75'],
          ['Lunch', '1.0'],
          ['Dinner', '1.0'],
        ],
      );
    });

    test('changing when Lunch closes sends its closing time', async function (assert) {
      // GIVEN the card: Lunch closes at 12:00
      // WHEN  12:30 is set in Lunch's "closes at", then Save sessions
      // THEN  the save sends Lunch's closing time as 12:30, the others as
      //       they were
      const sent: MealSessionFields[][] = [];
      worker.use(...mealSessionsApi(undefined, sent));
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard
            @sessions={{sessions}}
            @defaults={{defaults}}
            @canChange={{true}}
          />
        </template>,
      );

      assert.dom(`[data-test-closes-at="${LUNCH_ID}"]`).hasValue('12:00');
      await fillIn(`[data-test-closes-at="${LUNCH_ID}"]`, '12:30');
      await click('[data-test-save-sessions]');

      assert.deepEqual(
        sent[0]?.map(({ name, closes_at }) => [name, closes_at]),
        [
          ['Breakfast', '07:00:00'],
          ['Lunch', '12:30'],
          ['Dinner', '18:00:00'],
        ],
      );
    });

    test('a member sees a line per session, with no controls', async function (assert) {
      // GIVEN Breakfast is off at half a meal, closing at 7:00; Lunch and
      //       Dinner on at 1, closing at 12:00 and 6:00 pm
      // WHEN  the card is shown to a member, who can't change it
      // THEN  it reads a line per session, such as "Lunch · on · counts as 1
      //       meal · closes 12:00 pm", with no toggles or Save sessions
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard
            @sessions={{sessions}}
            @defaults={{defaults}}
            @canChange={{false}}
          />
        </template>,
      );

      assert
        .dom(`[data-test-session-line="${BREAKFAST_ID}"]`)
        .hasText('Breakfast · off · counts as half a meal · closes 7:00 am');
      assert
        .dom(`[data-test-session-line="${LUNCH_ID}"]`)
        .hasText('Lunch · on · counts as 1 meal · closes 12:00 pm');
      assert
        .dom(`[data-test-session-line="${DINNER_ID}"]`)
        .hasText('Dinner · on · counts as 1 meal · closes 6:00 pm');
      assert.dom('[data-test-session]').doesNotExist();
      assert.dom('[data-test-save-sessions]').doesNotExist();
    });

    test('changing only a default for everyone saves the defaults once, not the sessions', async function (assert) {
      // GIVEN the owner's card; the home has no default meals
      // WHEN  they press + twice on Lunch's Default for everyone, then Save
      //       sessions
      // THEN  one save of the home's defaults is sent, with only Lunch at 1,
      //       and no save of the sessions
      const sentSessions: MealSessionFields[][] = [];
      const sentDefaults: (MyDefaultsFields | MealDefaultFields[])[] = [];
      worker.use(
        ...mealSessionsApi(undefined, sentSessions),
        ...mealDefaultsApi(defaults, defaults, sentDefaults),
      );
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard
            @sessions={{sessions}}
            @defaults={{defaults}}
            @canChange={{true}}
          />
        </template>,
      );

      await click(`[data-test-more="${LUNCH_ID}"]`);
      await click(`[data-test-more="${LUNCH_ID}"]`);
      await click('[data-test-save-sessions]');

      assert.deepEqual(sentDefaults, [
        [{ meal_session_id: LUNCH_ID, own: '1' }],
      ]);
      assert.deepEqual(sentSessions, []);
    });

    test("a member reads each session's default for everyone", async function (assert) {
      // GIVEN the home's default lunch is 1; no other default
      // WHEN  the card is shown to a member
      // THEN  Lunch's line ends "· default 1", Dinner's has no default, and
      //       there is no stepper
      const homeLunch = mealDefaults({
        sessions: [
          sessionDefault(BREAKFAST_ID, 'Breakfast'),
          sessionDefault(LUNCH_ID, 'Lunch', { home: '1.0' }),
          sessionDefault(DINNER_ID, 'Dinner'),
        ],
      });
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard
            @sessions={{sessions}}
            @defaults={{homeLunch}}
            @canChange={{false}}
          />
        </template>,
      );

      assert
        .dom(`[data-test-session-line="${LUNCH_ID}"]`)
        .hasText('Lunch · on · counts as 1 meal · closes 12:00 pm · default 1');
      assert
        .dom(`[data-test-session-line="${DINNER_ID}"]`)
        .hasText('Dinner · on · counts as 1 meal · closes 6:00 pm');
      assert.dom('[data-test-more]').doesNotExist();
    });

    test('+ Add a session adds one in a popup, and it shows last', async function (assert) {
      // GIVEN the owner's card with Breakfast, Lunch and Dinner
      // WHEN  they press + Add a session, enter "Evening snack", 0.5 and
      //       17:00, and press Add
      // THEN  one add is sent with those values, the popup closes, and the
      //       snack is the last row, on
      const added: NewMealSessionFields[] = [];
      worker.use(...mealSessionsApi(undefined, [], added));
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard
            @sessions={{sessions}}
            @defaults={{defaults}}
            @canChange={{true}}
          />
        </template>,
      );

      await click('[data-test-add-session]');
      await fillIn('[data-test-new-session-name]', 'Evening snack');
      await fillIn('[data-test-new-session-weight]', '0.5');
      await fillIn('[data-test-new-session-closes-at]', '17:00');
      await click('[data-test-new-session-save]');

      assert.deepEqual(added, [
        { name: 'Evening snack', weight: '0.5', closes_at: '17:00' },
      ]);
      assert.dom('[data-test-new-session-name]').doesNotExist();
      const rows = [...document.querySelectorAll('[data-test-session]')];
      assert.strictEqual(
        rows.at(-1)?.getAttribute('data-test-session'),
        SNACK_ID,
      );
      assert
        .dom(`[data-test-session="${SNACK_ID}"]`)
        .hasAttribute('aria-pressed', 'true');
    });

    test('renaming Lunch and moving Dinner up saves the new name and order once', async function (assert) {
      // GIVEN the owner's card: Breakfast, Lunch, Dinner
      // WHEN  they rename Lunch "Midday meal", press ↑ on Dinner, then Save
      //       sessions
      // THEN  one save is sent: Breakfast, Dinner, Midday meal, in that
      //       order, and the rows show that order
      const sent: MealSessionFields[][] = [];
      worker.use(...mealSessionsApi(undefined, sent));
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard
            @sessions={{sessions}}
            @defaults={{defaults}}
            @canChange={{true}}
          />
        </template>,
      );

      await fillIn(`[data-test-session-name="${LUNCH_ID}"]`, 'Midday meal');
      await click(`[data-test-move-up="${DINNER_ID}"]`);
      await click('[data-test-save-sessions]');

      assert.deepEqual(
        sent.map((body) => body.map(({ id, name }) => [id, name])),
        [
          [
            [BREAKFAST_ID, 'Breakfast'],
            [DINNER_ID, 'Dinner'],
            [LUNCH_ID, 'Midday meal'],
          ],
        ],
      );
      const rows = [...document.querySelectorAll('[data-test-session]')];
      assert.deepEqual(
        rows.map((row) => row.getAttribute('data-test-session')),
        [BREAKFAST_ID, DINNER_ID, LUNCH_ID],
      );
    });

    test("adding a name in use shows the API's message and keeps what was typed", async function (assert) {
      // GIVEN the owner's card, and the API answers 409: Lunch exists
      // WHEN  they add a session called "lunch"
      // THEN  the popup stays open with the API's message, and "lunch" is
      //       still in the name box
      const message = "There's already a session called Lunch.";
      worker.use(
        http.post('*/api/v1/meal-sessions', () =>
          HttpResponse.json(
            { success: false, message, errors: [message] },
            { status: 409 },
          ),
        ),
      );
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard
            @sessions={{sessions}}
            @defaults={{defaults}}
            @canChange={{true}}
          />
        </template>,
      );

      await click('[data-test-add-session]');
      await fillIn('[data-test-new-session-name]', 'lunch');
      await fillIn('[data-test-new-session-closes-at]', '13:00');
      await click('[data-test-new-session-save]');

      assert.dom('[data-test-new-session-error]').hasText(message);
      assert.dom('[data-test-new-session-name]').hasValue('lunch');
    });

    test('Remove on a row asks first, then removes it once and the row goes', async function (assert) {
      // GIVEN the owner's card: Breakfast, Lunch, Dinner
      // WHEN  they press Remove on Breakfast, then confirm
      // THEN  nothing is sent before they confirm; then one removal is sent
      //       for Breakfast, and its row goes
      const removed: string[] = [];
      worker.use(...mealSessionsApi(undefined, [], [], removed));
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard
            @sessions={{sessions}}
            @defaults={{defaults}}
            @canChange={{true}}
          />
        </template>,
      );

      await click(`[data-test-remove-session="${BREAKFAST_ID}"]`);
      assert.deepEqual(removed, []);
      await click('[data-test-confirm]');

      assert.deepEqual(removed, [BREAKFAST_ID]);
      const rows = [...document.querySelectorAll('[data-test-session]')];
      assert.deepEqual(
        rows.map((row) => row.getAttribute('data-test-session')),
        [LUNCH_ID, DINNER_ID],
      );
    });

    test("a refused removal shows the API's message", async function (assert) {
      // GIVEN the owner's card, and the API refuses: the last one on
      // WHEN  they remove Lunch and confirm
      // THEN  the popup shows "Keep at least one meal session on.", and
      //       Lunch's row stays
      const message = 'Keep at least one meal session on.';
      worker.use(
        http.delete('*/api/v1/meal-sessions/:id', () =>
          HttpResponse.json(
            { success: false, message, errors: [message] },
            { status: 400 },
          ),
        ),
      );
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard
            @sessions={{sessions}}
            @defaults={{defaults}}
            @canChange={{true}}
          />
        </template>,
      );

      await click(`[data-test-remove-session="${LUNCH_ID}"]`);
      await click('[data-test-confirm]');

      assert.dom('[data-test-confirm-error]').hasText(message);
      assert.dom(`[data-test-session="${LUNCH_ID}"]`).exists();
    });
  },
);
