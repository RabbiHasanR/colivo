import { module, test } from 'qunit';
import { click, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { membersApi } from 'colivo-web/tests/helpers/members';
import { roomsApi } from 'colivo-web/tests/helpers/rooms';
import { http, HttpResponse } from 'msw';
import { TAB_HOME_KEY } from 'colivo-web/services/current-home';
import {
  homesApi,
  loggedInAs,
  newHomeSetup,
  OUR_FLAT_ID,
} from 'colivo-web/tests/helpers/accounts';
import {
  DINNER_ID,
  HIJAM_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  saveMealsApi,
  todaySession,
  todayMember,
  todaysMeals,
  todaysMealsApi,
  type MealEntryFields,
} from 'colivo-web/tests/helpers/meals';

module('Acceptance | today’s meals', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test('acceptance: member sets their lunch on Home and sees Cook for', async function (assert) {
    // GIVEN Maruf (member) is logged in; today Rabbi has lunch 1, Maruf 0
    // WHEN  he presses + twice on lunch in My meals today (half a meal each)
    // THEN  one save is sent and nothing read after it; Today's meals shows
    //       his lunch 1, his total 2 and lunch's Cook for 2, from its answer
    const log = requestLog();
    worker.use(
      log.handler,
      loggedInAs('member', { id: MARUF_ID }),
      todaysMealsApi(
        todaysMeals({
          sessions: [
            todaySession(LUNCH_ID, 'Lunch', '1'),
            todaySession(DINNER_ID, 'Dinner', '2'),
          ],
          cook_for_total: '3',
          members: [
            todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['1', '0'], '1'),
            todayMember(RABBI_ID, 'Rabbi Hasan', ['1', '0'], ['1', '0'], '2'),
          ],
          my_membership_id: MARUF_ID,
        }),
      ),
      saveMealsApi({ member_total: '2', cook_for: '2', cook_for_total: '4' }),
    );
    await visit('/');
    log.clear();

    await Promise.all([
      click(`[data-test-my-meals] [data-test-more="${LUNCH_ID}"]`),
      click(`[data-test-my-meals] [data-test-more="${LUNCH_ID}"]`),
    ]);

    assert.deepEqual(await log.sent(), ['PUT meal-entries']);
    assert.dom(`[data-test-meal="${MARUF_ID}:${LUNCH_ID}"]`).hasText('1');
    assert.dom(`[data-test-member-total="${MARUF_ID}"]`).hasText('2');
    assert.dom(`[data-test-cook-for="${LUNCH_ID}"]`).hasText('2');
    assert.dom('[data-test-cook-for-total]').hasText('4');
  });

  test('acceptance: member adds a guest to dinner on Home', async function (assert) {
    // GIVEN Maruf (member) is logged in, living with Rabbi; his dinner
    //       today is 1, no guests
    // WHEN  he presses Guests + twice on dinner in My meals today
    // THEN  one save is sent with own 1 and guests 1; his Guests reads 1
    //       and Today's meals shows his dinner as 1+1, from its answer
    const sent: MealEntryFields[] = [];
    worker.use(
      loggedInAs('member', { id: MARUF_ID }),
      todaysMealsApi(
        todaysMeals({
          members: [
            todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['1', '0'], '1'),
            todayMember(RABBI_ID, 'Rabbi Hasan', ['0', '0'], ['1', '0'], '1'),
          ],
          my_membership_id: MARUF_ID,
        }),
      ),
      saveMealsApi(
        { member_total: '2', cook_for: '2', cook_for_total: '2' },
        sent,
      ),
    );
    await visit('/');

    await Promise.all([
      click(`[data-test-my-meals] [data-test-more="guests:${DINNER_ID}"]`),
      click(`[data-test-my-meals] [data-test-more="guests:${DINNER_ID}"]`),
    ]);

    assert.deepEqual(
      sent.map(({ own, guests }) => [own, guests]),
      [['1', '1']],
    );
    assert
      .dom(`[data-test-my-meals] [data-test-count="guests:${DINNER_ID}"]`)
      .hasText('1');
    assert.dom(`[data-test-meal="${MARUF_ID}:${DINNER_ID}"]`).hasText('1+1');
  });

  test('acceptance: member logs two own lunches', async function (assert) {
    // GIVEN Maruf (member) is logged in; his lunch today is 0
    // WHEN  he presses + four times on lunch in My meals today
    // THEN  one save is sent with own 2, and Today's meals shows his lunch 2
    //       and lunch's Cook for 2, from its answer (Rabbi lives there too)
    const sent: MealEntryFields[] = [];
    worker.use(
      loggedInAs('member', { id: MARUF_ID }),
      todaysMealsApi(
        todaysMeals({
          members: [
            todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0'),
            todayMember(RABBI_ID, 'Rabbi Hasan', ['0', '0'], ['0', '0'], '0'),
          ],
          my_membership_id: MARUF_ID,
        }),
      ),
      saveMealsApi(
        { member_total: '2', cook_for: '2', cook_for_total: '2' },
        sent,
      ),
    );
    await visit('/');

    await Promise.all(
      [1, 2, 3, 4].map(() =>
        click(`[data-test-my-meals] [data-test-more="${LUNCH_ID}"]`),
      ),
    );

    assert.deepEqual(
      sent.map(({ own }) => own),
      ['2'],
    );
    assert.dom(`[data-test-meal="${MARUF_ID}:${LUNCH_ID}"]`).hasText('2');
    assert.dom(`[data-test-cook-for="${LUNCH_ID}"]`).hasText('2');
  });

  test("after switching home, Home shows the second home's meals, never the first's", async function (assert) {
    // GIVEN Rabbi lives in Our Flat with Maruf, and in Green House with
    //       Hijam; he opened Home, then Members, in Our Flat
    // WHEN  he switches to Green House from Members
    // THEN  Home shows Hijam's meals, and not Maruf's
    worker.use(
      ...homesApi(undefined, { loggedIn: true }),
      ...membersApi(),
      ...roomsApi(),
      http.get('*/api/v1/meals/today', ({ request }) => {
        const inOurFlat = request.headers.get('X-Colivo-Home') === OUR_FLAT_ID;
        const [id, name] = inOurFlat
          ? [MARUF_ID, 'Maruf']
          : [HIJAM_ID, 'Hijam'];
        return HttpResponse.json({
          success: true,
          message: "Today's meals",
          data: todaysMeals({
            members: [
              todayMember(id, name, ['1', '0'], ['1', '0'], '2'),
              todayMember(RABBI_ID, 'Rabbi Hasan', ['1', '0'], ['1', '0'], '2'),
            ],
            my_membership_id: RABBI_ID,
          }),
        });
      }),
    );
    sessionStorage.setItem(TAB_HOME_KEY, OUR_FLAT_ID);
    await visit('/');
    assert.dom(`[data-test-member-name="${MARUF_ID}"]`).exists();
    await visit('/members');

    await click('[data-test-home-switcher]');
    await click('[data-test-home-switch="Green House"]');

    assert.dom(`[data-test-member-name="${HIJAM_ID}"]`).hasText('Hijam');
    assert.dom(`[data-test-member-name="${MARUF_ID}"]`).doesNotExist();
  });

  test("an owner who doesn't live in the home has no My meals today", async function (assert) {
    // GIVEN Rabbi owns Our Flat but doesn't live there; Maruf and Hijam do
    // WHEN  he opens Home
    // THEN  Today's meals shows them, and there is no My meals today
    worker.use(
      loggedInAs('owner'),
      todaysMealsApi(
        todaysMeals({
          members: [
            todayMember(HIJAM_ID, 'Hijam', ['1', '0'], ['1', '0'], '2'),
            todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['1', '0'], '1'),
          ],
          my_membership_id: null,
        }),
      ),
    );

    await visit('/');

    assert.dom('[data-test-todays-meals]').exists();
    assert.dom('[data-test-my-meals]').doesNotExist();
  });
});
