import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import {
  BREAKFAST_ID,
  DINNER_ID,
  LUNCH_ID,
  type MealMonth,
} from 'colivo-web/tests/helpers/meals';
import MealsNote from 'colivo-web/components/meals/meals-note';

type GridSessions = MealMonth['sessions'];

const lunchAndDinner: GridSessions = [
  { id: LUNCH_ID, kind: 'lunch', is_on: true },
  { id: DINNER_ID, kind: 'dinner', is_on: true },
];

module('Integration | Component | meals/meals-note', function (hooks) {
  setupRenderingTest(hooks);

  const cases: [string, GridSessions][] = [
    ['Breakfast not in the grid', lunchAndDinner],
    [
      'Breakfast off with meals this month',
      [
        { id: BREAKFAST_ID, kind: 'breakfast', is_on: false },
        ...lunchAndDinner,
      ],
    ],
  ];
  for (const [name, sessions] of cases) {
    test(`the note names the sessions on and off, and links to Home rules (${name})`, async function (assert) {
      // GIVEN Lunch and Dinner are on and Breakfast is off
      // WHEN  the Meals note is shown
      // THEN  it reads "Sessions: Lunch, Dinner (Breakfast off)", with
      //       "Home rules" linking to Home rules
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      await render(<template><MealsNote @sessions={{sessions}} /></template>);

      assert
        .dom('[data-test-meals-note]')
        .includesText('Sessions: Lunch, Dinner (Breakfast off)');
      assert
        .dom('[data-test-home-rules-link]')
        .hasAttribute('href', '/settings/rules');
    });
  }
});
