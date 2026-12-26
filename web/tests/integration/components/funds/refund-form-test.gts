import { module, test } from 'qunit';
import {
  click,
  fillIn,
  findAll,
  render,
  select,
  triggerEvent,
} from '@ember/test-helpers';
import { setupRenderingTest } from 'colivo-web/tests/helpers';
import { me } from 'colivo-web/tests/helpers/accounts';
import {
  type RefundFields,
  RECEIPT_ID,
  refundEntry,
  saveRefundApi,
} from 'colivo-web/tests/helpers/entries';
import { pngFile, uploadsApi } from 'colivo-web/tests/helpers/files';
import {
  HIJAM,
  PEOPLE,
  groceryFund,
  holder,
  homeFund,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import { setupMsw, worker } from 'colivo-web/tests/helpers/msw';
import RefundForm from 'colivo-web/components/funds/refund-form';

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

module('Integration | Component | funds/refund-form', function (hooks) {
  setupRenderingTest(hooks);
  setupMsw(hooks);

  test('the owner refunds a member, which is not an expense', async function (assert) {
    // GIVEN Rabbi (owner) holds ৳3,120 of the home fund
    // WHEN  he chooses Hijam, ৳500 on 12 Dec by bKash, transaction ID
    //       9XK2M4, adds a receipt and refunds it
    // THEN  Who gets the money? offers everyone but him; it says a refund
    //       isn't an expense and what he holds; one refund is sent
    const funds = [
      groceryFund(),
      homeFund({ holders: [holder(owner, '3120.00', 'owner')] }),
    ];
    const sent: RefundFields[] = [];
    worker.use(
      ...uploadsApi(),
      saveRefundApi((fields) => refundEntry({ id: fields.id }), sent),
    );
    this.owner.lookup('service:session').me = me('owner', { id: owner.id });
    await render(
      <template><RefundForm @funds={{funds}} @members={{PEOPLE}} /></template>,
    );
    assert.deepEqual(texts('[data-test-refund-to] option'), [
      'Choose who gets it',
      'Hijam Shusil',
      'Maruf',
      'Shusil',
    ]);
    assert
      .dom('[data-test-you-hold]')
      .hasText('You hold ৳3,120 of the home fund.');
    assert
      .dom('[data-test-refund-hint]')
      .hasText(
        'Not an expense: it gives a member back money they paid in. It lowers the home fund and what they have paid, once they confirm they got it.',
      );

    await select('[data-test-refund-to]', HIJAM.id);
    await fillIn('[data-test-refund-amount]', '500');
    await fillIn('[data-test-refund-date]', '2026-12-12');
    await fillIn('[data-test-refund-ref]', '9XK2M4');
    await triggerEvent('[data-test-refund-receipt] input', 'change', {
      files: [pngFile('receipt.png')],
    });
    await click('[data-test-save-refund]');

    assert.deepEqual(sent, [
      {
        id: sent[0]!.id,
        member_id: HIJAM.id,
        occurred_on: '2026-12-12',
        amount: '500',
        method: 'bkash',
        transaction_ref: '9XK2M4',
        receipt_id: RECEIPT_ID,
      },
    ]);
  });
});
