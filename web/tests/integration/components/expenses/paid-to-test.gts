import { module, test } from 'qunit';
import { findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import { paidToRahima } from 'colivo-web/tests/helpers/bill-categories';
import { choices } from 'colivo-web/tests/helpers/choices';
import { salma, speedNet } from 'colivo-web/tests/helpers/contacts';
import PaidTo from 'colivo-web/components/expenses/paid-to';
import { UNTOUCHED } from 'colivo-web/utils/paid-to';

const noop = () => {};
const errors = {};

module('Integration | Component | expenses/paid-to', function (hooks) {
  setupRenderingTest(hooks);

  for (const [what, starting] of [
    ['an expense', { id: salma.id, name: salma.name }],
    ['a bill', { ...paidToRahima, id: salma.id, name: salma.name, left: true }],
  ] as const) {
    test(`Paid to says who each contact is, and names someone who left since only (${what})`, async function (assert) {
      // GIVEN Rahima, the cook, and SpeedNet, the internet, are the contacts;
      //       ${what} was paid to Salma, who left since
      // WHEN  Maruf (a member) changes it
      // THEN  Paid to lists "Rahima Begum (Cook)" and "SpeedNet (Internet)",
      //       then Salma, on whom it starts, by name alone
      const { payees } = choices([], [paidToRahima, speedNet]);
      this.owner.lookup('service:session').me = me('member');

      await render(
        <template>
          <PaidTo
            @contacts={{payees}}
            @starting={{starting}}
            @paidTo={{UNTOUCHED}}
            @onChange={{noop}}
            @errors={{errors}}
          />
        </template>,
      );

      assert.deepEqual(
        findAll('[data-test-expense-paid-to] option').map((each) =>
          each.textContent?.trim(),
        ),
        [
          'No one named',
          'Rahima Begum (Cook)',
          'SpeedNet (Internet)',
          'Salma Khatun',
        ],
      );
      assert.dom('[data-test-expense-paid-to]').hasValue(salma.id);
    });
  }
});
