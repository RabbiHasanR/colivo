import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, render, triggerEvent } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  RECEIPT_ID,
  type FundInFields,
  entry,
  saveFundInApi,
} from 'colivo-web/tests/helpers/entries';
import {
  HIJAM,
  HOME_FUND_ID,
  MARUF,
  holder,
  homeFund,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import PaymentForm from 'colivo-web/components/i-paid/payment-form';

/** Rabbi (owner) and Hijam (manager) hold the home fund. */
const fund = homeFund({
  holders: [holder(owner, '0.00', 'owner'), holder(HIJAM, '0.00', 'manager')],
});

module('Integration | Component | i-paid/payment-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('rent is sent with its amount, method, transaction ID, who got it and a receipt', async function (assert) {
    // GIVEN Maruf (a member) is logged in; Rabbi and Hijam hold the home fund
    // WHEN  for Rent he types ৳3,887.50 on 12 Dec, picks bKash and TrxID
    //       8K2Q91, names Hijam, adds a receipt and sends it
    // THEN  the line says Hijam confirms it; one payment is sent into the
    //       home fund for rent, with those values and a new id
    const sent: FundInFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveFundInApi(
        (fields) => entry({ id: fields.id, kind: 'fund_in' }),
        sent,
      ),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(
      <template><PaymentForm @fund={{fund}} @paidFor="rent" /></template>,
    );

    await fillIn('[data-test-payment-date]', '2026-12-12');
    await fillIn('[data-test-payment-amount]', '3887.50');
    await click('[data-test-payment-method="bkash"]');
    await fillIn('[data-test-payment-ref]', '8K2Q91');
    await click(`[data-test-who-got-it="${HIJAM.id}"]`);
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    assert
      .dom('[data-test-payment-who-confirms]')
      .includesText('Hijam confirms it');
    await click('[data-test-save-payment]');

    assert.strictEqual(sent.length, 1);
    const { id, ...fields } = sent[0]!;
    assert.ok(id, 'a new id');
    assert.deepEqual(fields, {
      fund_id: HOME_FUND_ID,
      paid_for: 'rent',
      method: 'bkash',
      transaction_ref: '8K2Q91',
      holder_id: HIJAM.id,
      occurred_on: '2026-12-12',
      amount: '3887.50',
      receipt_id: RECEIPT_ID,
    });
  });

  test("a payment shows the API's refusal", async function (assert) {
    // GIVEN Maruf (a member) is logged in, and an API that refuses a payment
    //       into the home fund with no method
    // WHEN  he sends rent with an amount, Hijam and a receipt but no method
    // THEN  the form shows "A payment into the home fund needs a method."
    worker.use(
      ...uploadsApi(),
      http.post('*/api/v1/entries/fund-in', () =>
        HttpResponse.json(
          {
            success: false,
            message: 'A payment into the home fund needs a method.',
            errors: ['A payment into the home fund needs a method.'],
          },
          { status: 400 },
        ),
      ),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(
      <template><PaymentForm @fund={{fund}} @paidFor="rent" /></template>,
    );

    await fillIn('[data-test-payment-amount]', '3887.50');
    await click(`[data-test-who-got-it="${HIJAM.id}"]`);
    await triggerEvent('[data-test-payment-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-payment]');

    assert
      .dom('[data-test-payment-error]')
      .hasText('A payment into the home fund needs a method.');
  });
});
