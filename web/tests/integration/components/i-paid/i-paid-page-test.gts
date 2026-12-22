import { module, test } from 'qunit';
import { click, findAll, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  HIJAM,
  MARUF,
  groceryFund,
  holder,
  homeFund,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import IPaidPage from 'colivo-web/components/i-paid/i-paid-page';

/** Rabbi (owner) and Hijam (manager) hold both funds. */
const holders = [
  holder(owner, '0.00', 'owner'),
  holder(HIJAM, '0.00', 'manager'),
];
const funds = [groceryFund({ holders }), homeFund({ holders })];

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

module('Integration | Component | i-paid/i-paid-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('lists every purpose; Groceries I bought shows Add groceries and Rent the payment form', async function (assert) {
    // GIVEN Maruf (a member) is logged in
    // WHEN  he opens I paid, picks Groceries I bought, then Rent
    // THEN  What did you pay for? lists Rent, Prepaid utilities, Postpaid
    //       utilities, General payment, Put into grocery fund and Groceries
    //       I bought (no Deposit, no A bill I paid); Groceries I bought
    //       shows Add groceries; Rent shows the payment form
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(<template><IPaidPage @funds={{funds}} /></template>);

    assert.deepEqual(texts('[data-test-purpose]'), [
      'Rent',
      'Prepaid utilities',
      'Postpaid utilities',
      'General payment',
      'Put into grocery fund',
      'Groceries I bought',
    ]);
    await click('[data-test-purpose="groceries"]');
    assert.dom('[data-test-add-groceries]').exists();
    assert.dom('[data-test-payment-form]').doesNotExist();

    await click('[data-test-purpose="rent"]');
    assert.dom('[data-test-payment-form]').exists();
    assert.dom('[data-test-add-groceries]').doesNotExist();
  });

  test('says who confirms for a member, and "Saved right away" when the owner got it', async function (assert) {
    // GIVEN Maruf (a member) is logged in; then Rabbi (owner)
    // WHEN  Maruf names Hijam as who got his rent; Rabbi names himself
    // THEN  Maruf's form says Hijam confirms it and sends for confirmation;
    //       Rabbi's says it is saved right away and saves
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(<template><IPaidPage @funds={{funds}} /></template>);
    await click('[data-test-purpose="rent"]');
    await click(`[data-test-who-got-it="${HIJAM.id}"]`);
    assert
      .dom('[data-test-payment-who-confirms]')
      .hasText('Hijam confirms it before it counts.');
    assert.dom('[data-test-save-payment]').hasText('Send for confirmation');

    this.owner.lookup('service:session').me = me('owner');
    await render(<template><IPaidPage @funds={{funds}} /></template>);
    await click('[data-test-purpose="rent"]');
    await click(`[data-test-who-got-it="${owner.id}"]`);
    assert
      .dom('[data-test-payment-who-confirms]')
      .hasText('Saved right away: you got it.');
    assert.dom('[data-test-save-payment]').hasText('Save');
  });
});
