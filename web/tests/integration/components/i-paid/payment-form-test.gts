import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
import { click, fillIn, render, triggerEvent } from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import { me } from 'colivo-web/tests/helpers/accounts';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  RECEIPT_ID,
  type CorrectionFields,
  type FundInCorrection,
  type FundInFields,
  correctEntryApi,
  correctionEntry,
  entry,
  entryApi,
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
    await fillIn('[data-test-payment-method]', 'bkash');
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
    // GIVEN Maruf (a member) is logged in, and an API that refuses the
    //       payment: Hijam no longer holds the home fund
    // WHEN  he sends rent with an amount, Hijam and a receipt
    // THEN  the form shows "Hijam Shusil doesn't hold the home fund."
    worker.use(
      ...uploadsApi(),
      http.post('*/api/v1/entries/fund-in', () =>
        HttpResponse.json(
          {
            success: false,
            message: "Hijam Shusil doesn't hold the home fund.",
            errors: ["Hijam Shusil doesn't hold the home fund."],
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
      .hasText("Hijam Shusil doesn't hold the home fund.");
  });

  /** Maruf's confirmed ৳1,000 of rent, by bKash, which Hijam got. */
  const rent = entry({
    kind: 'fund_in',
    member: { id: MARUF.id, name: MARUF.name },
    amount: '1000.00',
    pocket_part: '1000.00',
    fund: 'home',
    holder: { id: HIJAM.id, name: HIJAM.name },
    paid_for: 'rent',
    method: 'bkash',
    transaction_ref: '8K2Q91',
    note: null,
    status: 'confirmed',
    can_correct: true,
  });

  test("a member's correction of a payment keeps who got it, and may change what it was for", async function (assert) {
    // GIVEN Maruf's confirmed ৳1,000 of rent, which Hijam got
    // WHEN  he corrects its purpose to a general payment, "Wrong purpose"
    // THEN  only Hijam is shown as who got it; one correction is sent with
    //       a new id, the new purpose, Hijam and the reason
    const sent: CorrectionFields[] = [];
    worker.use(
      correctEntryApi(() => correctionEntry(), sent),
      entryApi(rent),
    );
    this.owner.lookup('service:session').me = me('member', {
      id: MARUF.id,
      name: MARUF.name,
    });
    await render(
      <template><PaymentForm @fund={{fund}} @entry={{rent}} /></template>,
    );

    assert.dom('[data-test-who-got-it]').exists({ count: 1 });
    assert.dom(`[data-test-who-got-it="${HIJAM.id}"] input`).isChecked();
    assert.dom('[data-test-save-payment]').hasText('Send correction');
    await fillIn('[data-test-payment-purpose]', 'general');
    await fillIn('[data-test-payment-reason]', 'Wrong purpose');
    await click('[data-test-save-payment]');

    assert.strictEqual(sent.length, 1);
    const { id, ...fields } = sent[0]!;
    assert.ok(id, 'a new id');
    assert.deepEqual(fields, {
      kind: 'fund_in',
      occurred_on: '2026-12-12',
      amount: '1000',
      receipt_id: RECEIPT_ID,
      paid_for: 'general',
      method: 'bkash',
      transaction_ref: '8K2Q91',
      holder_id: HIJAM.id,
      reason: 'Wrong purpose',
    });
  });

  test("the owner's correction may change who got it, and never makes up a method", async function (assert) {
    // GIVEN Maruf's confirmed ৳1,000 for the grocery fund, which doesn't
    //       say how it was paid
    // WHEN  Rabbi (owner) corrects who got it from Hijam to himself
    // THEN  there is no purpose to choose; the correction names Rabbi and
    //       still no method
    const sent: CorrectionFields[] = [];
    const putIn = entry({
      ...rent,
      fund: 'grocery',
      paid_for: null,
      method: null,
      transaction_ref: null,
    });
    worker.use(
      correctEntryApi(() => correctionEntry({ status: 'confirmed' }), sent),
    );
    this.owner.lookup('service:session').me = me('owner');
    await render(
      <template><PaymentForm @fund={{fund}} @entry={{putIn}} /></template>,
    );

    assert.dom('[data-test-payment-purpose]').doesNotExist();
    assert.dom('[data-test-save-payment]').hasText('Save correction');
    await click(`[data-test-who-got-it="${owner.id}"]`);
    await fillIn('[data-test-payment-reason]', 'Rabbi got it');
    await click('[data-test-save-payment]');

    const [{ holder_id, method } = {}] = sent as FundInCorrection[];
    assert.deepEqual(
      { holder_id, method },
      { holder_id: owner.id, method: null },
    );
  });
});
