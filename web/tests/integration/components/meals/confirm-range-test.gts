import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  confirmMealsApi,
  mealMonth,
  type ConfirmFields,
} from 'colivo-web/tests/helpers/meals';
import ConfirmRange from 'colivo-web/components/meals/confirm-range';

/** What any confirm answers here: nothing the test reads. */
const nothingConfirmed = { days: [], billable: [], billable_meals: '0' };

module('Integration | Component | meals/confirm-range', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('From – to sends one confirm for those dates and closes', async function (assert) {
    // GIVEN November's grid, on 21 Nov
    // WHEN  Confirm… is pressed, From – to chosen, 15 to 17 Nov set, and
    //       Confirm pressed
    // THEN  one confirm is sent for 15 to 17 Nov, and the popup closes
    const sent: ConfirmFields[] = [];
    worker.use(confirmMealsApi(nothingConfirmed, sent));
    const grid = mealMonth();

    await render(<template><ConfirmRange @grid={{grid}} /></template>);
    await click('[data-test-confirm-range]');
    await click('[data-test-confirm-choice="range"]');
    await fillIn('[data-test-confirm-from]', '2026-11-15');
    await fillIn('[data-test-confirm-to]', '2026-11-17');
    await click('[data-test-confirm-range-submit]');

    assert.deepEqual(sent, [{ served_on: '2026-11-15', until: '2026-11-17' }]);
    assert.dom('[data-test-confirm-range-dialog]').doesNotExist();
  });

  test('One date sends that date only', async function (assert) {
    // GIVEN November's grid, on 21 Nov
    // WHEN  Confirm… is pressed, 20 Nov set as the date (One date is
    //       chosen at first), and Confirm pressed
    // THEN  one confirm is sent for 20 Nov only
    const sent: ConfirmFields[] = [];
    worker.use(confirmMealsApi(nothingConfirmed, sent));
    const grid = mealMonth();

    await render(<template><ConfirmRange @grid={{grid}} /></template>);
    await click('[data-test-confirm-range]');
    await fillIn('[data-test-confirm-date]', '2026-11-20');
    await click('[data-test-confirm-range-submit]');

    assert.deepEqual(sent, [{ served_on: '2026-11-20' }]);
  });

  const wholeMonths: [string, string, string][] = [
    ['this month', '2026-11-01', '2026-11-21'],
    ['a past month', '2026-10-01', '2026-10-31'],
  ];
  for (const [name, month, until] of wholeMonths) {
    test(`The whole month sends the grid's month up to today (${name})`, async function (assert) {
      // GIVEN the grid of November, or of October, on 21 Nov
      // WHEN  Confirm… is pressed, The whole month chosen, and Confirm
      //       pressed
      // THEN  one confirm is sent from the month's 1st to today, or to
      //       the month's last day when it has ended
      const sent: ConfirmFields[] = [];
      worker.use(confirmMealsApi(nothingConfirmed, sent));
      const grid = mealMonth({ month });

      await render(<template><ConfirmRange @grid={{grid}} /></template>);
      await click('[data-test-confirm-range]');
      await click('[data-test-confirm-choice="month"]');
      await click('[data-test-confirm-range-submit]');

      assert.deepEqual(sent, [{ served_on: month, until }]);
    });
  }
});
