import { module, test } from 'qunit';
import { http, HttpResponse } from 'msw';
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
  type RefundFields,
  entriesMonth,
  entry,
  refundEntry,
  saveFundInApi,
  saveRefundApi,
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

    /** Rabbi holds ৳5,000 of the home fund, ৳2,000 of it locked. */
    const heldFunds = [
      groceryFund(),
      homeFund({
        holders: [
          {
            ...holder(owner, '5000.00', 'owner'),
            locked: '2000.00',
            can_spend: '3000.00',
          },
        ],
      }),
    ];

    /** Refund, ৳2,000 to Hijam on 12 Dec, with a receipt; then Save. */
    async function saveRefund(): Promise<void> {
      await click('[data-test-category="refund"]');
      await fillIn('[data-test-payment-member]', HIJAM.id);
      await fillIn('[data-test-payment-date]', '2026-12-12');
      await fillIn('[data-test-payment-amount]', '2000');
      await triggerEvent('[data-test-payment-receipt] input', 'change', {
        files: [pngFile('receipt.png')],
      });
      await click('[data-test-save-payment]');
    }

    test('the owner refunds a member from the home fund cash they hold', async function (assert) {
      // GIVEN Rabbi (owner) holds ৳5,000 of the home fund, ৳2,000 of it
      //       locked in a handover, and has picked himself under Member
      // WHEN  he chooses Refund, then Hijam, ৳2,000 on 12 Dec by bKash, adds
      //       a receipt and saves
      // THEN  Paid from reads "Home fund cash you hold (৳3,000)" in place of
      //       Received by, he isn't in Member, and the line says when a
      //       refund counts; one refund is sent, with a new id
      const sent: RefundFields[] = [];
      worker.use(
        ...uploadsApi(),
        saveRefundApi((fields) => refundEntry({ id: fields.id }), sent),
      );
      this.owner.lookup('service:session').me = me('owner');
      await render(
        <template>
          <RecordPaymentPage @funds={{heldFunds}} @members={{members}} />
        </template>,
      );
      await fillIn('[data-test-payment-member]', owner.id);

      await click('[data-test-category="refund"]');
      assert
        .dom('[data-test-refund-from]')
        .hasText('Home fund cash you hold (৳3,000)');
      assert.dom('[data-test-received-by]').doesNotExist();
      assert.deepEqual(texts('[data-test-payment-member] option'), [
        'Hijam Shusil',
        'Maruf',
      ]);
      assert
        .dom('[data-test-payment-who-confirms]')
        .hasText(
          'A refund counts only after the member confirms they received it. Until then it shows as "Waiting for" them, and "Not received" sends it back to you.',
        );
      await saveRefund();

      assert.strictEqual(sent.length, 1);
      const { id, ...fields } = sent[0]!;
      assert.ok(id, 'a new id');
      assert.deepEqual(fields, {
        member_id: HIJAM.id,
        method: 'bkash',
        occurred_on: '2026-12-12',
        amount: '2000',
        receipt_id: RECEIPT_ID,
      });
    });

    test('a refused refund says why and keeps what was typed, with the same id on the next try', async function (assert) {
      // GIVEN Rabbi (owner) fills a refund the API refuses: more than he
      //       holds (400)
      // WHEN  he saves it, then saves again
      // THEN  the API's words show, the amount and receipt are kept, and
      //       both tries have the same id
      const words = "You can't refund more than the cash you hold.";
      const ids: string[] = [];
      worker.use(
        ...uploadsApi(),
        http.post('*/api/v1/entries/refund', async ({ request }) => {
          ids.push(((await request.json()) as RefundFields).id);
          return HttpResponse.json(
            { success: false, message: words, errors: [words] },
            { status: 400 },
          );
        }),
      );
      this.owner.lookup('service:session').me = me('owner');
      await render(
        <template>
          <RecordPaymentPage @funds={{heldFunds}} @members={{members}} />
        </template>,
      );

      await saveRefund();
      assert.dom('[data-test-payment-error]').hasText(words);
      assert.dom('[data-test-payment-amount]').hasValue('2000');
      assert.dom('[data-test-payment-receipt]').includesText('receipt.png');
      await click('[data-test-save-payment]');

      assert.strictEqual(ids.length, 2);
      assert.strictEqual(ids[0], ids[1]);
    });

    const refunds = [
      // [case, the refund, For's words and buttons, the buttons]
      [
        'mine, waiting',
        refundEntry({ can_withdraw: true }),
        ['Refund', 'Waiting for Hijam'],
        ['Withdraw'],
      ],
      [
        "another manager's, waiting",
        refundEntry(),
        ['Refund', 'Waiting for Hijam'],
        [],
      ],
      [
        'not received',
        refundEntry({
          status: 'rejected',
          waiting_for: null,
          reject_reason: 'not_received',
        }),
        ['Refund', 'Not received'],
        [],
      ],
      [
        'withdrawn',
        refundEntry({ status: 'withdrawn', waiting_for: null }),
        ['Refund', 'Withdrawn'],
        [],
      ],
      [
        'confirmed',
        refundEntry({ status: 'confirmed', waiting_for: null }),
        ['Refund'],
        [],
      ],
    ] as const;
    for (const [name, refund, words, buttons] of refunds) {
      test(`Recent payments shows a refund as money out, with where it stands (${name})`, async function (assert) {
        // GIVEN this month has Rabbi's ৳2,000 refund to Hijam by bKash,
        //       ${name}
        // WHEN  Record a payment opens
        // THEN  its row reads −৳2,000, ${words.join(', ')}, and has the
        //       buttons: ${buttons.join(', ') || 'none'}
        this.owner.lookup('service:session').me = me('owner');
        this.owner.lookup('service:entries').month = entriesMonth({
          entries: [refund],
        });
        await render(
          <template>
            <RecordPaymentPage @funds={{funds}} @members={{members}} />
          </template>,
        );

        const row = '[data-test-recent-payment]';
        const cells = texts(`${row} td`);
        assert.deepEqual(
          [cells[0], cells[1], cells[3], cells[4]],
          ['12 Dec', 'Hijam Shusil', 'bKash', '−৳2,000'],
        );
        assert
          .dom(`${row} [data-test-recent-for]`)
          .hasText([...words, ...buttons].join(' '));
        assert.deepEqual(texts(`${row} button`), [...buttons]);
      });
    }

    const undone = [
      ['rejected', 'Rejected'],
      ['withdrawn', 'Withdrawn'],
    ] as const;
    for (const [status, tag] of undone) {
      test(`a ${status} payment in Recent payments is tagged, as it doesn't count`, async function (assert) {
        // GIVEN Maruf's ${status} ৳3,887.50 of rent this month
        // WHEN  Rabbi (owner) opens Record a payment
        // THEN  its For reads "Rent ${tag}"
        this.owner.lookup('service:session').me = me('owner');
        this.owner.lookup('service:entries').month = entriesMonth({
          entries: [
            entry({ kind: 'fund_in', fund: 'home', paid_for: 'rent', status }),
          ],
        });
        await render(
          <template>
            <RecordPaymentPage @funds={{funds}} @members={{members}} />
          </template>,
        );

        assert.dom('[data-test-recent-for]').hasText(`Rent ${tag}`);
      });
    }
  },
);
