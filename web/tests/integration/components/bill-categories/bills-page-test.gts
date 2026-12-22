import { module, test } from 'qunit';
import { click, fillIn, render } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  billCategory,
  billCategoriesApi,
  household,
  landlordRent,
  paidToRahima,
} from 'colivo-web/tests/helpers/bill-categories';
import { contactsApi } from 'colivo-web/tests/helpers/contacts';
import BillsPage from 'colivo-web/components/bill-categories/bills-page';

module('Integration | Component | bills/bills-page', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks, ...contactsApi([]));

  test("lists each bill's group, split, estimate and Paid to", async function (assert) {
    // GIVEN Cook (postpaid, ৳2,500, paid to Rahima), Household and Landlord rent
    // WHEN  Bills & categories is rendered
    // THEN  each row shows its group, split and estimate ("Actual only" for
    //       none), and Cook's Paid to with her phone
    const bills = [
      billCategory({ paid_to: paidToRahima }),
      household,
      landlordRent,
    ];

    await render(<template><BillsPage @bills={{bills}} /></template>);

    assert
      .dom('[data-test-bill-row="Cook"]')
      .includesText('Postpaid')
      .includesText('Equal')
      .includesText('৳2,500')
      .includesText('Rahima Begum · 01911-223344');
    assert
      .dom('[data-test-bill-row="Landlord rent"]')
      .includesText('Rent')
      .includesText('By room')
      .includesText('Actual only');
    assert
      .dom('[data-test-bill-row="Household"] [data-test-bill-row-paid-to]')
      .hasText('—');
  });

  test('read-only: shows the bills with no Edit and no Add a bill', async function (assert) {
    // GIVEN Cook (৳2,500, paid to Rahima), for someone who can't change bills
    // WHEN  Bills & categories is rendered read-only
    // THEN  Cook shows its estimate and Paid to, and there is no button
    const bills = [billCategory({ paid_to: paidToRahima })];

    await render(
      <template><BillsPage @bills={{bills}} @readOnly={{true}} /></template>,
    );

    assert
      .dom('[data-test-bill-row="Cook"]')
      .includesText('৳2,500')
      .includesText('Rahima Begum · 01911-223344');
    assert.dom('button').doesNotExist();
    assert.dom('[data-test-bills-page]').doesNotIncludeText('Manage people');
  });

  test('Edit shows the bill and saves; Remove bill asks to confirm, then it leaves the list', async function (assert) {
    // GIVEN Cook (৳2,500) beside Household and Landlord rent, read through
    //       the app: the page shows the cached list
    // WHEN  the owner edits Cook's estimate to 2800 and saves, then removes Cook
    // THEN  the form showed Cook's values; the list showed ৳2,800; after
    //       confirming, Cook is gone
    worker.use(...billCategoriesApi([billCategory(), household, landlordRent]));
    const bills = await this.owner.lookup('service:bill-categories').list();
    await render(<template><BillsPage @bills={{bills}} /></template>);

    await click('[data-test-edit-bill="Cook"]');
    assert.dom('[data-test-bill-form-title]').hasText('Edit Cook');
    assert.dom('[data-test-bill-estimate]').hasValue('2500');
    await fillIn('[data-test-bill-estimate]', '2800');
    await click('[data-test-bill-submit]');
    assert.dom('[data-test-bill-row="Cook"]').includesText('৳2,800');

    await click('[data-test-edit-bill="Cook"]');
    await click('[data-test-remove-bill]');
    assert
      .dom('[data-test-remove-bill-dialog]')
      .hasAttribute('aria-label', 'Remove Cook?');
    await click('[data-test-remove-bill-confirm]');

    assert.dom('[data-test-bill-row="Cook"]').doesNotExist();
  });

  test('Household and Landlord rent have no Remove bill', async function (assert) {
    // GIVEN the two bills every home starts with
    // WHEN  the owner opens Edit on each
    // THEN  neither form offers Remove bill
    const bills = [household, landlordRent];
    await render(<template><BillsPage @bills={{bills}} /></template>);

    await click('[data-test-edit-bill="Household"]');
    assert.dom('[data-test-remove-bill]').doesNotExist();
    await click('[data-test-edit-bill="Landlord rent"]');
    assert.dom('[data-test-remove-bill]').doesNotExist();
  });

  test('a Paid to contact who left shows "(left)"', async function (assert) {
    // GIVEN Cook, paid to Rahima Begum, who has left
    // WHEN  Bills & categories is rendered
    // THEN  Cook's Paid to says "Rahima Begum (left)"
    const bills = [billCategory({ paid_to: { ...paidToRahima, left: true } })];

    await render(<template><BillsPage @bills={{bills}} /></template>);

    assert
      .dom('[data-test-bill-row="Cook"] [data-test-bill-row-paid-to]')
      .hasText('Rahima Begum (left)');
  });

  test('starts with "+ Add a bill"; it opens the form, and Cancel closes it', async function (assert) {
    // GIVEN Household and Landlord rent
    // WHEN  the owner opens Bills & categories, presses "+ Add a bill", then Cancel
    // THEN  no form shows at first; the button opens "Add a bill" in a popup;
    //       Cancel closes it
    const bills = [household, landlordRent];
    await render(<template><BillsPage @bills={{bills}} /></template>);

    assert.dom('[data-test-bill-form]').doesNotExist();
    await click('[data-test-add-bill]');
    assert.dom('dialog').hasAttribute('aria-label', 'Add a bill');
    assert.dom('dialog [data-test-bill-form]').exists();
    await click('[data-test-form-cancel]');

    assert.dom('dialog').doesNotExist();
  });
});
