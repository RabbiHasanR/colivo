import { module, test } from 'qunit';
import {
  click,
  fillIn,
  findAll,
  render,
  triggerEvent,
} from '@ember/test-helpers';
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
  groceryFund,
  holder,
  homeFund,
} from 'colivo-web/tests/helpers/funds';
import { owner } from 'colivo-web/tests/helpers/members';
import RecordPaymentPage from 'colivo-web/components/payments/record-payment-page';

/** Rabbi (owner) and Hijam (manager) hold the home fund. */
const funds = [
  groceryFund(),
  homeFund({
    holders: [holder(owner, '0.00', 'owner'), holder(HIJAM, '0.00', 'manager')],
  }),
];
const members = [owner, HIJAM, MARUF];

const texts = (selector: string) =>
  findAll(selector).map((each) => each.textContent?.trim());

module(
  'Integration | Component | payments/record-payment-page',
  function (hooks) {
    setupRenderingTest(hooks);
    setupMsw(hooks);

    test("the owner records Maruf's rent received by Hijam: member, received by, category and method are sent", async function (assert) {
      // GIVEN Rabbi (owner) is logged in; Rabbi and Hijam hold the home fund
      // WHEN  he picks Maruf, Hijam under Received by, ৳3,887.50 on 12 Dec,
      //       Rent and Cash, adds a receipt and saves the payment
      // THEN  Received by reads "Me (Rabbi) · saved now" and "Hijam Shusil ·
      //       they confirm"; the line says Maruf confirms first, then Hijam;
      //       one payment is sent for Maruf into the home fund, received by
      //       Hijam, for rent, in cash
      const sent: FundInFields[] = [];
      worker.use(
        ...uploadsApi(),
        saveFundInApi(
          (fields) => entry({ id: fields.id, kind: 'fund_in' }),
          sent,
        ),
      );
      this.owner.lookup('service:session').me = me('owner');
      await render(
        <template>
          <RecordPaymentPage @funds={{funds}} @members={{members}} />
        </template>,
      );

      assert.deepEqual(texts('[data-test-received-by]'), [
        'Me (Rabbi) · saved now',
        'Hijam Shusil · they confirm',
      ]);
      await fillIn('[data-test-payment-member]', MARUF.id);
      await click(`[data-test-received-by="${HIJAM.id}"]`);
      await fillIn('[data-test-payment-date]', '2026-12-12');
      await fillIn('[data-test-payment-amount]', '3887.50');
      await fillIn('[data-test-payment-category]', 'rent');
      await fillIn('[data-test-payment-method]', 'cash');
      await triggerEvent('[data-test-payment-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      assert
        .dom('[data-test-payment-who-confirms]')
        .hasText('Maruf confirms it first, then Hijam.');
      await click('[data-test-save-payment]');

      assert.strictEqual(sent.length, 1);
      const { id, ...fields } = sent[0]!;
      assert.ok(id, 'a new id');
      assert.deepEqual(fields, {
        fund_id: HOME_FUND_ID,
        member_id: MARUF.id,
        holder_id: HIJAM.id,
        paid_for: 'rent',
        method: 'cash',
        occurred_on: '2026-12-12',
        amount: '3887.50',
        receipt_id: RECEIPT_ID,
      });
    });
  },
);
