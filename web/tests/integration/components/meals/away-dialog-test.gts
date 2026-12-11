import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { awayDay, awayDaysApi } from 'colivo-web/tests/helpers/meals';
import AwayDialog from 'colivo-web/components/meals/away-dialog';

const TODAY = '2026-11-21';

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
      <template><AwayDialog @today={{TODAY}} @onClose={{close}} /></template>,
    );

    assert
      .dom('[data-test-away-row="away-2"]')
      .hasText('2–4 Dec Change Cancel');
    assert
      .dom('[data-test-away-row="away-1"]')
      .hasText('21–23 Nov · Visiting family Change Cancel');
  });
});
