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
  cancelAwayApi,
  changeAwayApi,
  refuseAwayApi,
  todaySession,
  type AwayChangeFields,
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

  test('Change fills the form with the away days and sends only what changed', async function (assert) {
    // GIVEN Maruf is away 23–25 Nov, "Visiting family"
    // WHEN  he presses Change, sets To 24 Nov and saves
    // THEN  the form shows 23 Nov, 25 Nov and the note; one change is sent,
    //       with only the new last day; nothing was left, so it closes
    const sent: AwayChangeFields[] = [];
    let closed = 0;
    const days = awayDay('away-1', '2026-11-23', '2026-11-25', {
      note: 'Visiting family',
    });
    worker.use(
      awayDaysApi([days]),
      changeAwayApi(
        awayChanged({ ...days, last_day: '2026-11-24' }, null),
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

    await click('[data-test-away-change="away-1"]');
    assert.dom('[data-test-away-from]').hasValue('2026-11-23');
    assert.dom('[data-test-away-to]').hasValue('2026-11-25');
    assert.dom('[data-test-away-note]').hasValue('Visiting family');
    await fillIn('[data-test-away-to]', '2026-11-24');
    await click('[data-test-away-save]');

    assert.deepEqual(sent, [{ last_day: '2026-11-24' }]);
    assert.strictEqual(closed, 1);
  });

  test('Cancel asks first, then cancels and the list loses them', async function (assert) {
    // GIVEN Maruf is away 23–25 Nov
    // WHEN  he presses Cancel, then confirms
    // THEN  he is asked "Cancel your away days 23–25 Nov?"; one cancel is
    //       sent for them; the list is read again and they are gone
    const sent: string[] = [];
    const days = awayDay('away-1', '2026-11-23', '2026-11-25');
    worker.use(
      awayDaysApi([days], []),
      cancelAwayApi(awayChanged({ ...days, status: 'cancelled' }, null), sent),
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

    await click('[data-test-away-cancel="away-1"]');
    assert
      .dom('[data-test-away-cancel-dialog]')
      .includesText('Cancel your away days 23–25 Nov?');
    assert.deepEqual(sent, []);
    await click('[data-test-confirm]');

    assert.deepEqual(sent, ['away-1']);
    assert.dom('[data-test-away-row="away-1"]').doesNotExist();
  });

  test("a refused save shows the API's message and keeps what was typed", async function (assert) {
    // GIVEN the API refuses away days: 400 for too long, 409 for overlap
    // WHEN  Maruf types To 23 Nov and "Visiting family" and saves
    // THEN  the popup stays open with the API's message, and his dates and
    //       note are still there
    const cases: Array<[number, string]> = [
      [
        400,
        'Away days are at most 92 days. Deactivate a member who is leaving.',
      ],
      [409, 'Maruf is already away 21–23 Nov 2026.'],
    ];
    const close = () => {};
    for (const [status, message] of cases) {
      worker.use(refuseAwayApi(status, message));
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
      await fillIn('[data-test-away-note]', 'Visiting family');
      await click('[data-test-away-save]');

      assert.dom('[data-test-away-refusal]').hasText(message, String(status));
      assert.dom('[data-test-away-to]').hasValue('2026-11-23');
      assert.dom('[data-test-away-note]').hasValue('Visiting family');
    }
  });

  test("I'm away takes days before today, which wait for the owner or a manager", async function (assert) {
    // GIVEN Maruf has no away days; today is 21 Nov
    // WHEN  the away popup opens
    // THEN  From has no earliest day, and the popup says "Days before
    //       today wait for the owner or a manager."
    worker.use(awayDaysApi([]));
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

    assert.dom('[data-test-away-from]').doesNotHaveAttribute('min');
    assert
      .dom('[data-test-away-dialog]')
      .includesText('Days before today wait for the owner or a manager.');
  });

  test('waiting away days can only be cancelled, and declined ones not at all', async function (assert) {
    // GIVEN Maruf's away days: 2–4 Dec, 18–19 Nov waiting for an answer,
    //       and 10–11 Nov declined
    // WHEN  the away popup opens
    // THEN  2–4 Dec has Change and Cancel; 18–19 Nov says "Waiting for the
    //       owner or a manager" with Cancel only; 10–11 Nov says
    //       "Declined" with no buttons
    worker.use(
      awayDaysApi([
        awayDay('away-3', '2026-12-02', '2026-12-04'),
        awayDay('away-2', '2026-11-18', '2026-11-19', { status: 'pending' }),
        awayDay('away-1', '2026-11-10', '2026-11-11', { status: 'declined' }),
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
      .dom('[data-test-away-row="away-3"]')
      .hasText('2–4 Dec Change Cancel');
    assert
      .dom('[data-test-away-row="away-2"]')
      .hasText('18–19 Nov Waiting for the owner or a manager Cancel');
    assert.dom('[data-test-away-row="away-1"]').hasText('10–11 Nov Declined');
  });

  test('a guest meals field per session sends only the counts typed', async function (assert) {
    // GIVEN Lunch and Dinner are on; Maruf is away 23–25 Nov
    // WHEN  he adds away days to 23 Nov, or changes his 23–25 Nov, typing 1
    //       guest meal at Dinner and nothing at Lunch, and saves
    // THEN  the form has "Guest meals · Lunch" and "Guest meals · Dinner";
    //       what is sent has Dinner's 1 guest meal only
    const dinner = [{ meal_session_id: 'dinner', guests: '1' }];
    const days = awayDay('away-1', '2026-11-23', '2026-11-25');
    const cases: Array<['add' | 'change', object]> = [
      ['add', { first_day: TODAY, last_day: '2026-11-23', guests: dinner }],
      ['change', { guests: dinner }],
    ];
    const close = () => {};
    for (const [action, expected] of cases) {
      const added: AwayFields[] = [];
      const changed: AwayChangeFields[] = [];
      worker.use(
        awayDaysApi([days]),
        addAwayApi(awayChanged(days, null), added),
        changeAwayApi(awayChanged(days, null), changed),
      );
      await render(
        <template>
          <AwayDialog
            @today={{TODAY}}
            @sessions={{SESSIONS}}
            @onClose={{close}}
          />
        </template>,
      );

      if (action === 'change') {
        await click('[data-test-away-change="away-1"]');
      } else {
        await fillIn('[data-test-away-to]', '2026-11-23');
      }
      assert
        .dom(`[data-test-away-guests="${LUNCH_ID}"]`)
        .exists(`${action}: Lunch`);
      assert
        .dom('[data-test-away-guests-label="dinner"]')
        .hasText('Guest meals · Dinner', action);
      await fillIn('[data-test-away-guests="dinner"]', '1');
      await click('[data-test-away-save]');

      assert.deepEqual([...added, ...changed], [expected], action);
    }
  });

  test("a member's days before today have no guest meals fields", async function (assert) {
    // GIVEN it is 21 Nov
    // WHEN  Maruf sets From to 19 Nov, days that wait for an answer
    // THEN  the guest meals fields go; From today again, they are back
    worker.use(awayDaysApi([]));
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

    await fillIn('[data-test-away-from]', '2026-11-19');
    assert.dom('[data-test-away-guests]').doesNotExist();
    await fillIn('[data-test-away-from]', TODAY);
    assert.dom('[data-test-away-guests]').exists({ count: 2 });
  });
});
