import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  LUNCH_ID,
  MARUF_ID,
  addAwayApi,
  awayChanged,
  awayDay,
  awayDaysApi,
  todaySession,
  type AwayFields,
} from 'colivo-web/tests/helpers/meals';
import AwayDialog from 'colivo-web/components/meals/away-dialog';

const TODAY = '2026-11-21';
const SESSIONS = [
  todaySession(LUNCH_ID, 'Lunch', '0', { locked: true }),
  todaySession('dinner', 'Dinner', '0'),
];

module('Integration | Component | meals/away-dialog', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('the away popup lists my away days with Change and Cancel', async function (assert) {
    // GIVEN Maruf is away 21–23 Nov, "Visiting family", and 2–4 Dec
    // WHEN  the away popup opens
    // THEN  each has a line, latest first as the API sends them, with its
    //       days, note, Change and Cancel
    worker.use(
      awayDaysApi([
        awayDay('away-2', '2026-12-02', '2026-12-04'),
        awayDay('away-1', '2026-11-21', '2026-11-23', {
          note: 'Visiting family',
        }),
      ]),
    );
    const close = () => {};

    await render(
      <template>
        <AwayDialog
          @today={{TODAY}}
          @sessions={{SESSIONS}}
          @onClose={{close}}
        />
      </template>,
    );

    assert
      .dom('[data-test-away-row="away-2"]')
      .hasText('2–4 Dec Change Cancel');
    assert
      .dom('[data-test-away-row="away-1"]')
      .hasText('21–23 Nov · Visiting family Change Cancel');
  });

  test('saving away days lists the meals left as they were', async function (assert) {
    // GIVEN it is 1 pm on 21 Nov; Maruf's lunch today has closed
    // WHEN  he says he's away from today to 23 Nov and saves
    // THEN  one add is sent; the popup stays open and says "Lunch today
    //       was already closed: ask to change."
    const sent: AwayFields[] = [];
    let closed = 0;
    worker.use(
      awayDaysApi([]),
      addAwayApi(
        awayChanged(awayDay('away-1', TODAY, '2026-11-23'), null, {
          skipped: [
            {
              membership_id: MARUF_ID,
              meal_session_id: LUNCH_ID,
              served_on: TODAY,
              reason: 'locked',
            },
          ],
        }),
        sent,
      ),
    );
    const close = () => (closed += 1);
    await render(
      <template>
        <AwayDialog
          @today={{TODAY}}
          @sessions={{SESSIONS}}
          @onClose={{close}}
        />
      </template>,
    );

    await fillIn('[data-test-away-to]', '2026-11-23');
    await click('[data-test-away-save]');

    assert.deepEqual(sent, [{ first_day: TODAY, last_day: '2026-11-23' }]);
    assert.strictEqual(closed, 0);
    assert
      .dom('[data-test-away-skipped]')
      .hasText('Lunch today was already closed: ask to change.');
  });
});
