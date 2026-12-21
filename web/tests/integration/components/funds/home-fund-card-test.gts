import { module, test } from 'qunit';
import { render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  type Holder,
  MARUF,
  groceryFund,
  holder,
  homeFund,
  keeper,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import HomeFundCard from 'colivo-web/components/funds/home-fund-card';

module('Integration | Component | funds/home-fund-card', function (hooks) {
  setupRenderingTest(hooks);

  hooks.beforeEach(function () {
    (this.owner as unknown as { setupRouter(): void }).setupRouter();
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: 'Maruf',
    });
  });

  const waits: Array<[string, Holder, [string, string] | null]> = [
    // [the case, Maruf's holding, the tag and line while it waits]
    [
      'a handover waiting',
      {
        ...holder(MARUF, '1000.00'),
        locked: '1000.00',
        can_spend: '0.00',
        handing_to: [{ id: owner.id, name: owner.name }],
      },
      [
        'Handing to Rabbi · waiting',
        'It stays with you, locked, until Rabbi confirms it.',
      ],
    ],
    ['nothing waiting', holder(MARUF, '1000.00'), null],
  ];
  for (const [what, maruf, waiting] of waits) {
    test(`a home fund keeper's Home shows the home fund cash they hold (${what})`, async function (assert) {
      // GIVEN Maruf keeps the home fund and holds ৳1,000 of it, with ${what}
      // WHEN  their Home shows
      // THEN  "Home fund · you hold ৳1,000", All holders › and Hand over
      //       cash for the home fund${waiting ? `; "${waiting[0]}" and "${waiting[1]}"` : ', and nothing about a handover'}
      this.owner.lookup('service:funds').shown = [
        groceryFund(),
        homeFund({ keepers: [keeper(MARUF)], holders: [maruf] }),
      ];

      await render(<template><HomeFundCard /></template>);

      assert
        .dom('[data-test-home-fund-card]')
        .includesText('Home fund · you hold');
      assert.dom('[data-test-home-fund-held]').hasText('৳1,000');
      assert
        .dom('[data-test-home-fund-holders]')
        .hasAttribute('href', '/expenses/funds');
      assert
        .dom('[data-test-home-fund-hand-over]')
        .hasAttribute('href', '/expenses/handover?fund=home');
      if (waiting) {
        assert.dom('[data-test-home-fund-handing]').hasText(waiting[0]);
        assert.dom('[data-test-home-fund-locked]').hasText(waiting[1]);
      } else {
        assert.dom('[data-test-home-fund-handing]').doesNotExist();
        assert.dom('[data-test-home-fund-locked]').doesNotExist();
      }
    });
  }

  test("someone who doesn't hold the home fund sees no home fund card", async function (assert) {
    // GIVEN Maruf keeps the grocery fund only
    // WHEN  their Home shows
    // THEN  there is no home fund card
    this.owner.lookup('service:funds').shown = [
      groceryFund({ keepers: [keeper(MARUF)], holders: [holder(MARUF)] }),
      homeFund(),
    ];

    await render(<template><HomeFundCard /></template>);

    assert.dom('[data-test-home-fund-card]').doesNotExist();
  });
});
