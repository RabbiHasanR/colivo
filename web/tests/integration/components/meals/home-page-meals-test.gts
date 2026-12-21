import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  DINNER_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  changeRequest,
  changeRequestsApi,
  todayMember,
  todaySession,
  todaysMeals,
  todaysMealsApi,
} from 'colivo-web/tests/helpers/meals';
import HomePage from 'colivo-web/templates/authenticated/index';

module('Integration | Template | index (meals)', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('a member sees no "Confirm dinner ›" on Home', async function (assert) {
    // GIVEN Maruf (member) and Rabbi live here; dinner today waits
    // WHEN  Maruf sees Home
    // THEN  Today's meals shows "Dinner waiting" but no "Confirm dinner ›"
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    worker.use(
      todaysMealsApi(
        todaysMeals({
          sessions: [
            todaySession(LUNCH_ID, 'Lunch', '0'),
            todaySession(DINNER_ID, 'Dinner', '0'),
          ],
          members: [
            todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0'),
            todayMember(RABBI_ID, 'Rabbi Hasan', ['0', '0'], ['0', '0'], '0'),
          ],
        }),
      ),
    );
    const model = {
      me: me('member'),
      runsHome: false,
      month: 'November 2026',
    };

    await render(<template><HomePage @model={{model}} /></template>);

    assert.dom('[data-test-meals-status]').containsText('Dinner waiting');
    assert.dom('[data-test-confirm-all]').doesNotExist();
  });

  test("the owner's Home shows Needs you with every open request", async function (assert) {
    // GIVEN Maruf asked to change his lunch on 20 Nov and on 21 Nov
    // WHEN  the owner sees Home
    // THEN  Needs you shows 2 and both requests, and no "All caught up"
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    worker.use(
      todaysMealsApi(todaysMeals()),
      changeRequestsApi([
        changeRequest({ id: 'first', served_on: '2026-11-20' }),
        changeRequest(),
      ]),
    );
    const model = {
      me: me('owner'),
      runsHome: true,
      month: 'November 2026',
    };

    await render(<template><HomePage @model={{model}} /></template>);

    assert.dom('[data-test-change-requests] h2').hasText('Needs you');
    assert.dom('[data-test-waiting]').hasText('2');
    assert.dom('[data-test-change-request]').exists({ count: 2 });
    assert.dom('[data-test-empty-state="inbox"]').doesNotExist();
  });

  test('with nothing waiting, or for a member, Home shows "All caught up"', async function (assert) {
    // GIVEN no open requests for the owner; one of Maruf's own for him
    // WHEN  the owner sees Home, then Maruf (member)
    // THEN  both see "All caught up" and no Needs you
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    const meals = this.owner.lookup('service:meals');
    worker.use(todaysMealsApi(todaysMeals()));
    const owner = {
      me: me('owner'),
      runsHome: true,
      month: 'November 2026',
    };
    const member = { ...owner, me: me('member'), runsHome: false };

    await render(<template><HomePage @model={{owner}} /></template>);

    assert.dom('[data-test-empty-state="inbox"]').exists();
    assert.dom('[data-test-change-requests]').doesNotExist();

    meals.requests = [changeRequest()];
    await render(<template><HomePage @model={{member}} /></template>);

    assert.dom('[data-test-empty-state="inbox"]').exists();
    assert.dom('[data-test-change-requests]').doesNotExist();
  });
});
