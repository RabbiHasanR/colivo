import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { member } from 'colivo-web/tests/helpers/members';
import {
  DINNER_ID,
  LUNCH_ID,
  mealSessionsApi,
} from 'colivo-web/tests/helpers/meals';
import type { Stays, StaysChanged } from 'colivo-web/services/members';
import StaysCard from 'colivo-web/components/members/stays-card';

const MARUF = member();
/** 10 Dec 2026, mid-morning in Dhaka. */
const NOW = new Date('2026-12-10T04:00:00Z');

/** Maruf lived here from 1 Sep and left on 2 Dec. */
const LEFT: Stays = {
  editable: true,
  stays: [{ id: 's1', starts_on: '2026-09-01', ends_on: '2026-12-02' }],
};

/** `PATCH` of a stay answered with `answer`; what was sent goes in `sent`. */
function changeStayApi(answer: StaysChanged, sent: unknown[] = []) {
  const changed = http.patch(
    '*/api/v1/members/:id/stays/:stayId',
    async ({ params, request }) => {
      sent.push([params['id'], params['stayId'], await request.json()]);
      return HttpResponse.json({
        success: true,
        message: 'Stay changed',
        data: answer,
      });
    },
  );
  return [changed];
}

/** Maruf left on 2 Dec by mistake and came back on 3 Dec. */
const CAME_BACK: Stays = {
  editable: true,
  stays: [
    { id: 's2', starts_on: '2026-12-03', ends_on: null },
    { id: 's1', starts_on: '2026-09-01', ends_on: '2026-12-02' },
  ],
};

/** Undo leaving answered with `answer`; the stays undone go in `sent`. */
function undoLeavingApi(answer: StaysChanged, sent: unknown[] = []) {
  const undone = http.post(
    '*/api/v1/members/:id/stays/:stayId/undo-leaving',
    async ({ params, request }) => {
      sent.push([params['id'], params['stayId'], await request.json()]);
      return HttpResponse.json({
        success: true,
        message: 'Leaving undone',
        data: answer,
      });
    },
  );
  return [undone];
}

