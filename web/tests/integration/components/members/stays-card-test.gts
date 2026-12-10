import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw } from 'colivo-web/tests/helpers/msw';
import { member } from 'colivo-web/tests/helpers/members';
import type { Stays } from 'colivo-web/services/members';
import StaysCard from 'colivo-web/components/members/stays-card';

const MARUF = member();

module('Integration | Component | members/stays-card', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('shows one row per stay in the order given, and "No stays" for none', async function (assert) {
    // GIVEN Maruf came back on 3 Dec after leaving on 2 Dec, and someone
    //       who never lived here
    // WHEN  the card shows each
    // THEN  Maruf's stays are listed as the API sent them, latest first;
    //       the other card says "No stays"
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
      ['3 Dec 2026 – now', '1 Sep 2026 – left 2 Dec 2026'],
    );
    assert.dom('[data-test-none] [data-test-stay]').doesNotExist();
    assert.dom('[data-test-none] [data-test-no-stays]').hasText('No stays');
  });
});
