import { module, test } from 'qunit';
import { click, fillIn, visit } from '@ember/test-helpers';
import { setupApplicationTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { loggedInAs, newHomeSetup } from 'colivo-web/tests/helpers/accounts';
import {
  DINNER_ID,
  LUNCH_ID,
  MARUF_ID,
  RABBI_ID,
  addAwayApi,
  awayChanged,
  awayDay,
  awayDaysApi,
  todayMember,
  todaysMeals,
  todaysMealsApi,
  type AwayFields,
} from 'colivo-web/tests/helpers/meals';

module('Acceptance | away days', function (hooks) {
  setupApplicationTest(hooks);
  setupMsw(hooks, newHomeSetup);

  test.todo(
    "acceptance: a member says they're away and Home shows it",
    async function (assert) {
      // GIVEN Maruf (a member) is on Home on 21 Nov; Rabbi and he eat lunch
      //       and dinner, and nobody is away
      // WHEN  he opens I'm away…, sets To 23 Nov and the note "Visiting
      //       family", and saves
      // THEN  his away days are read when the popup opens, and one add is
      //       sent, from today to 23 Nov with the note; the popup closes;
      //       Home says "Away today: Maruf, until 23 Nov", his lunch and
      //       dinner read 0 with ✗ pressed and he is told he's away, all from
      //       the answer, with nothing read again
      const sent: AwayFields[] = [];
      const log = requestLog();
      const before = todaysMeals({
        members: [
          todayMember(MARUF_ID, 'Maruf', ['1.0', '0'], ['1.0', '0'], '2'),
          todayMember(RABBI_ID, 'Rabbi Hasan', ['1.0', '0'], ['1.0', '0'], '2'),
        ],
        my_membership_id: MARUF_ID,
      });
      const away = todayMember(MARUF_ID, 'Maruf', ['0', '0'], ['0', '0'], '0');
      away.meals = away.meals.map((meal) => ({ ...meal, sure: true }));
      const after = todaysMeals({
        members: [away, before.members[1]!],
        my_membership_id: MARUF_ID,
      });
      const days = awayDay('away-1', '2026-11-21', '2026-11-23', {
        note: 'Visiting family',
      });
      worker.use(
        log.handler,
        loggedInAs('member'),
        todaysMealsApi(before),
        awayDaysApi([]),
        addAwayApi(awayChanged(days, after), sent),
      );
      await visit('/');
      assert.dom('[data-test-away-today]').doesNotExist();
      log.clear();

      await click('[data-test-away-days]');
      assert.dom('[data-test-away-from]').hasValue('2026-11-21');
      await fillIn('[data-test-away-to]', '2026-11-23');
      await fillIn('[data-test-away-note]', 'Visiting family');
      await click('[data-test-away-save]');

      assert.deepEqual(await log.sent(), ['GET away-days', 'POST away-days']);
      assert.deepEqual(sent, [
        {
          first_day: '2026-11-21',
          last_day: '2026-11-23',
          note: 'Visiting family',
        },
      ]);
      assert.dom('[data-test-away-dialog]').doesNotExist();
      assert
        .dom('[data-test-away-today]')
        .hasText('Away today: Maruf, until 23 Nov');
      for (const id of [LUNCH_ID, DINNER_ID]) {
        assert
          .dom(`[data-test-my-meals] [data-test-count="${id}"]`)
          .hasText('0');
      }
      assert
        .dom('[data-test-my-away]')
        .hasText("You're away until 23 Nov. Shorten your away days first.");
    },
  );
});
