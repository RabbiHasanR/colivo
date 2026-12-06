import { module, test } from 'qunit';
import { click, render } from '@ember/test-helpers';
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
          { kind: 'breakfast', is_on: true, weight: '0.5' },
          { kind: 'lunch', is_on: true, weight: '1.0' },
          { kind: 'dinner', is_on: true, weight: '1.0' },
        ],
      ]);
    });
  },
);
