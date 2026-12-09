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
  { id: LUNCH_ID, name: 'Lunch', is_on: true, closed_today: false },
  { id: DINNER_ID, name: 'Dinner', is_on: true, closed_today: false },
];

module('Integration | Component | meals/meals-note', function (hooks) {
  setupRenderingTest(hooks);

  const cases: [string, GridSessions, string][] = [
    ['Breakfast not in the grid', lunchAndDinner, 'Lunch, Dinner'],
    [
      'Breakfast off with meals this month',
      [
        {
          id: BREAKFAST_ID,
          name: 'Breakfast',
          is_on: false,
          closed_today: false,
        },
        ...lunchAndDinner,
      ],
      'Lunch, Dinner (Breakfast off)',
    ],
  ];
  for (const [name, sessions, named] of cases) {
    test(`the note names the grid's sessions on and off, and links to Home rules (${name})`, async function (assert) {
      // GIVEN Lunch and Dinner are on; Breakfast is off, in the grid only
      //       when it has meals this month
      // WHEN  the Meals note is shown
      // THEN  it names the grid's sessions, those off in brackets, with
      //       "Home rules" linking to Home rules
      (this.owner as unknown as { setupRouter(): void }).setupRouter();
      await render(<template><MealsNote @sessions={{sessions}} /></template>);

      assert.dom('[data-test-meals-note]').includesText(`Sessions: ${named} ·`);
      assert
        .dom('[data-test-home-rules-link]')
        .hasAttribute('href', '/settings/rules');
    });
  }
});