module('Integration | Component | members/stays-card', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);
  // Change dates and Undo leaving read the meal sessions as they open.
  hooks.beforeEach(() => worker.use(...mealSessionsApi()));

  test('shows one row per stay in the order given, and "No stays" for none', async function (assert) {
    // GIVEN Maruf came back on 3 Dec after leaving on 2 Dec, and someone
    //       who never lived here
    // WHEN  the card shows each
    // THEN  Maruf's stays are listed as the API sent them, latest first,
    //       each to its last day here, with the day away between; the other
    //       card says "No stays"
    const twoStays: Stays = {
      editable: true,
      stays: [
        { id: 's2', starts_on: '2026-12-03', ends_on: null },
        { id: 's1', starts_on: '2026-09-01', ends_on: '2026-12-02' },
      ],
    };
    const none: Stays = { editable: true, stays: [] };
    await render(
      <template>
        <div data-test-two><StaysCard
            @member={{MARUF}}
            @stays={{twoStays}}
          /></div>
        <div data-test-none><StaysCard
            @member={{MARUF}}
            @stays={{none}}
          /></div>
      </template>,
    );

    const rows = [
      ...document.querySelectorAll('[data-test-two] [data-test-stay]'),
    ];
    assert.deepEqual(
      rows.map((row) => row.textContent?.trim()),
      ['3 Dec 2026 – now', '1 Sep 2026 – 1 Dec 2026'],
    );
    assert.dom('[data-test-two] [data-test-moved-out]').hasText('2 Dec 2026');
    assert.dom('[data-test-none] [data-test-stay]').doesNotExist();
    assert.dom('[data-test-none] [data-test-no-stays]').hasText('No stays');
  });

  test("Change dates opens with the stay's dates, sends only what changed, and shows the answer", async function (assert) {
    // GIVEN Maruf lived here from 1 Sep and left on 2 Dec
    // WHEN  the owner presses Change dates and moves his last day here from
    //       1 Dec to 3 Dec, saying he ate dinner on 3 Dec
    // THEN  the dialog opened with his start and last day, then asked for
    //       the meals of 2 and 3 Dec; the day he left, 4 Dec, is sent with
    //       that dinner; the dialog closes and the card shows the answer
    const sent: unknown[] = [];
    worker.use(
      ...changeStayApi(
        {
          editable: true,
          stays: [{ id: 's1', starts_on: '2026-09-01', ends_on: '2026-12-04' }],
          member: { ...MARUF, status: 'inactive' },
          meals_written: '0',
          meals_removed: '0',
        },
        sent,
      ),
    );
    await render(
      <template>
        <StaysCard @member={{MARUF}} @stays={{LEFT}} @now={{NOW}} />
      </template>,
    );

    await click('[data-test-change-stay]');
    assert.dom('[data-test-stay-meals]').doesNotExist();
    assert.dom('[data-test-stay-starts-on]').hasValue('2026-09-01');
    assert.dom('[data-test-stay-ends-on]').hasValue('2026-12-01');
    await fillIn('[data-test-stay-ends-on]', '2026-12-03');
    assert.deepEqual(
      [...document.querySelectorAll('[data-test-stay-meals-day]')].map((row) =>
        row.textContent?.trim(),
      ),
      ['2 Dec 2026', '3 Dec 2026'],
    );
    await fillIn('[data-test-stay-meal-own="2026-12-03 Dinner"]', '1');
    await click('[data-test-change-stay-save]');

    assert.deepEqual(sent, [
      [
        MARUF.id,
        's1',
        {
          ends_on: '2026-12-04',
          meals: [
            {
              served_on: '2026-12-03',
              meal_session_id: DINNER_ID,
              own: 1,
              guests: 0,
            },
          ],
        },
      ],
    ]);
    assert.dom('[data-test-change-stay-dialog]').doesNotExist();
    assert.dom('[data-test-stay]').hasText('1 Sep 2026 – 3 Dec 2026');
  });

  test('a refused change shows its message in the dialog, which stays open', async function (assert) {
    // GIVEN Maruf came back on 3 Dec, and the API refuses an overlap
    // WHEN  the owner moves the day he left (2 Dec) to 5 Dec and saves
    // THEN  the dialog says why and stays open; the card is unchanged
    const refusal = 'This overlaps their stay from 3 Dec 2026.';
    worker.use(
      http.patch('*/api/v1/members/:id/stays/:stayId', () =>
        HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 400 },
        ),
      ),
    );
    await render(
      <template><StaysCard @member={{MARUF}} @stays={{LEFT}} /></template>,
    );

    await click('[data-test-change-stay]');
    await fillIn('[data-test-stay-ends-on]', '2026-12-05');
    await click('[data-test-change-stay-save]');

    assert.dom('[data-test-change-stay-error]').hasText(refusal);
    assert.dom('[data-test-change-stay-dialog]').exists();
    assert.dom('[data-test-stay]').hasText('1 Sep 2026 – 1 Dec 2026');
  });

  test('shows no Change dates when the viewer may not change the stays', async function (assert) {
    // GIVEN a manager looking at another manager's stays (not editable)
    // WHEN  the card shows them
    // THEN  the stay is listed with no Change dates
    const readOnly: Stays = { ...LEFT, editable: false };
    await render(
      <template><StaysCard @member={{MARUF}} @stays={{readOnly}} /></template>,
    );

    assert.dom('[data-test-stay]').hasText('1 Sep 2026 – 1 Dec 2026');
    assert.dom('[data-test-change-stay]').doesNotExist();
  });

  test('after a save the card says how many meals were written, and nothing for none', async function (assert) {
    // GIVEN Maruf lived here from 1 Sep and left on 2 Dec
    // WHEN  the owner moves the day he left to 3 Dec, which writes 1 meal;
    //       then to 4 Dec, which writes none (that day's session is open)
    // THEN  the card says "1 meal written.", then says nothing
    const answer = (endsOn: string, written: string): StaysChanged => ({
      editable: true,
      stays: [{ id: 's1', starts_on: '2026-09-01', ends_on: endsOn }],
      member: { ...MARUF, status: 'inactive' },
      meals_written: written,
      meals_removed: '0',
    });
    worker.use(...changeStayApi(answer('2026-12-03', '1')));
    await render(
      <template><StaysCard @member={{MARUF}} @stays={{LEFT}} /></template>,
    );

    await click('[data-test-change-stay]');
    await fillIn('[data-test-stay-ends-on]', '2026-12-03');
    await click('[data-test-change-stay-save]');
    assert.dom('[data-test-stays-result]').hasText('1 meal written.');

    worker.use(...changeStayApi(answer('2026-12-04', '0')));
    await click('[data-test-change-stay]');
    await fillIn('[data-test-stay-ends-on]', '2026-12-04');
    await click('[data-test-change-stay-save]');
    assert.dom('[data-test-stays-result]').doesNotExist();
  });

  test('the dialog warns that meals outside the new dates go, and the card says how many', async function (assert) {
    // GIVEN Maruf lived here from 1 Sep and left on 2 Dec
    // WHEN  the owner opens Change dates and moves his start to 3 Sep, which
    //       removes his 2 meals on 1 and 2 Sep
    // THEN  the dialog warns before the save; the card says "2 meals removed."
    worker.use(
      ...changeStayApi({
        editable: true,
        stays: [{ id: 's1', starts_on: '2026-09-03', ends_on: '2026-12-02' }],
        member: { ...MARUF, status: 'inactive' },
        meals_written: '0',
        meals_removed: '2',
      }),
    );
    await render(
      <template><StaysCard @member={{MARUF}} @stays={{LEFT}} /></template>,
    );

    await click('[data-test-change-stay]');
    assert
      .dom('[data-test-change-stay-warning]')
      .hasText('Meals on days outside the new dates are removed.');
    await fillIn('[data-test-stay-starts-on]', '2026-09-03');
    await click('[data-test-change-stay-save]');

    assert.dom('[data-test-stays-result]').hasText('2 meals removed.');
  });

  test('Undo leaving joins a stay with the next one and shows the answer', async function (assert) {
    // GIVEN Maruf left on 2 Dec by mistake and came back on 3 Dec
    // WHEN  the owner presses Undo leaving, says he ate 1 lunch with 1 guest
    //       on 2 Dec, and confirms
    // THEN  the dialog said the two become one and asked for 2 Dec's meals;
    //       that stay is sent once with the lunch; the card shows one stay
    //       from 1 Sep and says 2 meals were written
    const sent: unknown[] = [];
    worker.use(
      ...undoLeavingApi(
        {
          editable: true,
          stays: [{ id: 's1', starts_on: '2026-09-01', ends_on: null }],
          member: MARUF,
          meals_written: '2',
          meals_removed: '0',
        },
        sent,
      ),
    );
    await render(
      <template><StaysCard @member={{MARUF}} @stays={{CAME_BACK}} /></template>,
    );

    await click('[data-test-undo-leaving]');
    assert
      .dom('[data-test-undo-leaving-dialog]')
      .includesText(
        'This stay and the next one become one. The days between come back.',
      );
    assert.dom('[data-test-stay-meals-day]').hasText('2 Dec 2026');
    await fillIn('[data-test-stay-meal-own="2026-12-02 Lunch"]', '1');
    await fillIn('[data-test-stay-meal-guests="2026-12-02 Lunch"]', '1');
    await click('[data-test-undo-leaving-dialog] [data-test-confirm]');

    assert.deepEqual(sent, [
      [
        MARUF.id,
        's1',
        {
          meals: [
            {
              served_on: '2026-12-02',
              meal_session_id: LUNCH_ID,
              own: 1,
              guests: 1,
            },
          ],
        },
      ],
    ]);
    assert.dom('[data-test-undo-leaving-dialog]').doesNotExist();
    assert.dom('[data-test-stay]').exists({ count: 1 });
    assert.dom('[data-test-stay]').hasText('1 Sep 2026 – now');
    assert.dom('[data-test-stays-result]').hasText('2 meals written.');
  });

  test('Undo leaving on the last stay says they are back, and shows it open', async function (assert) {
    // GIVEN Maruf left on 2 Dec by mistake and hasn't come back
    // WHEN  the owner presses Undo leaving on 10 Dec and confirms
    // THEN  the dialog said Maruf is active again and asked for the meals of
    //       2 to 9 Dec (today counts usual meals); the card shows his stay
    //       open from 1 Sep
    worker.use(
      ...undoLeavingApi({
        editable: true,
        stays: [{ id: 's1', starts_on: '2026-09-01', ends_on: null }],
        member: MARUF,
        meals_written: '0',
        meals_removed: '0',
      }),
    );
    await render(
      <template>
        <StaysCard @member={{MARUF}} @stays={{LEFT}} @now={{NOW}} />
      </template>,
    );

    await click('[data-test-undo-leaving]');
    assert
      .dom('[data-test-undo-leaving-dialog]')
      .includesText('Maruf is active again and can log in.');
    const days = [...document.querySelectorAll('[data-test-stay-meals-day]')];
    assert.deepEqual(
      [days[0]?.textContent?.trim(), days.at(-1)?.textContent?.trim()],
      ['2 Dec 2026', '9 Dec 2026'],
    );
    assert.strictEqual(days.length, 8);
    await click('[data-test-undo-leaving-dialog] [data-test-confirm]');

    assert.dom('[data-test-stay]').hasText('1 Sep 2026 – now');
  });

  test('a refused Undo leaving shows its message in the dialog, which stays open', async function (assert) {
    // GIVEN Maruf left Room B on 2 Dec, and Sumi took his bed since
    // WHEN  the owner undoes his leaving
    // THEN  the dialog says the room is full now and stays open; the card is
    //       unchanged
    const refusal = 'Room B is full now.';
    worker.use(
      http.post('*/api/v1/members/:id/stays/:stayId/undo-leaving', () =>
        HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 409 },
        ),
      ),
    );
    await render(
      <template><StaysCard @member={{MARUF}} @stays={{LEFT}} /></template>,
    );

    await click('[data-test-undo-leaving]');
    await click('[data-test-undo-leaving-dialog] [data-test-confirm]');

    assert
      .dom('[data-test-undo-leaving-dialog] [data-test-confirm-error]')
      .hasText(refusal);
    assert.dom('[data-test-stay]').hasText('1 Sep 2026 – 1 Dec 2026');
  });

  test('Undo leaving shows on the days moved out, not on a stay', async function (assert) {
    // GIVEN Maruf left on 2 Dec and came back on 3 Dec
    // WHEN  the card shows his stays
    // THEN  only the day moved out between them has Undo leaving
    await render(
      <template><StaysCard @member={{MARUF}} @stays={{CAME_BACK}} /></template>,
    );

    const rows = [...document.querySelectorAll('[data-test-stays-card] li')];
    assert.deepEqual(
      rows.map((row) => Boolean(row.querySelector('[data-test-undo-leaving]'))),
      [false, true, false],
    );
  });

  test('shows no Undo leaving when the viewer may not change the stays', async function (assert) {
    // GIVEN a manager looking at another manager's stays, one ended
    // WHEN  the card shows them
    // THEN  there is no Undo leaving
    const readOnly: Stays = { ...LEFT, editable: false };
    await render(
      <template><StaysCard @member={{MARUF}} @stays={{readOnly}} /></template>,
    );

    assert.dom('[data-test-undo-leaving]').doesNotExist();
  });
});
