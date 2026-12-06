import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  mealSessionsApi,
  startingSessions,
  type MealSessionFields,
} from 'colivo-web/tests/helpers/meals';
import MealSessionsCard from 'colivo-web/components/settings/meal-sessions-card';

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
          <MealSessionsCard @sessions={{sessions}} @canChange={{true}} />
        </template>,
      );

      assert.dom('[data-test-save-sessions]').isDisabled();
      await click('[data-test-session="breakfast"]');
      await click('[data-test-save-sessions]');

      assert
        .dom('[data-test-session="breakfast"]')
        .hasAttribute('aria-pressed', 'true');
      assert.deepEqual(sent, [
        [
          {
            kind: 'breakfast',
            is_on: true,
            weight: '0.5',
            closes_at: '07:00:00',
          },
          { kind: 'lunch', is_on: true, weight: '1.0', closes_at: '12:00:00' },
          { kind: 'dinner', is_on: true, weight: '1.0', closes_at: '18:00:00' },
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
          <MealSessionsCard @sessions={{sessions}} @canChange={{true}} />
        </template>,
      );

      await click('[data-test-session="lunch"]');
      await click('[data-test-session="dinner"]');
      await click('[data-test-save-sessions]');

      assert.dom('[data-test-sessions-error]').hasText(message);
    });

    test('choosing 1 meal under Breakfast counts as sends its weight 1', async function (assert) {
      // GIVEN the owner's card: Breakfast counts as half a meal
      // WHEN  they choose "1 meal" under Breakfast counts as, then Save
      //       sessions
      // THEN  the save sends Breakfast's weight as 1, the others as they were
      const sent: MealSessionFields[][] = [];
      worker.use(...mealSessionsApi(undefined, sent));
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard @sessions={{sessions}} @canChange={{true}} />
        </template>,
      );

      await click('[data-test-breakfast-weight="1.0"]');
      await click('[data-test-save-sessions]');

      assert.deepEqual(sent, [
        [
          {
            kind: 'breakfast',
            is_on: false,
            weight: '1.0',
            closes_at: '07:00:00',
          },
          { kind: 'lunch', is_on: true, weight: '1.0', closes_at: '12:00:00' },
          { kind: 'dinner', is_on: true, weight: '1.0', closes_at: '18:00:00' },
        ],
      ]);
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
          <MealSessionsCard @sessions={{sessions}} @canChange={{true}} />
        </template>,
      );

      assert.dom('[data-test-closes-at="lunch"]').hasValue('12:00');
      await fillIn('[data-test-closes-at="lunch"]', '12:30');
      await click('[data-test-save-sessions]');

      assert.deepEqual(
        sent[0]?.map(({ kind, closes_at }) => [kind, closes_at]),
        [
          ['breakfast', '07:00:00'],
          ['lunch', '12:30'],
          ['dinner', '18:00:00'],
        ],
      );
    });

    test('a manager or member sees the sessions as text', async function (assert) {
      // GIVEN Breakfast is off at half a meal, Lunch and Dinner on
      // WHEN  the card is shown to someone who can't change it
      // THEN  it reads "On: Lunch, Dinner · Off: Breakfast" and "Breakfast
      //       counts as half a meal", with no toggles or Save sessions
      const sessions = startingSessions;
      await render(
        <template>
          <MealSessionsCard @sessions={{sessions}} @canChange={{false}} />
        </template>,
      );

      assert
        .dom('[data-test-sessions-text]')
        .hasText('On: Lunch, Dinner · Off: Breakfast');
      assert
        .dom('[data-test-breakfast-weight-text]')
        .hasText('Breakfast counts as half a meal');
      assert.dom('[data-test-session]').doesNotExist();
      assert.dom('[data-test-save-sessions]').doesNotExist();
    });
  },
);
