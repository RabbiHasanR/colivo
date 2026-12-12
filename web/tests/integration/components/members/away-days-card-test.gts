import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { requestLog } from 'colivo-web/tests/helpers/requests';
import { member } from 'colivo-web/tests/helpers/members';
import {
  addAwayApi,
  awayChanged,
  awayDay,
  cancelAwayApi,
  changeAwayApi,
  mealSessionsApi,
  type AwayChangeFields,
  type AwayFields,
} from 'colivo-web/tests/helpers/meals';
import AwayDaysCard from 'colivo-web/components/members/away-days-card';

const MARUF = member();
/** 21 Nov 2026, mid-morning in Dhaka. */
const NOW = new Date('2026-11-21T04:00:00Z');

module('Integration | Component | members/away-days-card', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test("lists the member's away days latest first, with who added them", async function (assert) {
    // GIVEN Maruf's away days 25-27 Nov, added by Rabbi Hasan, "Visiting
    //       family", and 2-3 Nov, added by Maruf
    // WHEN  the card is rendered
    // THEN  the rows read "25–27 Nov 2026 · Visiting family", "Added by
    //       Rabbi Hasan", then "2–3 Nov 2026", "Added by Maruf", each with
    //       Change and Cancel
    const list = [
      awayDay('late', '2026-11-25', '2026-11-27', {
        membership_id: MARUF.id,
        note: 'Visiting family',
        added_by: 'Rabbi Hasan',
      }),
      awayDay('early', '2026-11-02', '2026-11-03', {
        membership_id: MARUF.id,
      }),
    ];

    await render(
      <template>
        <AwayDaysCard @member={{MARUF}} @away={{list}} @now={{NOW}} />
      </template>,
    );

    const rows = [...document.querySelectorAll('[data-test-away-row]')];
    assert.deepEqual(
      rows.map((row) => row.getAttribute('data-test-away-row')),
      ['late', 'early'],
    );
    assert
      .dom('[data-test-away-row="late"] [data-test-away-days-text]')
      .hasText('25–27 Nov 2026 · Visiting family');
    assert
      .dom('[data-test-away-row="late"] [data-test-away-added-by]')
      .hasText('Added by Rabbi Hasan');
    assert
      .dom('[data-test-away-row="early"] [data-test-away-days-text]')
      .hasText('2–3 Nov 2026');
    assert.dom('[data-test-away-change="early"]').hasText('Change');
    assert.dom('[data-test-away-cancel="early"]').hasText('Cancel');
  });

  test('says when the member has no away days', async function (assert) {
    // GIVEN Maruf has no away days
    // WHEN  the card is rendered
    // THEN  it reads "No away days." with Add away days
    const list: never[] = [];

    await render(
      <template>
        <AwayDaysCard @member={{MARUF}} @away={{list}} @now={{NOW}} />
      </template>,
    );

    assert.dom('[data-test-away-none]').hasText('No away days.');
    assert.dom('[data-test-away-add]').hasText('Add away days');
  });

  test('Add away days adds them for the member, past days allowed', async function (assert) {
    // GIVEN Maruf has no away days; it is 21 Nov
    // WHEN  Add away days is pressed, From set to 18 Nov, To to 19 Nov, and
    //       Save
    // THEN  the popup is "Add Maruf's away days", From starts on 21 Nov
    //       with no earliest day; one add is sent for Maruf, 18-19 Nov;
    //       the popup closes and the row shows from the answer, with
    //       nothing read
    const sent: AwayFields[] = [];
    const log = requestLog();
    const added = awayDay('new', '2026-11-18', '2026-11-19', {
      membership_id: MARUF.id,
      added_by: 'Rabbi Hasan',
    });
    worker.use(
      log.handler,
      addAwayApi(awayChanged(added, null), sent),
      ...mealSessionsApi(),
    );
    const list: never[] = [];
    await render(
      <template>
        <AwayDaysCard @member={{MARUF}} @away={{list}} @now={{NOW}} />
      </template>,
    );

    await click('[data-test-away-add]');
    assert
      .dom('[data-test-away-form-dialog] h2')
      .hasText("Add Maruf's away days");
    assert.dom('[data-test-away-from]').hasValue('2026-11-21');
    assert.dom('[data-test-away-from]').doesNotHaveAttribute('min');
    await fillIn('[data-test-away-from]', '2026-11-18');
    await fillIn('[data-test-away-to]', '2026-11-19');
    await click('[data-test-away-save]');

    assert.deepEqual(sent, [
      {
        membership_id: MARUF.id,
        first_day: '2026-11-18',
        last_day: '2026-11-19',
      },
    ]);
    assert.deepEqual(await log.sent(), ['GET meal-sessions', 'POST away-days']);
    assert.dom('[data-test-away-form-dialog]').doesNotExist();
    assert
      .dom('[data-test-away-row="new"] [data-test-away-days-text]')
      .hasText('18–19 Nov 2026');
  });

  test('Change sends only what differs and the row shows the answer', async function (assert) {
    // GIVEN Maruf's away days 25-27 Nov, "Visiting family"
    // WHEN  Change is pressed on them, From set to 18 Nov, and Save
    // THEN  the popup is "Change Maruf's away days", filled with 25-27 Nov
    //       and the note; only the first day is sent; the row reads
    //       "18–27 Nov 2026 · Visiting family" from the answer
    const sent: AwayChangeFields[] = [];
    const days = awayDay('a1', '2026-11-25', '2026-11-27', {
      membership_id: MARUF.id,
      note: 'Visiting family',
    });
    const changed = { ...days, first_day: '2026-11-18' };
    worker.use(
      changeAwayApi(awayChanged(changed, null), sent),
      ...mealSessionsApi(),
    );
    const list = [days];
    await render(
      <template>
        <AwayDaysCard @member={{MARUF}} @away={{list}} @now={{NOW}} />
      </template>,
    );

    await click('[data-test-away-change="a1"]');
    assert
      .dom('[data-test-away-form-dialog] h2')
      .hasText("Change Maruf's away days");
    assert.dom('[data-test-away-to]').hasValue('2026-11-27');
    assert.dom('[data-test-away-note]').hasValue('Visiting family');
    await fillIn('[data-test-away-from]', '2026-11-18');
    await click('[data-test-away-save]');

    assert.deepEqual(sent, [{ first_day: '2026-11-18' }]);
    assert
      .dom('[data-test-away-row="a1"] [data-test-away-days-text]')
      .hasText('18–27 Nov 2026 · Visiting family');
  });

  test('Cancel asks first, then the row goes', async function (assert) {
    // GIVEN Maruf's away days 18-19 Nov
    // WHEN  Cancel is pressed on them, then Cancel them
    // THEN  it asks "Cancel Maruf's away days 18–19 Nov?"; one cancel is
    //       sent; the row goes from the answer, with nothing read
    const sent: string[] = [];
    const log = requestLog();
    const days = awayDay('a1', '2026-11-18', '2026-11-19', {
      membership_id: MARUF.id,
    });
    const cancelled = { ...days, status: 'cancelled' as const };
    worker.use(log.handler, cancelAwayApi(awayChanged(cancelled, null), sent));
    const list = [days];
    await render(
      <template>
        <AwayDaysCard @member={{MARUF}} @away={{list}} @now={{NOW}} />
      </template>,
    );

    await click('[data-test-away-cancel="a1"]');
    assert
      .dom('[data-test-away-cancel-dialog] h2')
      .hasText("Cancel Maruf's away days 18–19 Nov?");
    await click('[data-test-confirm]');

    assert.deepEqual(sent, ['a1']);
    assert.deepEqual(await log.sent(), ['POST away-days/a1/cancel']);
    assert.dom('[data-test-away-cancel-dialog]').doesNotExist();
    assert.dom('[data-test-away-row="a1"]').doesNotExist();
    assert.dom('[data-test-away-none]').exists();
  });

  test('waiting away days can only be cancelled, and declined ones not at all', async function (assert) {
    // GIVEN Maruf's away days 18–19 Nov, waiting for an answer, and 10–11
    //       Nov, declined
    // WHEN  the card is rendered
    // THEN  18–19 Nov says "Waiting for the owner or a manager" with
    //       Cancel only; 10–11 Nov says "Declined" with no buttons
    const list = [
      awayDay('waiting', '2026-11-18', '2026-11-19', {
        membership_id: MARUF.id,
        status: 'pending',
      }),
      awayDay('declined', '2026-11-10', '2026-11-11', {
        membership_id: MARUF.id,
        status: 'declined',
      }),
    ];

    await render(
      <template>
        <AwayDaysCard @member={{MARUF}} @away={{list}} @now={{NOW}} />
      </template>,
    );

    assert
      .dom('[data-test-away-row="waiting"] [data-test-away-status]')
      .hasText('Waiting for the owner or a manager');
    assert.dom('[data-test-away-change="waiting"]').doesNotExist();
    assert.dom('[data-test-away-cancel="waiting"]').hasText('Cancel');
    assert
      .dom('[data-test-away-row="declined"] [data-test-away-status]')
      .hasText('Declined');
    assert.dom('[data-test-away-row="declined"] button').doesNotExist();
  });
});
