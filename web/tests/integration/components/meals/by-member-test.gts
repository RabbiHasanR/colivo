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
});
