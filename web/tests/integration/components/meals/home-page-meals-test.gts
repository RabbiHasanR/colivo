import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  DINNER_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  todayMember,
  todaySession,
  todaysMeals,
} from 'colivo-web/tests/helpers/meals';
import HomePage from 'colivo-web/templates/authenticated/index';

module('Integration | Template | index (meals)', function (hooks) {
  setupRenderingTest(hooks);

  test('a member sees no "Confirm dinner ›" on Home', async function (assert) {
    // GIVEN Maruf (member) and Rabbi live here; dinner today waits
    // WHEN  Maruf sees Home
    // THEN  Today's meals shows "Dinner waiting" but no "Confirm dinner ›"
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:meals').today = todaysMeals({
      sessions: [
        todaySession(LUNCH_ID, 'Lunch', '0'),
        todaySession(DINNER_ID, 'Dinner', '0'),
      ],
      members: [
        todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0'),
        todayMember(RABBI_ID, 'Rabbi Hasan', ['0', '0'], ['0', '0'], '0'),
      ],
    });
    const model = {
      me: me('member'),
      setup: null,
      runsHome: false,
      month: 'November 2026',
    };

    await render(<template><HomePage @model={{model}} /></template>);

    assert.dom('[data-test-meals-status]').containsText('Dinner waiting');
    assert.dom('[data-test-confirm-link]').doesNotExist();
  });
});
