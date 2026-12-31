import { module, test } from 'qunit';
import { click, fillIn, render, select } from '@ember/test-helpers';
import { http, HttpResponse } from 'msw';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import {
  billCategory,
  type BillCategory,
} from 'colivo-web/tests/helpers/bill-categories';
import { rahima } from 'colivo-web/tests/helpers/contacts';
import BillForm from 'colivo-web/components/bill-categories/bill-form';

module('Integration | Component | bills/bill-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('"Add a bill" sends the name, group, estimate and Paid to', async function (assert) {
    // GIVEN the API adds bills, and Rahima Begum is a current contact
    // WHEN  the owner fills in Cook: postpaid, ৳2,500, paid to Rahima, and adds it
    // THEN  those are sent, and the page is told which bill was added
    const sent: unknown[] = [];
    worker.use(
      http.post('*/api/v1/bill-categories', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json(
          { success: true, message: 'Bill added', data: billCategory() },
          { status: 201 },
        );
      }),
    );
    const contacts = [rahima];
    let saved: BillCategory | null = null;
    const onSaved = (added: BillCategory) => (saved = added);
    await render(
      <template>
        <BillForm @contacts={{contacts}} @onSaved={{onSaved}} />
      </template>,
    );

    assert
      .dom(`[data-test-bill-paid-to] option[value="${rahima.id}"]`)
      .hasText('Rahima Begum (Cook)');
    await fillIn('[data-test-bill-name]', 'Cook');
    await select('[data-test-bill-class]', 'postpaid');
    await fillIn('[data-test-bill-estimate]', '2500');
    await select('[data-test-bill-paid-to]', rahima.id);
    await click('[data-test-bill-submit]');

    assert.deepEqual(sent, [
      {
        name: 'Cook',
        bill_class: 'postpaid',
        default_estimate: '2500',
        paid_to_contact_id: rahima.id,
      },
    ]);
    assert.strictEqual((saved as BillCategory | null)?.name, 'Cook');
  });

  test('shows "There\'s already a bill called Cook." when the name is taken', async function (assert) {
    // GIVEN the home already has Cook; the API refuses the name with 409
    // WHEN  the owner adds a bill called "cook"
    // THEN  the form says so, and the page isn't told of a new bill
    const refusal = "There's already a bill called Cook.";
    worker.use(
      http.post('*/api/v1/bill-categories', () =>
        HttpResponse.json(
          { success: false, message: refusal, errors: [refusal] },
          { status: 409 },
        ),
      ),
    );
    const contacts: never[] = [];
    let saved = 0;
    const onSaved = () => (saved += 1);
    await render(
      <template>
        <BillForm @contacts={{contacts}} @onSaved={{onSaved}} />
      </template>,
    );

    await fillIn('[data-test-bill-name]', 'cook');
    await click('[data-test-bill-submit]');

    assert.dom('[data-test-bill-error]').hasText(refusal);
    assert.strictEqual(saved, 0);
  });

  test('on Edit, Save stays off until a field changes', async function (assert) {
    // GIVEN the Cook bill's edit form
    // WHEN  it opens, then its estimate changes to 2800
    // THEN  Save is off at first, and on after the change
    const cook = billCategory();
    const contacts = [rahima];
    const onSaved = () => {};
    await render(
      <template>
        <BillForm @bill={{cook}} @contacts={{contacts}} @onSaved={{onSaved}} />
      </template>,
    );

    assert.dom('[data-test-bill-submit]').isDisabled();
    await fillIn('[data-test-bill-estimate]', '2800');

    assert.dom('[data-test-bill-submit]').isEnabled();
  });

  test('Add with no name or a bad estimate shows what is wrong and sends nothing', async function (assert) {
    // GIVEN an empty "Add a bill" form
    // WHEN  the owner types "25o0" as the estimate and presses "Add bill"
    // THEN  the name is required and the estimate must be an amount; nothing
    //       sent
    let sent = 0;
    worker.use(
      http.all('*/api/v1/bills', () => {
        sent += 1;
        return HttpResponse.json({ success: true, message: 'ok', data: {} });
      }),
    );
    const contacts = [rahima];
    const onSaved = () => {};
    await render(
      <template>
        <BillForm @contacts={{contacts}} @onSaved={{onSaved}} />
      </template>,
    );

    await fillIn('[data-test-bill-estimate]', '25o0');
    await click('[data-test-bill-submit]');

    assert.dom('[data-test-field="name"]').includesText('Name is required.');
    assert
      .dom('[data-test-field="default_estimate"]')
      .includesText('Estimate must be an amount, like 2500 or 2500.50.');
    assert.strictEqual(sent, 0, 'nothing sent');
  });

  test('on Edit, only the changed field is sent', async function (assert) {
    // GIVEN Cook's edit form (৳2,500)
    // WHEN  the estimate changes to 2800 and is saved
    // THEN  only the estimate is sent
    const sent: unknown[] = [];
    worker.use(
      http.patch('*/api/v1/bill-categories/:id', async ({ request }) => {
        sent.push(await request.json());
        return HttpResponse.json({
          success: true,
          message: 'Bill saved',
          data: billCategory({ default_estimate: '2800.00' }),
        });
      }),
    );
    const cook = billCategory();
    const contacts: never[] = [];
    const onSaved = () => {};
    await render(
      <template>
        <BillForm @bill={{cook}} @contacts={{contacts}} @onSaved={{onSaved}} />
      </template>,
    );

    await fillIn('[data-test-bill-estimate]', '2800');
    await click('[data-test-bill-submit]');

    assert.deepEqual(sent, [{ default_estimate: '2800' }]);
  });
});
