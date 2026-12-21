import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import {
  HIJAM_ID,
  MARUF_ID,
  RABBI_ID,
  gridMember,
  mealMonth,
} from 'colivo-web/tests/helpers/meals';
import ByMember from 'colivo-web/components/meals/by-member';

module('Integration | Component | meals/by-member', function (hooks) {
  setupRenderingTest(hooks);

  test("shows each member's billable meals and the home's", async function (assert) {
    // GIVEN October's billable meals: Rabbi 28, Hijam 33, Maruf 46; 107 in all
    // WHEN  By member is rendered
    // THEN  a row per member with their meals, and All with 107
    const grid = mealMonth({
      members: [
        { ...gridMember(RABBI_ID, 'Rabbi Hasan'), billable: '28.0' },
        { ...gridMember(HIJAM_ID, 'Hijam Shusil'), billable: '33.0' },
        { ...gridMember(MARUF_ID, 'Maruf'), billable: '46.0' },
      ],
      billable_meals: '107.0',
    });

    await render(<template><ByMember @grid={{grid}} /></template>);

    assert
      .dom(`[data-test-billable-name="${RABBI_ID}"]`)
      .hasText('Rabbi Hasan');
    assert.dom(`[data-test-billable="${RABBI_ID}"]`).hasText('28');
    assert.dom(`[data-test-billable="${HIJAM_ID}"]`).hasText('33');
    assert.dom(`[data-test-billable="${MARUF_ID}"]`).hasText('46');
    assert.dom('[data-test-billable-all]').hasText('107');
  });

  test("shows each member's cost and the home's", async function (assert) {
    // GIVEN October: ৳97.48 a meal; Rabbi ৳2,729.35, Hijam ৳3,216.73,
    //       Maruf ৳4,483.93; ৳10,430.01 in all, as the API worked them out
    // WHEN  By member is rendered
    // THEN  the Cost column shows each member's cost, and All the total
    const grid = mealMonth({
      members: [
        { ...gridMember(RABBI_ID, 'Rabbi Hasan'), cost: '2729.35' },
        { ...gridMember(HIJAM_ID, 'Hijam Shusil'), cost: '3216.73' },
        { ...gridMember(MARUF_ID, 'Maruf'), cost: '4483.93' },
      ],
      cost_per_meal: '97.48',
      cost_total: '10430.01',
    });

    await render(<template><ByMember @grid={{grid}} /></template>);

    assert.dom(`[data-test-member-cost="${RABBI_ID}"]`).hasText('৳2,729.35');
    assert.dom(`[data-test-member-cost="${HIJAM_ID}"]`).hasText('৳3,216.73');
    assert.dom(`[data-test-member-cost="${MARUF_ID}"]`).hasText('৳4,483.93');
    assert.dom('[data-test-cost-all]').hasText('৳10,430.01');
  });
});
