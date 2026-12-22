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
  entriesMonth,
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
      // THEN  Received by starts on "Me (Rabbi) · saved now" and offers
      //       "Hijam Shusil · they confirm"; the line says Maruf confirms first, then Hijam;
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

      assert.dom('[data-test-received-by]').hasValue(owner.id);
      assert.deepEqual(texts('[data-test-received-by] option'), [
        'Me (Rabbi) · saved now',
        'Hijam Shusil · they confirm',
      ]);
      await fillIn('[data-test-payment-member]', MARUF.id);
      await fillIn('[data-test-received-by]', HIJAM.id);
      await fillIn('[data-test-payment-date]', '2026-12-12');
      await fillIn('[data-test-payment-amount]', '3887.50');
      await click('[data-test-category="rent"]');
      await click('[data-test-method="cash"]');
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

    test("Recent payments lists the month's payments in with their purpose and method", async function (assert) {
      // GIVEN this month Maruf paid ৳3,887.50 of rent by bKash on 12 Dec,
      //       Hijam a general payment of ৳2,000 in cash on 10 Dec, and
      //       Maruf bought groceries and put money in the grocery fund
      // WHEN  Rabbi (owner) opens Record a payment
      // THEN  Recent payments lists the two payments into the home fund,
      //       latest first: date, member, what for, method and amount
      this.owner.lookup('service:session').me = me('owner');
      this.owner.lookup('service:entries').month = entriesMonth({
        entries: [
          entry({
            id: 'rent',
            kind: 'fund_in',
            occurred_on: '2026-12-12',
            amount: '3887.50',
            fund: 'home',
            paid_for: 'rent',
            method: 'bkash',
          }),
          entry({ id: 'groceries', occurred_on: '2026-12-11' }),
          entry({
            id: 'general',
            kind: 'fund_in',
            occurred_on: '2026-12-10',
            amount: '2000.00',
            member: { id: HIJAM.id, name: HIJAM.name },
            fund: 'home',
            paid_for: 'general',
            method: 'cash',
          }),
          entry({
            id: 'put-in',
            kind: 'fund_in',
            occurred_on: '2026-12-08',
            amount: '2000.00',
            fund: 'grocery',
          }),
        ],
      });
      await render(
        <template>
          <RecordPaymentPage @funds={{funds}} @members={{members}} />
        </template>,
      );

      assert.deepEqual(
        findAll('[data-test-recent-payment]').map((row) =>
          [...row.querySelectorAll('td')].map((cell) =>
            cell.textContent?.trim(),
          ),
        ),
        [
          ['12 Dec', 'Maruf', 'Rent', 'bKash', '৳3,887.50'],
          ['10 Dec', 'Hijam Shusil', 'General', 'Cash', '৳2,000'],
        ],
      );
    });

    test('a payment recorded joins Recent payments', async function (assert) {
      // GIVEN Rabbi (owner) is on Record a payment, with no payments this
      //       month yet
      // WHEN  he records ৳3,887.50 of Maruf's rent on 12 Dec, received by
      //       himself, in cash, with a receipt
      // THEN  Recent payments lists it
      worker.use(
        ...uploadsApi(),
        saveFundInApi((fields) =>
          entry({
            id: fields.id,
            kind: 'fund_in',
            occurred_on: fields.occurred_on,
            amount: '3887.50',
            fund: 'home',
            paid_for: 'rent',
            method: 'cash',
            status: 'confirmed',
          }),
        ),
      );
      this.owner.lookup('service:session').me = me('owner');
      this.owner.lookup('service:entries').month = entriesMonth();
      await render(
        <template>
          <RecordPaymentPage @funds={{funds}} @members={{members}} />
        </template>,
      );

      await fillIn('[data-test-payment-member]', MARUF.id);
      await fillIn('[data-test-received-by]', owner.id);
      await fillIn('[data-test-payment-date]', '2026-12-12');
      await fillIn('[data-test-payment-amount]', '3887.50');
      await click('[data-test-category="rent"]');
      await click('[data-test-method="cash"]');
      await triggerEvent('[data-test-payment-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-payment]');

      assert.deepEqual(
        findAll('[data-test-recent-payment]').map((row) =>
          [...row.querySelectorAll('td')].map((cell) =>
            cell.textContent?.trim(),
          ),
        ),
        [['12 Dec', 'Maruf', 'Rent', 'Cash', '৳3,887.50']],
      );
    });

    test('a waiting payment in Recent payments says whom it waits for', async function (assert) {
      // GIVEN Maruf's ৳3,887.50 of rent, received by Hijam, waits for him
      // WHEN  Rabbi (owner) opens Record a payment
      // THEN  its For reads "Rent Waiting for Hijam"
      this.owner.lookup('service:session').me = me('owner');
      this.owner.lookup('service:entries').month = entriesMonth({
        entries: [
          entry({
            id: 'rent',
            kind: 'fund_in',
            amount: '3887.50',
            fund: 'home',
            paid_for: 'rent',
            method: 'bkash',
            status: 'waiting',
            waiting_for: { id: HIJAM.id, name: HIJAM.name },
          }),
        ],
      });
      await render(
        <template>
          <RecordPaymentPage @funds={{funds}} @members={{members}} />
        </template>,
      );

      assert
        .dom('[data-test-recent-payment="rent"] [data-test-recent-for]')
        .hasText('Rent Waiting for Hijam');
    });
  },
);
